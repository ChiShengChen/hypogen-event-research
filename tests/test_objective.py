"""End-to-end guardrails for opt-in hypothesis review. No model access."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from research_app.adapters import AdapterError, Fixture
from research_app.api import create_app
from research_app.hypothesis_shortlist import build_shortlist
from research_app.objective import review, Edit

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def draft():
    return json.loads((ROOT / "docs/guidance-table/scenario-draft.json").read_text())


def patch(data):
    c = next(x for x in data["candidates"] if x["source_field"] == "hypotheses")
    return dict(
        parent_id=c["id"],
        evidence_id="asml-q3:actual",
        baseline="Q3 EUV 訂單約 14 億歐元",
        mechanism="擴產時程恢復會帶動追加採購",
        condition="若客戶重排驗收時程並補單",
        financial_effect="訂單回升但營收仍待交付",
        public_check="查次年上半年各季業績公告",
        prediction="有季度訂單金額高於基準",
        invalidation="各季金額均未超出基準",
        rival="產品組合變貴也能拉高金額",
        discriminator="另查管理層對客戶補單的說明",
    )


def test_preserve_and_feedback(draft):
    frozen = deepcopy(draft)
    inputs = []

    def generate(schema, prompt, data):
        inputs.append(deepcopy(data))
        assert schema == Edit
        assert "discriminator" in schema.model_fields
        assert "model_inputs" not in data and "assessment" not in data
        return schema(**patch(data))

    result = review(draft, 2, generate)
    assert [r["status"] for r in result["trace"]] == ["improved", "no_gain"]
    assert inputs[1]["previous_attempt"]["status"] == "improved"
    assert inputs[1]["current"] == result["trace"][0]["after"] == result["final"]
    assert inputs[1]["current"]["objective"] > result["initial"]["objective"]
    assert len(inputs[0]["candidates"]) == 7
    assert len(inputs[1]["candidates"]) == 8
    assert (
        len(
            set(
                x["root_id"]
                for x in result["candidates"]
                if x["id"] in result["final"]["selected_ids"]
            )
        )
        == 3
    )
    assert result["original_selected_ids"] == build_shortlist(frozen)["selected_ids"]
    assert draft == frozen


@pytest.mark.parametrize(
    ("replace", "reason"),
    [
        (dict(parent_id="nonexistent"), "unknown_parent"),
        (dict(evidence_id="high-na-order:order"), "citation_outside_parent"),
        (dict(baseline="虛構的比較基準與數字"), "missing_exact_span"),
        (dict(baseline="Q3 EUV 訂單約 1"), "partial_number"),
        (dict(financial_effect="新增訂單達２０億元"), "unverified_number"),
        (dict(public_check="來源 https://unverified.invalid"), "unverified_reference"),
        (dict(invalidation="有季度訂單金額高於基準"), "blank_duplicate_or_length"),
        (dict(rival=""), "blank_duplicate_or_length"),
    ],
)
def test_reject_unsupported(draft, replace, reason):
    result = review(draft, 1, lambda cls, p, data: {**patch(data), **replace})
    assert result["trace"][0]["status"] == reason
    assert result["initial"] == result["final"]
    assert len(result["candidates"]) == 7


def test_failed_generation_keeps_valid_edit(draft):
    def generator(cls, p, data):
        if data["previous_attempt"]:
            raise AdapterError("do not expose private service details")
        return patch(data)

    result = review(draft, 2, generator)
    assert result["trace"][-1]["status"] == "generation_failed"
    assert result["final"] == result["trace"][0]["after"]
    assert "private service" not in str(result)


def test_recheck_citations_and_skip_no_evidence(draft):
    draft["hypothesis_shortlist"] = build_shortlist(draft)
    for e in draft["evidence"]:
        e["obtained_at"] = "2099-01-01T00:00:00Z"
    out = review(draft, 2, lambda *_: pytest.fail("unexpected call"))
    assert out["trace"] == [] and out["candidates"] == [] and out["evidence"] == {}
    assert out["excluded"] and out["final"]["objective"] == 0


def test_duplicate_ids_fail_closed(draft):
    draft["evidence"].append(draft["evidence"][0])
    with pytest.raises(AdapterError):
        review(draft)


def test_api_is_explicit_and_read_only(draft):
    class DB:
        def revision(self, id, v):
            assert (id, v) == ("asml", 1)
            return {**draft, "report_id": id, "revision": v}

    class Engine:
        count = 0

        def _generate(self, cls, p, data):
            self.count += 1
            return patch(data)

    engine = Engine()
    client = TestClient(create_app(DB(), engine))
    path = "/reports/asml/revisions/1"
    before = client.get(path).json()
    url = path + "/hypothesis-review"
    assert client.get(url).status_code == 405
    assert client.post(url, json={}).json()["trace"] == []
    for invalid in [-1, 3, True, "2", 1.5]:
        assert client.post(url, json={"rounds": invalid}).status_code == 422
    assert engine.count == 0
    result = client.post(url, json={"rounds": 2}).json()
    assert engine.count == 2 and result["report_id"] == "asml"
    assert result["trace"][-1]["status"] == "no_gain"
    assert client.get(path).json() == before
    assert (
        TestClient(create_app(DB(), Fixture()))
        .post(url, json={"rounds": 1})
        .status_code
        == 502
    )
