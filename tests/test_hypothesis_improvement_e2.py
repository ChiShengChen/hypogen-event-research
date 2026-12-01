import json
from pathlib import Path
from zipfile import ZipFile

import pytest

from frozen_hypothesis_replay import replay_archive_if_needed

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e2 as e2
from benchmarks import hypothesis_improvement_e2_eval as evaluation
from benchmarks import hypothesis_improvement_e2_eval_report as eval_report
from benchmarks import hypothesis_improvement_e2_live as live
from benchmarks import hypothesis_improvement_e2_report as report


ARCHIVE = (Path(__file__).resolve().parents[1]
           / "docs/experiments/hypothesis-improvement/e1-pilot/e1-replay.zip")


def test_e2_pair_keeps_frozen_context_and_the_original_v12_prompt(tmp_path, request):
    if replay_archive_if_needed(tmp_path, request.node.nodeid):
        return
    source = tmp_path / "e1"
    with ZipFile(ARCHIVE) as archive:
        archive.extractall(source)
    out = tmp_path / "e2"
    manifest = e2.dry_run(source, out, e2.DEFAULT_CASES)
    assert manifest["model_calls_started"] == 0
    assert manifest["maximum_planned_model_calls"] == 8
    assert manifest["search_mode"] == "off"
    saved = e1.read(source / "generation-requests.json")
    requests = e1.read(out / "requests.json")
    assert set(requests) == set(e2.DEFAULT_CASES)
    _, jobs = live.load_requests(out)
    assert [arm for _, arm, _, _ in jobs] == ["G0", "G1", "G1", "G0", "G0", "G1", "G1", "G0"]
    for case, arms in requests.items():
        g0, g1 = arms["G0"], arms["G1"]
        for key in ("schema", "prompt", "input_sha256"):
            assert g0[key] == saved[case][key]
        for key in ("input_sha256", "model", "reasoning_effort", "search_mode", "per_call_timeout_seconds"):
            assert g0[key] == g1[key]
        assert g0["prompt"].split("\n\n", 1)[1] == g1["prompt"].split("\n\n", 1)[1]
        assert "reference_for_review" not in g1["prompt"]
        originals, structured = (arm["schema"]["properties"] for arm in (g0, g1))
        assert set(originals) == set(structured)
        assert originals["business_linkages"]["maxItems"] == structured["business_linkages"]["maxItems"] == 3
        assert g1["schema"]["$defs"]["StructuredLinkage"]["properties"].keys() == (
            g0["schema"]["$defs"]["RankedBusinessHypothesis"]["properties"].keys() | {"financial_bridge"}
        )
        assert g0["request_sha256"] != g1["request_sha256"]
    assert e2.dry_run(source, out, e2.DEFAULT_CASES) == manifest
    with pytest.raises(ValueError, match="已封存"):
        e2.dry_run(source, out, ("E1-03",))


def test_e2_g1_passes_the_same_admission_gate_and_keeps_bridge_diagnostics():
    ident = "E1-03"
    with ZipFile(ARCHIVE) as archive:
        case = json.loads(archive.read("cases.json"))[ident]
        baseline = json.loads(archive.read(f"receipts/generation/{ident}-g1.json"))["response"]
    bridge = {
        "research_target": case["issuer"], "actor": case["issuer"], "operating_variable": "按實繳出資",
        "relation_to_goal": "primary_target",
        "financial_endpoint": {"entity": "另一個公司", "metric": "現金支出", "period": "下期", "direction": "up"},
        "disclosed_premises": [{"claim": "出資", "evidence_ids": ["missing:span"]}],
        "required_conditions": [], "missing_inputs": [],
    }
    structured = baseline | {"business_linkages": [path | {"financial_bridge": bridge} for path in baseline["business_linkages"]]}
    state = {"case": ident, "status": "completed"}
    original = report.inspect(case, "G0", state, {"response": baseline})
    extended = report.inspect(case, "G1", state, {"response": structured})
    assert original["status"] == extended["status"] == "completed"
    assert len(original["admitted_candidates"]) == len(extended["admitted_candidates"]) > 0
    assert extended["admitted_candidates"][0]["content"]["financial_bridge"] == bridge
    assert extended["bridges"][0]["ineligible_or_missing_premise_evidence"] == ["missing:span"]
    assert extended["bridges"][0]["financial_entity_relation_inconsistent"]
    assert report.quality(extended, {}, {})["principal_hit_at_3"] is None


def test_e2_model_ballot_reverses_only_order_and_does_not_score_unknown_citations():
    cases = {
        "R-1": {"task": {"evidence": [{"id": "s:1"}]}, "candidates": {}, "gaps": {"G-1": "第一個資料缺口"}},
        "R-2": {"task": {"evidence": [{"id": "s:2"}]}, "candidates": {}, "gaps": {"G-2": "第二個資料缺口"}},
    }
    requests = evaluation.bound_requests(cases)
    visible = [json.loads(requests[role]["prompt"].split("\n\n", 1)[1])["cases"] for role in ("A", "B")]
    assert visible[0] == visible[1][::-1]
    ballot = {"candidates": [], "gaps": [
        {"case": "R-1", "code": "G-1", "gap_correct": True, "evidence_ids": ["s:1"], "reason": "引文適用。"},
        {"case": "R-2", "code": "G-2", "gap_correct": True, "evidence_ids": ["s:1"], "reason": "引到了另一個案例。"},
    ]}
    graded, issues = eval_report.validate_ballot(ballot, cases)
    assert graded["gaps"][0]["gap_correct"] is True
    assert graded["gaps"][1]["gap_correct"] is None
    assert issues == [{"case": "R-2", "code": "G-2", "unknown_evidence": ["s:1"]}]
    with pytest.raises(ValueError, match="編號缺漏"):
        eval_report.validate_ballot(ballot | {"gaps": ballot["gaps"][:1]}, cases)
