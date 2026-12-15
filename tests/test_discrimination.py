"""Exercise V19 screening, fail-closed paths and opt-in routing without a live model."""

import asyncio
from copy import deepcopy
import json

from fastapi.testclient import TestClient
import pytest

from research.adaptive_generation.v18.design import Frozen, event_for
from research.adaptive_generation.v19.design import raw, sample, data
from research.adaptive_generation.v19.panels import Replay, replay
from research_app import discrimination as dc
from research_app.adapters import AdapterError, ScenarioCodex, configured_adapter, with_generation
from research_app.api import create_app
from research_app.auto_questions import compile_batch, lines, project
from research_app.mcp_server import create_server
from research_app.store import Store


def example():
    return raw("v19_0")["D04"]["candidates"][0]


def compile_rows(*rows, limit=2):
    batch = dc.TestedBatch.model_validate(dict(raw("v19_0")["D04"], candidates=list(rows)))
    return compile_batch(batch, data("D04"), limit)


def two_checks():
    q = example()
    q["test"].update(
        primary=["AY", "BN"],
        rival=["AN", "BY"],
        scope_match="aggregate",
        control=dict(
            metric="其他地區淨增",
            scope="非調價區",
            period="同季",
            source="公司營運統計",
            yes=">0",
            no="<=0",
            access="public",
        ),
    )
    q.update(proxy=True, expected=">0", alternative="<=0")
    return q


@pytest.mark.parametrize(
    "a,b,ok",
    [
        (">0", "<=0", True),
        (">=0", "<0", True),
        ("=1", "!=1", True),
        ("≤零", ">0", True),
        (">0", "<0", False),
        (">0", "<=1", False),
        (">=0", "<=0", False),
        (">0%", "<=0美元", False),
        ("增加", "下降", False),
        ("收入>0", "成本<=0", False),
        ("未知", "未揭露", False),
    ],
)
def test_complement(a, b, ok):
    assert dc.complementary(a, b) is ok


def test_joint_projection_preserves_both_checks():
    q = two_checks()
    result = compile_rows(q)
    row = result["selected"][0]
    assert row["audit"]["route"] == "paired"
    visible = project(row)
    assert "其他地區" in visible["check"]["metric"]
    assert all("且 對照" in e["expected"] for e in visible["expectations"])
    assert "兩項須合併判讀" in "\n".join(lines(result))
    assert set(c["decision"] for c in row["audit"]["cells"]) == {"mechanism", "rival"}


def test_control_projection_and_impossible_observation():
    q = two_checks()
    q["test"].update(primary=["AY"], rival=["AN", "BN"], access="uncertain")
    row = compile_rows(q)["selected"][0]
    assert row["audit"]["route"] == "control"
    assert project(row)["check"]["source"] == "公司營運統計"
    assert next(c for c in row["audit"]["cells"] if c["code"] == "BY")["decision"] == "neither"
    assert project(row)["expectations"][0]["expected"] == ">0"
    q["test"]["control"]["access"] = "uncertain"
    assert compile_rows(q)["action"] == "stop"


@pytest.mark.parametrize(
    "bad", ["duplicate", "missing", "primary", "control", "unsourced", "bounds", "counter", "overlap"]
)
def test_invalid_plan_never_promoted_to_exploration(bad):
    r = two_checks()
    plan = r["test"]
    if bad == "duplicate":
        plan["primary"] = ["AY", "AY"]
    if bad == "missing":
        plan["primary"] = ["A"]
    if bad == "primary":
        plan["primary"] = ["BN"]
    if bad == "control":
        plan["control"].update({k: r[k] for k in ("metric", "scope", "period")})
    if bad == "unsourced":
        plan["needed"] = "新增 999 億美元"
    if bad == "bounds":
        plan["control"].update(no=">0")
    if bad == "counter":
        r["counter_question"] = r["question"]
        plan["control"]["access"] = "uncertain"
    if bad == "overlap":
        r.update(expected=">=0", alternative="<=0")
    result = compile_rows(r)
    assert not result["pending"] and result["rejected"] and not result["selected"]


