import json

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e5 as pilot
from benchmarks import hypothesis_improvement_e6 as direct
from benchmarks import hypothesis_improvement_e6_main as full_draft


def test_e6_direct_baseline_receives_exact_v12_context_without_reference(tmp_path):
    source = tmp_path / "e5"
    source.mkdir()
    pilot.seal(source, pilot.CASES)
    out = tmp_path / "e6"
    out.mkdir()
    manifest = direct.seal(out, source)
    assert manifest["astra_calls_planned"] == 72
    _, data, requests = direct.load(out, source)
    for ident, request in requests.items():
        v12 = data["generation-requests"][ident]["prompt"]
        context = json.loads(v12.rsplit("\n\n", 1)[-1])
        assert json.loads(request["prompt"].rsplit("\n\n", 1)[-1]) == context
        assert data["cases"][ident]["reference_for_review"] not in request["prompt"]


def test_e6_retains_plain_astra_candidate_without_product_checks():
    archive = e1.REPO / "docs/linkage-rank/raw/jobs/P-01-ranked/answer.json"
    reply = e1.read(archive)
    for row in reply["business_linkages"]:
        row.pop("ranking_reason")
    reply["business_linkages"][0]["origin_evidence_ids"] = ["not-a-visible-citation"]
    draft = direct.direct_trial("E5-01", 1, {"status": "completed", "response": reply})
    candidate = draft["raw_candidates"][0]
    assert candidate["content"]["origin_evidence_ids"] == ["not-a-visible-citation"]
    assert draft["admitted_candidates"] == draft["raw_candidates"]


def test_e6_requires_principal_gain_and_preserved_negative_quality():
    def case(positive, first, second, wrong=False):
        return {"positive": positive, "methods": {
            key: {"supported_principal_hit_at_3": value, "negative_task_success": value,
                  "major_error": wrong and key == "hypogen"}
            for key, value in (("hypogen", first), ("astra", second), ("astra_once", second))
        }}

    policy = {"primary_lead_in_cases": 2, "minimum_negative_success_delta": 0, "maximum_major_error_delta": 0}
    records = {"1": case(True, True, False), "2": case(True, True, False), "3": case(False, True, True)}
    assert direct.score(policy, records, "test")["pilot_threshold_met"]
    records["3"] = case(False, True, True, wrong=True)
    assert not direct.score(policy, records, "test")["pilot_threshold_met"]
    records["3"] = case(False, False, True)
    assert not direct.score(policy, records, "test")["pilot_threshold_met"]


def test_e6_full_draft_can_recognize_a_path_in_a_scenario_outside_the_main_field():
    data = {"cases": {"E5-01": {"positive": True, "issuer": "Alpha"}}}
    mapping = {"R-1": {"event_id": "E5-01", "candidates": {
        "H-1": [{"method": "hypogen", "kind": "main"}],
        "H-2": [{"method": "hypogen", "kind": "scenario"}],
        "H-3": [{"method": "astra", "kind": "main"}],
    }}}
    valid = {"fact_grounded": True, "mechanism": True, "financial_endpoint": True, "public_test": True,
             "target_path": True, "gap_correct": False, "unsupported_attribution": False, "major_error": False}
    judged = {("R-1", f"H-{n}"): valid | {"target_path": n != 1} for n in (1, 2, 3)}
    main = full_draft.summarize(data, mapping, judged, "main")["E5-01"]
    full = full_draft.summarize(data, mapping, judged, "full")["E5-01"]
    assert main["methods"]["hypogen"]["principal"] is False
    assert full["methods"]["hypogen"]["principal"] is True
    assert main["methods"]["astra"] == full["methods"]["astra"]
