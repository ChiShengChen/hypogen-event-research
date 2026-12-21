"""API, MCP, archive and rank tests exercise production V18 with independent responses."""

from decimal import Decimal
from fractions import Fraction
import asyncio
import base64
import json

import pytest
from fastapi.testclient import TestClient

from research_app.adapters import AdapterError, LinkedFixture, ScenarioCodex, with_generation
from research_app.api import create_app
from research_app.auto_questions import AutoBatch, compile_batch, quantities, rejection
from research_app.auto_select import select
from research_app.mcp_server import create_server
from research_app.store import Store
from research.adaptive_generation.v18.design import Frozen, event_for, load, packet
from research.adaptive_generation.v18.examples import Example, replay, request, sample


@pytest.mark.parametrize("name,n", [("costco", 3), ("asml", 3)])
def test_no_prompt(name, n, tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_SEARCH_MODE", "live")
    engine = Example(name)
    client = TestClient(create_app(Store(tmp_path / "x"), engine))
    data = sample(name).model_dump(mode="json", exclude_none=True)
    created = client.post("/events/auto", json=data)
    assert created.status_code == 200
    assert client.post("/events/auto", json=data).json() == created.json()
    assert engine.calls == [request(name)["data"]]
    report = client.get(f"/reports/{created.json()['report_id']}/revisions/1").json()
    auto = report["auto_questions"]
    assert len(auto["selected"]) == len(report["perspective_questions"]) == n
    if name == "costco":
        # The available derived figure is rounded to -7.69%, which alone does
        # not establish the candidate's exact -100/13% threshold.
        assert any("首輪續約率" in x["question"] for x in auto["rejected"])
    assert not report["evidence"] and not auto["verified_sources"] and not report["hypotheses"]
    assert report["target"] == auto["target"] and "competition" not in report
    assert "來源" in report["markdown"] and auto["selected"][0]["question"] in report["markdown"]
    assert all(
        not x["evidence_ids"] and "未核實" in x["assumption"] for x in auto["finance"]["calculations"]
    )
    assert not engine.identity["prompt_version"] == 18


def test_without_optional_fields(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_SEARCH_MODE", "live")
    db = Store(tmp_path / "db")
    adapter = Example("costco")
    client = TestClient(create_app(db, adapter))
    result = client.post("/events/auto", json={"text": sample("costco").text})
    assert result.status_code == 200
    item = db.revision(result.json()["report_id"], 1)
    assert item["auto_questions"]["limit"] == 6
    assert db.event(item["report_id"]).search_mode == "off"
    assert item["auto_questions"]["top_tied"]
    assert "並列" in item["assessment"]["next_check"]
    assert "並列" in item["markdown"]


def test_unsupported_input(tmp_path):
    db = Store(tmp_path / "db")
    for engine in [LinkedFixture(), Example("costco")]:
        client = TestClient(create_app(db, engine))
        for data in (
            {},
            {"url": "https://wrong.invalid/a"},
            {"text": "a", "url": "https://www.sec.gov"},
            {"pdf_base64": "invalid==="},
            {"text": "a", "max_questions": 7},
        ):
            assert client.post("/events/auto", json=data).status_code == 422
    assert (
        TestClient(create_app(db, LinkedFixture())).post("/events/auto", json={"text": "a"}).status_code
        == 422
    )


def test_auto_import_paths_and_times(tmp_path, monkeypatch):
    from research_app import auto_intake

    def capture(mode, data):
        assert mode in ("url", "pdf")
        return sample("asml").text

    monkeypatch.setattr(auto_intake, "_bounded", capture)
    engine = Example("asml")
    client = TestClient(create_app(Store(tmp_path / "db"), engine))
    for payload in (
        {"url": "https://www.sec.gov/Archives/sample.htm"},
        {"pdf_base64": base64.b64encode(b"%PDF-").decode()},
    ):
        assert client.post("/events/auto", json=payload).status_code == 200
        assert engine.calls[-1]["evidence"] == [] and engine.calls[-1]["reviewed"] == []


def test_structured_review_and_historical_gate(tmp_path):
    draft = load("v18")["D04"]
    e = Frozen("D04", draft)
    db = Store(tmp_path / "db")
    cli = TestClient(create_app(db, e))
    data = event_for("D04").model_dump(mode="json")
    late = dict(
        data["documents"][0],
        id="late",
        published_at="2026-02-12T00:00:00Z",
        obtained_at="2026-02-12T00:00:00Z",
        paragraphs={"x": "FUTURE_HIDDEN"},
    )
    data["documents"].append(late)
    r = cli.post("/events?generation=v18", json=data)
    assert r.status_code == 200
    report = db.revision(r.json()["report_id"], 1)
    assert len(e.seen) == 6 and "FUTURE_HIDDEN" not in json.dumps(e.seen)
    assert e.seen[-1]["reviewed"] and all(r["flip"] and r["rival"] for r in e.seen[-1]["reviewed"])
    assert (
        report["auto_questions"]["verified_sources"] and report["auto_questions"]["reviewed_count"] == 2
    )
    assert "## V17 交叉覆核" not in report["markdown"]
    old = cli.post("/events?generation=v17", json=data)
    assert old.status_code == 200 and old.json()["report_id"] != r.json()["report_id"]
    assert "auto_questions" not in db.revision(old.json()["report_id"], 1)


def test_mcp_and_preset(tmp_path):
    e = with_generation(Example("costco"), "v18")
    db = Store(tmp_path / "db")
    client = TestClient(create_app(db, e))
    assert client.get("/workbench/config").json()["generation"] == "v18"
    mcp = create_server(db, e)

    def run():
        return asyncio.run(
            mcp.call_tool(
                "report_auto",
                {"payload": {"text": sample("costco").text}, "request_id": "sample-v18-questions"},
            )
        )[1]

    a = run()
    assert a == run() and len(e.calls) == 1 and a["report"]["auto_questions"]["selected"]


def test_bad_evidence_and_abstention():
    data = packet("D10", "v18")
    batch = AutoBatch.model_validate(load("v18")["D10"])
    batch.candidates[0].evidence_ids = ["unknown:paragraph"]
    batch.candidates[1].evidence_ids = []
    out = compile_batch(batch, data, 2)
    assert out["action"] == "stop" and not out["selected"] and len(out["rejected"]) == 2
    assert not compile_batch(batch.model_copy(update={"candidates": []}), data, 3)["selected"]


@pytest.mark.parametrize(
    "a,b", [("> -10%（年增率）", "< 0%（年增率）"), ("> -10%", "< 0%"), ("持平", "持平。")]
)
def test_overlap_or_same_check(a, b):
    r = load("v18")["D10"]["candidates"][0]
    row = dict(r, expected=a, alternative=b)
    assert not select([row])["selected"]


def test_punctuation_ties_and_cap():
    batch = AutoBatch.model_validate(load("costco"))
    data = request("costco")["data"]
    old = compile_batch(batch, data, 4)
    batch.candidates.reverse()
    for r in batch.candidates:
        r.mechanism += "。"
        r.question += "？"
    new = compile_batch(batch, data, 4)
    assert old["top_tied"] and new["top_tied"]
    assert [(r["driver"], r["rank"]) for r in old["selected"]] == [
        (r["driver"], r["rank"]) for r in new["selected"]
    ]
    one = compile_batch(batch, data, 1)
    assert one["top_tied"] and one["cutoff_tied"] and len(one["selected"]) == 1


def test_sign_boundary_is_not_an_invented_amount():
    row = load("v18")["D06"]["candidates"][0]
    data = packet("D06", "v18")
    assert rejection(row, data) is None
    for text in ("營收為0美元", "新增50億歐元", "銷售額$4,500", "預測成長19%"):
        assert rejection(dict(row, baseline=text), data)
    assert quantities("50億美元") != quantities("50億歐元")
    assert quantities("−100/13%") == {(Fraction(-100, 13), "%")}
    assert quantities("US$4,500") and quantities("$4,500")
    assert quantities("持平為0%") == set()


def test_followup_has_the_selected_contrast():
    report = replay("costco")
    first = report["auto_questions"]["selected"][0]

    class Capture(ScenarioCodex):
        def _generate(self, schema, instruction, data):
            stored = data["stored_research"]["auto_questions"]
            assert stored["selected"] == [first] and stored["finance"]["calculations"]
            assert not data["report"]["evidence"] and "conditional" in instruction
            raise AdapterError("captured")

    with pytest.raises(AdapterError, match="captured"):
        Capture().answer(report, first["question"])