@pytest.mark.parametrize("mode", ["proxy", "aggregate", "uncertain", "shared"])
def test_pending_is_a_lead_without_verdict(mode):
    q = example()
    if mode == "proxy":
        q["proxy"] = True
    if mode == "aggregate":
        q["test"]["scope_match"] = "aggregate"
    if mode == "uncertain":
        q["test"]["access"] = "uncertain"
    if mode == "shared":
        q["test"]["primary"] = ["A", "B"]
    result = compile_rows(q)
    assert not result["selected"] and result["action"] == "stop"
    item = result["pending"][0]
    assert item["needed"] and item["lead"]["rival"]
    assert not set(item["lead"]) & {"update", "alternative_update", "audit", "score", "rank"}
    if mode == "shared":
        assert "相同觀察" in item["reason"] and q["metric"] in item["reason"]


def test_leads_never_displace_valid_plans_or_break_cap():
    q = example()
    duplicate = deepcopy(q)
    duplicate["test"]["access"] = "uncertain"
    r = raw("v19_0")["D04"]["candidates"][1]
    r["test"]["access"] = "uncertain"
    result = compile_rows(duplicate, r, q, limit=1)
    assert len(result["selected"]) == len(result["pending"]) == len(result["rejected"]) == 1
    assert "lead" not in result["pending"][0]
    assert result["selected"][0]["question"] == q["question"]


def test_raw_rest_mcp_and_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_MODE", "codex")
    monkeypatch.setenv("RESEARCH_HYPOTHESIS_VERSION", "v19")
    assert configured_adapter().identity["prompt_version"] == 19
    engine = with_generation(Replay("D05", "v19"), "v19")
    db = Store(tmp_path / "test.db")
    client = TestClient(create_app(db, engine))
    assert client.get("/workbench/config").json()["generation"] == "v19"
    data = sample("D05").model_dump(mode="json", exclude_none=True)
    assert client.post("/events/auto?generation=v17", json=data).status_code == 422
    first = client.post("/events/auto", json=data).json()
    assert client.post("/events/auto?generation=v19", json=data).json() == first
    r = db.revision(first["report_id"], 1)
    assert r["auto_questions"]["action"] == "stop" and not r["perspective_questions"]
    assert "探索線索" in r["markdown"] and r["auto_questions"]["pending"][0]["needed"] in r["markdown"]
    mcp = create_server(db, engine)
    args = {"payload": data, "generation": "v19", "request_id": "v19-test-ingestion"}
    msg = asyncio.run(mcp.call_tool("report_auto", args))[1]
    assert msg["report_id"] == first["report_id"] and len(engine.seen) == 1
    engine.arm = "v18"
    old = client.post("/events/auto?generation=v18", json=data).json()
    assert old["report_id"] != first["report_id"] and len(engine.seen) == 2


def test_dated_context_and_no_late_evidence(tmp_path):
    class Dated(Frozen):
        def _generate(self, schema, instruction, inputs):
            if schema is dc.TestedBatch:
                assert inputs["reviewed"] and instruction == dc.PROMPT
                self.seen.append(inputs)
                batch = raw("v19_0")["D04"]
                for q in batch["candidates"]:
                    q["evidence_ids"] = ["S:1"]
                return schema.model_validate(batch)
            return super()._generate(schema, instruction, inputs)

    event = event_for("D04").model_dump(mode="json")
    event["documents"].append(
        dict(
            event["documents"][0],
            id="future",
            paragraphs={"x": "LATE_DATA"},
            published_at="2026-01-01T00:00:00Z",
            obtained_at="2026-01-01T00:00:00Z",
        )
    )
    engine = Dated("D04")
    db = Store(tmp_path / "test.db")
    response = TestClient(create_app(db, engine)).post("/events?generation=v19", json=event)
    assert (
        response.status_code == 200
        and len(engine.seen) == 6
        and "LATE_DATA" not in json.dumps(engine.seen)
    )
    assert db.revision(response.json()["report_id"], 1)["auto_questions"]["verified_sources"]


def test_followup_includes_only_conditional_checks():
    class Check(ScenarioCodex):
        def _generate(self, schema, instruction, data):
            a = data["stored_research"]["auto_questions"]
            assert a["pending"] and not a["selected"] and "audit.route" in instruction
            raise AdapterError("captured")

    report = replay("D05", "v19")
    with pytest.raises(AdapterError, match="captured"):
        Check().answer(report, report["auto_questions"]["pending"][0]["question"])
