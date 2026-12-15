"""V17 production path with frozen role data and deliberately broken model changes."""
import asyncio
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from research.adaptive_generation.v17.replay import read, Replay
from research_app.adapters import with_generation, configured_adapter, LinkedFixture, AdapterError
from research_app.api import create_app
from research_app.competing import has_threshold, market_context
from research_app.mcp_server import create_server
from research_app.research import build_report
from research_app.schema import Event
from research_app.store import Store


def run(engine, payload=None):
    return build_report(Event.model_validate(payload or read("costco.json")), with_generation(engine, "v17"))


def test_independent_inputs_repair_and_rejection():
    engine = Replay()
    report = run(engine)
    assert len(engine.calls) == 5
    assert [x["stance"] for x in engine.calls[:4]] == ["bull", "base", "bear", "wait"]
    assert all("drafts" not in x for x in engine.calls[:4])
    assert len({json.dumps({**x, "stance": ""}) for x in engine.calls[:4]}) == 1
    assert engine.calls[-1]["flagged_numbers"]["bull"] == ["10"]
    assert "10美元" in engine.calls[-1]["drafts"]["bull"]["driver"]
    assert "10美元" not in report["markdown"]
    assert "損益翻轉" in report["markdown"] and "預期差未知" in report["markdown"]
    assert "10% and 9%" not in json.dumps(engine.calls)
    assert set(report["competition"]["accepted"]) == {"base", "bull"}
    assert set(report["competition"]["gaps"]) == {"bear", "wait"}
    assert report["hypothesis_shortlist"]["selection_method"] == "reviewed_mechanisms"
    assert report["hypothesis_shortlist"]["candidates"][0]["stance"] == "base"
    assert len(report["hypothesis_shortlist"]["candidates"]) == 2
    assert [h["stance"] for h in report["hypotheses"]] == ["bull"]


@pytest.mark.parametrize("change", ["absent", "future", "late", "synthetic", "unspecified", "scenario"])
def test_untrusted_evidence_cannot_generate_a_stance(change):
    engine = Replay()
    payload = read("costco.json")
    payload["perspective_count"] = 3
    if change == "absent":
        payload["documents"] = []
    for doc in payload["documents"]:
        if change == "future":
            doc["obtained_at"] = doc["published_at"] = "2025-12-20T00:00:00Z"
        elif change == "late":
            doc["obtained_at"] = "2025-01-01T00:00:00Z"
        elif change == "synthetic":
            doc["synthetic"] = True
        else:
            doc["kind"] = change
    report = run(engine, payload)
    assert not engine.calls and not report["hypotheses"]
    assert not report["hypothesis_shortlist"]["selected_ids"]
    assert len(report["competition"]["gaps"]) == 4


@pytest.mark.parametrize("defect", ["bad_number", "bad_deadline", "past", "bad_ref", "no_review",
                                    "duplicate_review", "bad_rule", "bad_patch", "same", "no_mechanism"])
def test_invalid_or_unreviewed_card_never_promoted(defect):
    engine = Replay()
    raw = engine.responses["bull"]["case"]
    items = engine.responses["review"]["items"]
    review = items[0]
    if defect == "bad_number":
        review["patches"][0]["value"] = "沒有來源的預測為9102萬"
    elif defect == "bad_deadline":
        raw["review_by"] = "2026-01-01"
    elif defect == "past":
        raw["review_by"] = "2024-07-10"
    elif defect == "bad_ref":
        raw["evidence_ids"].append("future:else")
    elif defect == "no_review":
        items.pop(0)
    elif defect == "duplicate_review":
        assert len(items) == 4
        items[-1] = deepcopy(review)
    elif defect == "bad_rule":
        review["test"]["threshold"] = "-8"
    elif defect == "bad_patch":
        review["patches"].append(review["patches"][0])
    elif defect == "same":
        review["patches"][-1]["value"] = review["patches"][-2]["value"]
    else:
        raw["mechanism"] = "。"
    report = run(engine)
    assert "bull" in report["competition"]["gaps"]
    assert [c["stance"] for c in report["hypothesis_shortlist"]["candidates"]] == ["base"]


def test_unavailable_vs_a_real_abstention():
    class Unavailable(Replay):
        def _generate(self, schema, instruction, data):
            raise AdapterError("bad service")
    with pytest.raises(AdapterError):
        run(Unavailable())
    engine = Replay()
    for side in ["bear", "bull", "wait", "base"]:
        engine.responses[side] = {"case": None, "gap": "無相關資料"}
    assert not run(engine)["hypotheses"] and len(engine.calls) == 4


