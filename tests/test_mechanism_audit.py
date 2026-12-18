"""A financial outcome never acts as evidence for the registered mechanism."""

import json
from copy import deepcopy

import pytest
from pydantic import ValidationError

from research.industry.forecast.v25 import study
from research_app import causal_graph, causal_model, causal_session
from research_app.adapters import Fixture
from research_app.mechanism_audit import audit
from research_app.schema import Event
from research_app.store import Store


@pytest.fixture
def ledger(tmp_path):
    db = Store(tmp_path / "audit.sqlite")
    event = Event(event_text="自研 ASIC 與 GPU 淨價", research_target="GPU", as_of="2024-09-30T12:00:00Z")
    rid = db.create(event, Fixture())["report_id"]
    draft = causal_graph.drafts(db.revision(rid, 1))[0]
    plan = study.gpu().model_copy(update={k: draft[k] for k in ("card_id", "original_sha256")})
    entry = causal_session.register(db, rid, 1, plan)

    def append(*items):
        nonlocal entry
        for item in items:
            if isinstance(item, str):
                actual = causal_model.Actual(
                    key=plan.baseline.key, eps=item, quote=f"EPS {item}", source="財報", **study.SIM
                )
                update = causal_session.Update(version=entry["version"], actual=actual)
            else:
                update = causal_session.Update(version=entry["version"], finding=item)
            entry = causal_session.update(db, rid, 1, entry["id"], update)
        return entry

    return plan, append


def node(result, key):
    return next(n for n in result["nodes"] if n["id"] == key)


def test_missing_eps_unknown_and_partial_credibility(ledger):
    plan, append = ledger
    empty = audit(append())
    assert empty["at_resolution"] is None and empty["status"] == "pending_eps"
    assert empty["eps"] == {
        "predicted": "0.92",
        "actual": None,
        "error": None,
        "hit": None,
        "tolerance": "0.01",
    }
    assert empty["coverage"]["unknown"] == empty["coverage"]["total"] == 6
    partial = study.observation(plan, "migration", 1).model_copy(update={"credibility": 0.5})
    unknown = causal_model.Finding(
        node_id="price", source="未披露", quote="缺少明細", note="無法判讀", judgment="unknown", **study.SIM
    )
    result = audit(append(partial, unknown, study.observation(plan, "cost", 12)))
    assert result["mechanism"] == "unverified" and result["rival"] == "unknown"
    assert result["coverage"]["decided"] == result["coverage"]["support"] == 1
    assert result["coverage"]["unknown"] == 5
    assert node(result, "migration")["evidence"] == [
        {"version": 1, "judgment": "contradict", "credibility": 0.5}
    ]
    assert node(result, "migration")["status"] == node(result, "price")["status"] == "unknown"


@pytest.mark.parametrize("early", [True, False])
def test_backdated_findings_do_not_rewrite_resolution(ledger, early):
    plan, append = ledger
    if early:
        append(study.observation(plan, "fit", 90))
    before = audit(append("0.93"))
    later = study.observation(plan, "migration", 2).model_dump()
    later.update(published_at="2025-01-01T00:00:00Z", obtained_at="2025-01-02T00:00:00Z")
    entry = append(causal_model.Finding(**later))
    saved = deepcopy(entry)
    result = audit(entry)
    assert entry == saved and json.loads(json.dumps(result, allow_nan=False)) == result
    assert result["at_resolution"] == before["at_resolution"]
    assert result["at_resolution"]["status"] == "eps_hit_unverified"
    assert result["at_resolution"]["coverage"]["decided"] == int(early)
    assert node(result["at_resolution"], "migration")["evidence"] == []
    assert result["status"] == "eps_hit_refuted"
    assert (
        result["eps"] == before["eps"] == {**entry["score"]["thesis"], "actual": "0.93", "tolerance": "0.01"}
    )
    assert result["eps"]["error"] == "0.01" and result["eps"]["hit"]
    assert node(result, "migration")["evidence"][0]["version"] == result["version"]


def test_conflicts_remain_visible_without_double_counting(ledger):
    plan, append = ledger
    positive = study.observation(plan, "fit", 90)
    opposite = study.observation(plan, "fit", 65).model_copy(update={"source": "另一來源"})
    result = audit(append(positive, opposite, "0.92"))
    assert result["status"] == "eps_hit_conflicting"
    assert result["coverage"]["conflicting"] == 1 and result["coverage"]["decided"] == 0
    assert len(node(result, "fit")["evidence"]) == 2


@pytest.mark.parametrize(("eps", "status"), [("0.92", "eps_hit"), ("0", "eps_miss")])
def test_main_evidence_and_rival_can_coexist_for_either_financial_result(ledger, eps, status):
    plan, append = ledger
    findings = [
        study.observation(plan, n.id, plan.assumptions[n.id].threshold)
        for n in plan.graph.nodes
        if n.role == "main"
    ]
    main = audit(append(*findings, eps))
    assert main["status"] == status + "_supported"
    assert main["eps"]["error"] == ("0" if eps == "0.92" else "0.92")
    if eps == "0":
        assert "無法判定誤差來源" in main["explanation"]
    result = audit(append(study.observation(plan, "rival", 5)))
    assert result["status"] == status + "_competing" and result["rival"] == "support"
    assert result["coverage"]["decided"] == 6
    assert result["at_resolution"] == main["at_resolution"]
    opposite = study.observation(plan, "rival", 3).model_copy(update={"source": "第二份對照"})
    conflict = audit(append(opposite))
    assert conflict["rival"] == "conflicting" and conflict["mechanism"] == "competing"
    assert conflict["coverage"]["decided"] == 5 and conflict["coverage"]["conflicting"] == 1


def test_future_evidence_cannot_enter_audit(ledger):
    plan, append = ledger
    settled = audit(append("0.93000001"))
    assert settled["status"] == "eps_miss_unverified"
    assert settled["eps"]["error"] == "0.01000001"
    future = study.observation(plan, "migration", 2).model_dump()
    future.update(obtained_at="2100-01-01T00:00:00Z")
    with pytest.raises(ValidationError, match="不得晚於現在"):
        append(future)
    assert audit(append()) == settled
