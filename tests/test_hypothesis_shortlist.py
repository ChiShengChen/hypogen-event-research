from copy import deepcopy
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from research_app.adapters import Fixture, ScenarioCodex
from research_app.api import create_app
from research_app.hypothesis_shortlist import build_shortlist, shortlist_fields
from research_app.schema import Event
from research_app.store import Store, encode


def evidence(ident="release:1", **changes):
    return {
        "id": ident, "document_id": ident.split(":")[0], "kind": "disclosure", "synthetic": False,
        "published_at": "2025-01-15T09:00:00+00:00", "obtained_at": "2025-01-15T10:00:00+00:00",
        "quote": "Equipment deliveries support revenue; the service business earns recurring fees.",
        **changes,
    }


def main_hypothesis(mechanism="Deliveries increase equipment revenue", **changes):
    return {
        "stance": "bull", "target": "Example", "horizon": "2025-12-31", "mechanism": mechanism,
        "prediction": "Reported equipment revenue increases", "invalidation": "Reported equipment revenue falls",
        "catalyst": "Next quarterly filing", "claim_ids": ["fact:release:1"], **changes,
    }


def scenario(mechanism="Maintenance renewals increase recurring fees", **changes):
    return {
        "title": "Recurring service revenue", "driver": "Renewed maintenance contracts",
        "conditions": ["Customers renew the same service coverage"], "mechanism": mechanism,
        "financial_metric": "Service revenue", "direction": "up", "scale_basis_or_gap": "Renewal volume is missing",
        "baseline": "Unchanged renewal volume", "public_metric": "Service revenue", "public_source": "Quarterly filing",
        "observation_period": "2025 Q2", "review_by": "2025-10-22", "prediction": "Service revenue increases",
        "falsifier": "Service revenue falls", "evidence_ids": ["release:1"], **changes,
    }


def report():
    return {
        "as_of": "2025-01-15T18:00:00+00:00", "target": "Example", "horizon": "2025-12-31",
        "evidence": [evidence()],
        "claims": [{"id": "fact:release:1", "kind": "fact", "evidence_id": "release:1", "text": "Reported deliveries"}],
        "hypotheses": [main_hypothesis()], "business_linkages": [],
        "business_linkage_gap": "No supported second-order business linkage",
        "stance_cases": [{"stance": "bull", "cases": [scenario()], "evidence_gap": None},
                         {"stance": "wait", "cases": [], "evidence_gap": "Renewal volume is missing"}],
    }


def selected(shortlist):
    cards = {card["id"]: card for card in shortlist["candidates"]}
    return [cards[ident] for ident in shortlist["selected_ids"]]


def test_empty_business_field_keeps_main_and_scenario_hypotheses_and_gaps():
    source = report()
    result = build_shortlist(source)
    assert result["version"] == 1
    assert result["selection_method"] == "cross_field_source_order"
    assert [card["source_field"] for card in selected(result)] == ["hypotheses", "stance_cases"]
    assert selected(result)[0]["mechanism"] == source["hypotheses"][0]["mechanism"]
    assert selected(result)[1]["source_paths"] == ["/stance_cases/0/cases/0"]
    assert {gap["text"] for gap in result["gaps"]} >= {
        source["business_linkage_gap"], source["stance_cases"][1]["evidence_gap"],
    }
    assert result["excluded"] == []


def test_delivery_limit_preserves_the_full_pool_and_distinct_shared_source_mechanisms():
    source = report()
    source["hypotheses"].extend([
        main_hypothesis("Input prices reduce margin", stance="bear"),
        main_hypothesis("Tax benefits increase net income"),
    ])
    source["stance_cases"][0]["cases"].append(scenario("Service staffing raises operating costs"))
    result = build_shortlist(source)
    assert len(result["candidates"]) == 5
    assert len(result["selected_ids"]) == 3
    assert [card["mechanism"] for card in selected(result)] == [row["mechanism"] for row in source["hypotheses"]]
    assert {card["mechanism"] for card in result["candidates"]} == {
        row["mechanism"] for row in source["hypotheses"] + source["stance_cases"][0]["cases"]
    }
    assert all(card["evidence_ids"] == ["release:1"] for card in result["candidates"])