def test_reviewer_order_cannot_move_a_stance():
    engine = Replay()
    first = run(engine)
    engine.responses["review"]["items"].reverse()
    assert run(engine)["hypothesis_shortlist"] == first["hypothesis_shortlist"]


def test_config_cli_and_api_do_not_promote_experiment(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_MODE", "live")
    monkeypatch.delenv("RESEARCH_HYPOTHESIS_VERSION", raising=False)
    default = configured_adapter()
    monkeypatch.setenv("RESEARCH_HYPOTHESIS_VERSION", "v17")
    v17 = configured_adapter()
    assert v17.prompt_version == 17 and with_generation(v17, "v12").identity == default.identity
    assert with_generation(with_generation(v17, "v16"), "v17").hypothesis_extension == default.hypothesis_extension
    db = Store(tmp_path / "db")
    fixture = TestClient(create_app(db, LinkedFixture()))
    assert fixture.post("/events?generation=v17", json=read("costco.json")).status_code == 422


def start(tmp_path):
    engine = Replay()
    db = Store(tmp_path / "db")
    client = TestClient(create_app(db, engine))
    event = read("costco.json")
    response = client.post("/events?generation=v17", json=event)
    assert response.status_code == 200, response.text
    assert client.post("/events?generation=v17", json=event).json() == response.json()
    assert TestClient(create_app(db, with_generation(engine, "v17"))).post("/events", json=event).json() == response.json()
    assert len(engine.calls) == 5
    path = "/reports/" + response.json()["report_id"] + "/revisions/1"
    return client, path


def observation(item):
    return {**read("actual.json"), **{k: item[k] for k in ["metric", "period", "card_id"]}}


def test_follow_up_is_separate_immutable_and_resolves_only_metric(tmp_path):
    client, path = start(tmp_path)
    before = client.get(path).json()
    assert client.get(path + "/joint").status_code == 200
    assert client.get(path + "/hypothesis-tree").status_code == 200
    endpoint = path + "/observations"
    items = client.get(endpoint).json()["items"]
    for item in items:
        body = observation(item)
        result = client.post(endpoint, json=body)
        assert result.status_code == 200, result.text
        assert result.json()["proxy"] is True
        expected = "met" if item["stance"] == "bull" else "missed"
        assert result.json()["outcome"] == expected
        assert client.post(endpoint, json=body).json() == result.json()
        assert client.post(endpoint, json={**body, "value": "9"}).status_code == 422
    assert {x["status"] for x in client.get(endpoint).json()["items"]} == {"met", "missed"}
    assert client.get(path).json() == before


@pytest.mark.parametrize("field,value", [
    ("metric", "其他"), ("period", "FY2024"), ("unit", "USD"), ("value", "11"),
    ("excerpt", "total 110%"), ("excerpt", "total -10%"), ("excerpt", "net 10 dollars"),
    ("card_id", "other"), ("published_at", "2024-07-01T00:00:00Z"),
    ("published_at", "2025-07-11T00:00:00Z"), ("source", "file:///not-a-filing"),
])
def test_unsafe_observations(tmp_path, field, value):
    client, path = start(tmp_path)
    url = path + "/observations"
    reading = observation(client.get(url).json()["items"][0])
    assert client.post(url, json={**reading, field: value}).status_code == 422
    assert not any(r["resolution"] for r in client.get(url).json()["items"])


def test_mcp_replay(tmp_path):
    server = create_server(Store(tmp_path / "db"), Replay())

    def call(tool, **params):
        return asyncio.run(server.call_tool(tool, params))[1]

    created = call("report_create", event=read("costco.json"), generation="v17", request_id="costco-case-v17")
    assert created["report"]["competition"]["calls"] == 5
    keys = dict(report_id=created["report_id"], revision=1)
    item = call("report_observations", **keys)["items"][0]
    result = call("report_observe", **keys, observation=observation(item), request_id="costco-reading")
    assert result["outcome"] == "missed"


def test_units_and_bridge_are_separate_from_the_model():
    assert has_threshold("年增 8.0％", "8", "%")
    assert not has_threshold("增量 18%", "8", "%")
    assert not has_threshold("減少 −8%", "8", "%")
    payload = json.loads(Path("research_app/examples/asml-earnings.json").read_text())
    plan = payload["earnings_plan"]
    plan["references"].append({**plan["references"][0], "kind": "consensus", "provider": "test"})
    plan["valuation"].update(market_price="500", price_at=plan["references"][0]["available_at"],
                             price_evidence_id=plan["references"][0]["evidence_ids"][0])
    engine = Replay()
    for side in ("bull", "bear", "base", "wait"):
        engine.responses[side] = {"case": None, "gap": "無新增證據"}
    market = run(engine, payload)["competition"]["market"]
    assert all("earnings_plan" not in packet for packet in engine.calls)
    assert Decimal(market["comparisons"][0]["midpoint_delta"]) == Decimal("467000000")
    assert {row["stance"]: row["implied_eps"] for row in market["implied"]}["base"] == "20"
    event = Event.model_validate_json(Path("research_app/fixtures/shutdown.json").read_text())
    report = build_report(event, with_generation(Replay(), "v17"))
    assert market_context(report)["sensitivity"]["min_profitable_lots"] == 401


def test_opposite_rule_cannot_invert_or_silently_settle_a_prediction():
    engine = Replay()
    engine.responses["review"]["items"][0]["test"]["op"] = "lt"
    rep = run(engine)
    assert "方向" in rep["competition"]["gaps"]["bull"]
    engine = Replay()
    patches = engine.responses["review"]["items"][0]["patches"]
    next(p for p in patches if p["field"] == "prediction")["value"] = "有機會跨過8%關卡"
    report = run(engine)
    bull = next(c for c in report["hypothesis_shortlist"]["candidates"] if c["stance"] == "bull")
    assert bull["test"] is None


def test_no_other_model_sees_unverified_or_later_text():
    payload = read("costco.json")
    origin = payload["documents"][0]
    for i, patch in enumerate((dict(synthetic=True), dict(kind="scenario"),
                               dict(kind="unspecified"), dict(obtained_at="2026-01-01T00:00:00Z"))):
        payload["documents"].append({**origin, **patch, "id": f"ignored{i}",
                                     "paragraphs": {"x": "NEVER_SEND_THIS"}})
    engine = Replay()
    run(engine, payload)
    assert "NEVER_SEND_THIS" not in json.dumps(engine.calls)


def test_one_failed_call_is_a_visible_gap():
    class BrokenOne(Replay):
        def _generate(self, schema, instruction, data):
            if data.get("stance") == "bull":
                raise AdapterError("private message not for user")
            return super()._generate(schema, instruction, data)

    report = run(BrokenOne())
    assert report["competition"]["errors"] == ["bull"]
    assert "private message" not in str(report)
    assert report["competition"]["accepted"] == ["base"]


def test_costco_offline_resolution_matches_archive():
    from research.adaptive_generation.v17.audit import costco
    assert costco() == read("audit.json")["historical_costco"]


def test_release_gate_rejects_development_and_duplicate_packets():
    from research.adaptive_generation.v17.release_gate import Result, score
    rows = []
    groups = ["earnings", "policy", "supply", "technology", "transaction", "breaking"]
    for i in range(100):
        thin = i % 5 == 0
        n = 0 if thin else 4
        rows.append(Result(event_id=str(i), family=groups[i % 6], cutoff="2026-12-15T00:00:00Z",
                           source_sha256=f"{i:064x}", unseen=True, sufficient=not thin, delivered=True,
                           stances=n, cards=n, distinct=n, checkable=n, unsupported_material_numbers=0,
                           abstained=thin, matching_budget=True, judge_id="mock", blinded_first="A",
                           blinded_swapped="B", v17_first="A"))
    assert score(rows)["passed"] and not score(rows[:-1])["passed"]
    assert not score([r for r in rows if r.sufficient])["passed"]
    assert not score([])["passed"]
    with pytest.raises(ValueError):
        score(rows + rows[:1])
    with pytest.raises(ValueError):
        Result.model_validate({**rows[0].model_dump(), "unseen": False})
    assert rows[0].model_copy(update={"blinded_swapped": "A"}).preference() == .5
    rows[1].unsupported_material_numbers = 1
    assert not score(rows)["passed"]


def test_live_adapter_uses_five_separate_one_turn_messages(monkeypatch):
    import httpx
    calls = []
    replies = read("responses.json")

    def post(url, **kwargs):
        messages = kwargs["json"]["messages"]
        assert [x["role"] for x in messages] == ["system", "user"]
        data = json.loads(messages[1]["content"])
        side = data.get("stance", "review")
        calls.append(side)
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content": json.dumps(replies[side])}}]})

    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setenv("RESEARCH_MODE", "live")
    monkeypatch.setenv("RESEARCH_LLM_API_KEY", "mock")
    monkeypatch.setenv("RESEARCH_LLM_MODEL", "test")
    monkeypatch.setenv("RESEARCH_HYPOTHESIS_VERSION", "v17")
    report = build_report(Event.model_validate(read("costco.json")), configured_adapter())
    assert calls == ["bull", "base", "bear", "wait", "review"]
    assert len(report["competition"]["accepted"]) == 2
