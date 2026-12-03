from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_trial as trial
from benchmarks.fresh_generation_exclusion import INSTRUCTION, diagnostics
from tests.test_fresh_generation_action_trial import scripted_response
from tests.test_fresh_generation_review import dataset


def test_only_hypogen_instruction_changes_for_exclusion_policy():
    data = dataset()
    old = "claim_evidence_obligations_v1"
    new = "evidence_exclusion_v1"
    assert set(trial.sealed_files(2, new)) - set(trial.sealed_files(2, old)) == {
        "benchmarks/fresh_generation_exclusion.py"}
    for arm in core.ARMS:
        histories = {old: [], new: []}
        for stage in range(3):
            packets = {}
            for policy, history in histories.items():
                packet = core.build_request(data, arm, history, action_contract_version=2,
                                            generation_policy=policy)
                packets[policy] = packet
                history.append(scripted_response(packet))
            if arm == "direct_astra":
                assert packets[old] == packets[new]
            else:
                assert packets[new]["instruction"] == packets[old]["instruction"] + INSTRUCTION
                assert packets[new]["context"] == packets[old]["context"]


def test_missing_quality_depth_and_empty_status_denominator():
    rounds = ("review-1", "review-2")
    measured = {
        "fixed_denominators": {"quality_case_ids": ["c"]},
        "case_scores": [{"case_id": "c", "round": r, "arm": arm,
                         "initial_quality_mean": None if (r, arm) == ("review-2", "hypogen") else 10}
                        for r in rounds for arm in core.ARMS],
        "aggregates": [{"arm": "direct_astra", "round": r, "primary_mean_depth": depth}
                       for r, depth in zip(rounds, [8, None])],
    }
    replays = {"hypogen": {"final_task_scores": {"c": {"targets": {
        "x": {"reference_status": "unresolved", "status": "ruled_out"}}}}}}
    report = diagnostics(measured, replays, rounds)
    rates = report["final_target_status"]["hypogen"]
    assert rates["unresolved_to_ruled_out"] == {"numerator": 1, "denominator": 1, "rate": 1}
    assert rates["ruled_out_recall"] == {"numerator": 0, "denominator": 0, "rate": None}
    assert report["quality_reviewer_dispersion"]["c"]["span"] is None
    assert report["depth_headroom"]["review-1"]["margin_to_threshold"] == -0.5
    assert report["depth_headroom"]["review-2"]["headroom"] is None