@pytest.mark.parametrize("bad_evidence", [
    evidence("bad:1", published_at="2025-01-16T00:00:00+00:00"),
    evidence("bad:1", obtained_at="2025-01-16T00:00:00+00:00"),
    evidence("bad:1", kind="scenario"),
    evidence("bad:1", synthetic=True),
    evidence("bad:1", published_at="2025-01-15T09:00:00"),
    evidence("bad:1", obtained_at=None),
    None,
], ids=["future-publication", "late-acquisition", "scenario", "synthetic", "naive-time", "missing-time", "unknown"])
def test_any_ineligible_citation_excludes_the_whole_candidate(bad_evidence):
    source = report()
    if bad_evidence:
        source["evidence"].append(bad_evidence)
    source["claims"].append({"id": "fact:bad:1", "kind": "fact", "evidence_id": "bad:1"})
    source["hypotheses"][0]["claim_ids"].append("fact:bad:1")
    source["stance_cases"][0]["cases"][0]["evidence_ids"].append("bad:1")
    result = build_shortlist(source)
    assert result["candidates"] == [] and result["selected_ids"] == []
    assert {row["source_path"] for row in result["excluded"]} == {
        "/hypotheses/0", "/stance_cases/0/cases/0",
    }
    assert all(row["reason"] for row in result["excluded"])


def test_claim_resolution_preserves_assumptions_without_turning_them_into_evidence():
    source = report()
    source["claims"].append({"id": "analyst-premise", "kind": "assumption", "assumption_id": "volume-growth",
                             "text": "Assume renewal volume increases"})
    source["hypotheses"][0]["claim_ids"].append("analyst-premise")
    source["hypotheses"].append(main_hypothesis("Assumption only", claim_ids=["analyst-premise"]))
    source["hypotheses"].append(main_hypothesis("Unknown claim", claim_ids=["fact:release:1", "unknown-claim"]))
    result = build_shortlist(source)
    card = next(row for row in result["candidates"] if row["source_field"] == "hypotheses")
    assert card["evidence_ids"] == ["release:1"]
    assert card["assumption_ids"] == ["analyst-premise"]
    assert {row["source_path"] for row in result["excluded"]} == {"/hypotheses/1", "/hypotheses/2"}


def test_only_equivalent_complete_candidates_deduplicate_and_keep_all_provenance():
    source = report()
    source["hypotheses"].append(deepcopy(source["hypotheses"][0]))
    source["hypotheses"].append(main_hypothesis(invalidation="Reported deliveries are cancelled"))
    result = build_shortlist(source)
    mains = [card for card in result["candidates"] if card["source_field"] == "hypotheses"]
    assert len(mains) == 2
    assert mains[0]["source_paths"] == ["/hypotheses/0", "/hypotheses/1"]
    assert mains[1]["source_paths"] == ["/hypotheses/2"]
    assert mains[0]["id"] != mains[1]["id"]


def test_shortlist_is_deterministic_nonmutating_and_offline(monkeypatch):
    source = report()
    original = deepcopy(source)

    def forbidden(*args, **kwargs):
        pytest.fail("Shortlist construction must not call a model or make an HTTP request")

    monkeypatch.setattr(ScenarioCodex, "_generate", forbidden)
    monkeypatch.setattr(httpx, "post", forbidden)
    first = build_shortlist(source)
    assert build_shortlist(source) == first
    assert source == original
    wrapped = shortlist_fields(source | {"hypothesis_shortlist": first})
    assert wrapped == {"hypothesis_shortlist": first}
    assert "hypothesis_shortlist" not in source


class ShortlistScenarioCodex(ScenarioCodex):
    def __init__(self):
        super().__init__()
        self.answer_payloads = []
        self.generation_calls = 0

    def _generate(self, schema, instruction, data):
        if schema is self.hypothesis_schema:
            self.generation_calls += 1
            base = Fixture().hypotheses(data).model_dump()
            return schema(**base, business_linkages=[], business_linkage_gap="尚無跨業務傳導。", stance_cases=[{
                "stance": "bull", "cases": [
                    scenario("光學元件擴產提高可交付設備數", title="光學供應瓶頸緩解",
                             evidence_ids=["asml-annual:supplier"]),
                    scenario("高數值孔徑設備完成驗收才認列收入", title="設備驗收時點",
                             evidence_ids=["high-na-order:order"]),
                ], "evidence_gap": None,
            }])
        self.answer_payloads.append(data)
        linkage = {
            "linked_stance": "bull", "scope": "internal", "origin_business": "EUV 訂單",
            "origin_evidence_ids": ["asml-q3:actual"], "affected_company": "ASML", "affected_business": "設備產量",
            "affected_evidence_ids": ["asml-annual:supplier"], "mechanism": "光學供應改善才可能讓新增訂單轉成設備交付。",
            "baseline": "光學供應能力不變。", "condition": "公司確認光學供應增加且設備完成交付。",
            "financial_effect": "設備交付後營收才可能增加，金額待查。", "alternative_explanation": "訂單仍可能延後驗收。",
            "metric": "設備交付台數", "observation_period": "2025 年", "public_source": "ASML 年報",
            "deadline": "2025-12-31", "prediction": "設備交付台數增加。", "invalidation": "設備交付台數減少。",
            "ranking_reason": "先確認可交付供應與營收認列。",
        }
        return schema(answer="依原始公告核對光學供應與交付條件。", evidence_ids=["asml-annual:supplier"], gaps=[],
                      coverage=[{"requirement": "光學供應與交付", "status": "answered"}], calculation_ids=[],
                      business_linkages=[linkage], business_linkage_gap=None)


def test_api_markdown_and_followup_refresh_shortlist_without_mutating_parent(tmp_path):
    event = Event.model_validate_json(Path("research_app/examples/asml-q3.json").read_text())
    event = event.model_copy(update={"research_horizon": "2025-12-31"})
    engine = ShortlistScenarioCodex()
    store = Store(tmp_path / "shortlist.sqlite")
    with TestClient(create_app(store, engine)) as client:
        created = client.post("/events", json=event.model_dump(mode="json"))
        assert created.status_code == 200, created.text
        root = f"/reports/{created.json()['report_id']}"
        parent = client.get(f"{root}/revisions/1").json()
        parent_shortlist = parent["hypothesis_shortlist"]
        assert parent["business_linkages"] == []
        assert {card["source_field"] for card in selected(parent_shortlist)} == {"hypotheses", "stance_cases"}
        assert "## 跨欄假說清單" in parent["markdown"]
        assert "### 其餘候選" in parent["markdown"]
        assert "高數值孔徑設備完成驗收才認列收入" in parent["markdown"].split("### 其餘候選", 1)[1]

        response = client.post(f"{root}/questions", json={
            "parent_revision": 1, "question": "光學供應改善如何影響設備交付？", "evidence_search": "off",
        })
        assert response.status_code == 200, response.text
        answer = response.json()
        child = client.get(f"{root}/revisions/{answer['child_revision']}").json()
        assert child["revision_kind"] == "linkage_follow_up"
        assert child["hypothesis_shortlist"] == answer["hypothesis_shortlist"]
        assert "hypothesis_shortlist" not in child["evidence_followups"][-1]["answer"]
        assert selected(child["hypothesis_shortlist"])[0]["source_field"] == "business_linkages"
        assert child["hypothesis_shortlist"]["selected_ids"] != parent_shortlist["selected_ids"]
        assert engine.answer_payloads[0]["stored_research"]["hypothesis_shortlist"] == parent_shortlist
        assert "## 跨欄假說清單" in child["markdown"]
        assert all(card["mechanism"] in child["markdown"] for card in selected(child["hypothesis_shortlist"]))
        assert client.get(f"{root}/revisions/1").json() == parent
        assert engine.generation_calls == 1

    reopened = Store(store.path)
    assert reopened.revision(created.json()["report_id"], 1) == parent
    assert reopened.revision(created.json()["report_id"], answer["child_revision"])["hypothesis_shortlist"] == child["hypothesis_shortlist"]


def test_v8_calculation_branch_keeps_legacy_parent_and_avoids_model_regeneration(tmp_path):
    event = Event.model_validate_json(Path("research_app/fixtures/shutdown.json").read_text())
    store = Store(tmp_path / "legacy.sqlite")
    report_id = store.create(event, Fixture())["report_id"]
    with store.connection() as db:
        payload = json.loads(db.execute("SELECT report FROM revisions WHERE report_id=? AND revision=1", (report_id,)).fetchone()[0])
        payload["report_version"] = 8
        payload.pop("hypothesis_shortlist", None)
        db.execute("UPDATE revisions SET report=? WHERE report_id=? AND revision=1", (encode(payload), report_id))

    class NoRegeneration(Fixture):
        def hypotheses(self, context):
            pytest.fail("A calculation-only v8 branch must reuse its frozen hypotheses")

    with TestClient(create_app(store, NoRegeneration())) as client:
        root = f"/reports/{report_id}"
        parent = client.get(f"{root}/revisions/1").json()
        response = client.post(f"{root}/questions", json={
            "parent_revision": 1, "question": "重算 300 批", "overrides": {"lots": 300},
        })
        assert response.status_code == 200, response.text
        child = client.get(f"{root}/revisions/{response.json()['child_revision']}").json()
        assert child["hypotheses"] == parent["hypotheses"]
        assert child["model_outputs"]["incremental_eps"] == "-0.024"
        assert child["hypothesis_shortlist"]["candidates"] == []
        assert client.get(f"{root}/revisions/1").json() == parent
