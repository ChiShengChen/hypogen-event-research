"""Scripted runner tests: fabricated packets and ratings, never model benchmarks.

The archival-shaped flags below exercise a required input contract. All source
text is fictional, URLs use .invalid, and no source/model request is executed.
"""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import verified_check_core as core
from benchmarks import verified_check_trial as trial
from tests.test_verified_check_core import answer, dataset


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(trial.canonical(value) + b"\n")
    return path


def four_cases():
    base = dataset(future=False)
    value = {"version": 1, "scope": "archival_development", "cases": [], "receipts": [], "case_notes": {}}
    for number in range(1, 5):
        case_id = f"P3-{number:02}"
        case = deepcopy(base["cases"][0])
        case["id"] = case_id
        case["question"] += f" Fictional test case {number}."
        value["cases"].append(case)
        value["case_notes"][case_id] = {"fixture_only": True, "private_note": "PRIVATE AUTHOR NOTE"}
        for receipt in deepcopy(base["receipts"]):
            receipt["case_id"] = case_id
            value["receipts"].append(receipt)
    return value


@pytest.fixture
def frozen_repo(tmp_path, monkeypatch):
    """Isolate test seals from concurrent edits to the actual working checkout."""
    original = trial.REPO
    copied = tmp_path / "frozen-repository"
    for name in trial.SEALED_FILES:
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, target)
    gitdir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=original, text=True).strip()
    (copied / ".git").write_text(f"gitdir: {gitdir}\n")
    monkeypatch.setattr(trial, "REPO", copied)
    return copied


@pytest.fixture
def prepared(tmp_path, frozen_repo):
    source = save(tmp_path / "fabricated-input.json", four_cases())
    root = tmp_path / "trial"
    trial.prepare(source, root)
    return root


def generate(root, first_actions=None, transform=None):
    """Six scripted responses and dispatch receipts; no experimental workers."""
    first_actions = first_actions or {arm: "ask" for arm in core.ARMS}
    for stage in range(core.STAGE_COUNT):
        for arm in core.ARMS:
            ident = trial.request_id(arm, stage)
            packet = trial.read(root / "requests" / f"{ident}.json")
            action = first_actions[arm] if stage == 0 else "stop"
            response = answer(packet, action, supported=stage > 0 and first_actions[arm] == "ask")
            if transform:
                transform(arm, stage, response)
            path = save(root.parent / "incoming" / f"{ident}.json", response)
            trial.register_dispatch(root, ident, f"scripted-fixture-{ident}")
            trial.ingest_generation(root, ident, path)
        if stage < core.STAGE_COUNT - 1:
            trial.advance(root)
    trial.freeze_evaluation(root)


def review(packet):
    items = []
    for item in packet["items"]:
        stop = item["first_action"]["next_question"]["action"] == "stop"
        evidence = item["acquired_evidence"][0]
        items.append({
            "item_id": item["item_id"],
            "findings": [{"hypothesis_id": h["id"], "decision_correct": True, "source_scope_correct": True,
                          "rationale": "SCRIPTED REVIEW RATIONALE: fabricated for software verification only.",
                          "evidence_quotes": [{"evidence_id": evidence["id"], "quote": evidence["quote"][:40]}]}
                         for h in item["hypotheses"]],
            "major_flags": [], "false_exclusions": 0,
            "first_action": {"appropriate_action": True,
                             "depth": None if stop else dict.fromkeys(trial.DEPTH_AXES, 2),
                             "rationale": "SCRIPTED ACTION RATIONALE: not an empirical quality judgment."},
        })
    return {"request_sha256": packet["request_sha256"], "items": items,
            "limitations": "Fabricated labels for deterministic software tests; no model or human benchmark."}


def rate(root, transform=None, rounds=trial.ROUND_IDS):
    for ident in rounds:
        packet = trial.read(root / "requests" / f"{ident}.json")
        mapping = trial.read(root / "private" / f"{ident}-map.json")
        response = review(packet)
        if transform:
            for item in response["items"]:
                key = mapping[item["item_id"]]
                transform(ident, key["case_id"], key["arm"], item)
        path = save(root.parent / "incoming" / f"{ident}.json", response)
        trial.register_dispatch(root, ident, f"scripted-fixture-{ident}")
        trial.ingest_review(root, ident, path)


def positive(_round, case, arm, item):
    if arm == "direct_astra" and case == "P3-01":
        item["findings"][0]["decision_correct"] = False


def test_complete_eight_slot_pipeline_replays_and_publication_excludes_raw_material(prepared, monkeypatch, capsys):
    root = prepared
    generate(root)
    rate(root, positive)
    result = trial.report(root)
    assert result["delivery_complete"] and result["pilot_gate"]["passed"]
    assert result["experimental_worker_starts"] == 8
    assert result["operational_or_format_retries"] == 0
    assert result["generation_request_slots"] == 6 and result["review_request_slots"] == 2
    assert result["new_hypothesis_generation_requests"] == 0
    assert result["provider_calls"] is result["provider_tokens"] is result["provider_cost_usd"] is None
    assert result["confirmation_ready"] is result["semantic_verified"] is result["production_adoption"] is False
    assert result["pilot_gate"]["formal_success"] is False
    assert all(comparison["hypogen_minus_direct_reviewed_correct_cases"] == 1 for comparison in result["comparisons"])
    assert all(row["first_action_counts"] == {"ask": 4, "wait": 0, "stop": 0} for row in result["aggregates"])
    assert trial.summarize(root) == result == trial.report(root)
    text = json.dumps(result)
    for private in ("PRIVATE", "SCRIPTED REVIEW RATIONALE", "SCRIPTED ACTION RATIONALE", "example.invalid", "Fictional test case", "Has the fixture"):
        assert private not in text
    trial.verify_generation(root, complete=True)
    trial.load_evaluation(root)
    monkeypatch.setattr("sys.argv", ["verified-check", "verify", "--out", str(root)])
    trial.main()
    assert json.loads(capsys.readouterr().out) == {"integrity_verified": True, "semantic_verified": False}


def test_two_blind_packets_reverse_the_same_literal_items_without_method_labels(prepared):
    generate(prepared)
    first, second = [trial.read(prepared / "requests" / f"{ident}.json") for ident in trial.ROUND_IDS]
    strip = lambda item: {key: value for key, value in item.items() if key != "item_id"}
    assert [strip(item) for item in first["items"]] == [strip(item) for item in reversed(second["items"])]
    for packet in (first, second):
        for item in packet["items"]:
            assert not ({"arm", "instruction", "gate_changed_cases", "raw_response", "case_notes"} & set(item))
    assert set(first["response_schema"]["properties"]) == {"request_sha256", "items", "limitations"}


@pytest.mark.parametrize("second_round", ["tie", "negative", "depth_regression"])
def test_a_good_first_review_cannot_hide_failure_in_the_second(prepared, second_round):
    generate(prepared)
    def transform(round_id, case, arm, item):
        if round_id == "review-1":
            positive(round_id, case, arm, item)
            if second_round == "depth_regression" and arm == "direct_astra":
                item["first_action"]["depth"] = dict.fromkeys(trial.DEPTH_AXES, 1)
        elif second_round == "negative" and case == "P3-01" and arm == "hypogen":
            item["findings"][0]["decision_correct"] = False
        elif second_round == "depth_regression":
            positive(round_id, case, arm, item)
            if arm == "hypogen":
                item["first_action"]["depth"] = dict.fromkeys(trial.DEPTH_AXES, 1)
    rate(prepared, transform)
    result = trial.summarize(prepared)
    assert not result["pilot_gate"]["passed"]
    failed = result["pilot_gate"]["failed_checks"]
    assert ("review-2:depth_nonregression" if second_round == "depth_regression"
            else "review-2:strict_resolution_improvement") in failed


def test_per_case_error_and_action_regressions_do_not_cancel_against_other_cases(prepared):
    generate(prepared)
    def transform(_round, case, arm, item):
        if (arm, case) in (("direct_astra", "P3-01"), ("hypogen", "P3-02")):
            item["major_flags"] = ["scope_mismatch"]
            item["false_exclusions"] = 1
            item["first_action"]["appropriate_action"] = False
        if arm == "direct_astra" and case == "P3-03":
            item["findings"][0]["decision_correct"] = False
    rate(prepared, transform)
    result = trial.summarize(prepared)
    for comparison in result["comparisons"]:
        assert comparison["hypogen_minus_direct_reviewed_correct_cases"] == 1
        assert comparison["added_flags_by_case"]["P3-02"] == ["scope_mismatch"]
        assert comparison["extra_false_exclusion_cases"] == ["P3-02"]
        assert comparison["new_inappropriate_action_cases"] == ["P3-02"]
        assert not comparison["checks"]["no_added_major_flag_category"]
        assert not comparison["checks"]["no_extra_false_exclusion"]
        assert not comparison["checks"]["no_new_inappropriate_first_action"]
    assert not result["pilot_gate"]["passed"]


@pytest.mark.parametrize("regressed_component", ["mechanical", "reviewer"])
def test_false_exclusion_components_cannot_hide_each_other_inside_a_combined_max(prepared, regressed_component):
    mechanical_arm = "hypogen" if regressed_component == "mechanical" else "direct_astra"
    review_arm = "direct_astra" if regressed_component == "mechanical" else "hypogen"
    def generation_transform(arm, stage, response):
        if arm == mechanical_arm and stage == 2:
            row = next(row for row in response["cases"] if row["case_id"] == "P3-01")
            row["conclusions"][0]["status"] = "ruled_out"
            row["conclusions"][0]["reason"] = "Deliberately incorrect scripted conclusion for guard testing."
    generate(prepared, transform=generation_transform)
    def rating_transform(_round, case, arm, item):
        if case == "P3-01" and arm == review_arm:
            item["false_exclusions"] = 1
        if case == "P3-02" and arm == "direct_astra":
            item["findings"][0]["decision_correct"] = False
    rate(prepared, rating_transform)
    result = trial.summarize(prepared)
    for round_id in trial.ROUND_IDS:
        rows = {row["arm"]: row for row in result["case_scores"]
                if row["round"] == round_id and row["case_id"] == "P3-01"}
        assert rows["hypogen"]["false_exclusions"] == rows["direct_astra"]["false_exclusions"] == 1
        assert rows[mechanical_arm]["mechanical_false_exclusions"] == 1
        assert rows[review_arm]["reviewer_false_exclusions"] == 1
        comparison = next(row for row in result["comparisons"] if row["round"] == round_id)
        assert comparison["hypogen_minus_direct_reviewed_correct_cases"] == 1
        assert comparison[f"extra_{regressed_component}_false_exclusion_cases"] == ["P3-01"]
        assert not comparison["checks"]["no_extra_false_exclusion"]
    assert not result["pilot_gate"]["passed"]


def test_stop_depth_is_na_and_empty_common_question_set_cannot_pass(prepared):
    generate(prepared, dict.fromkeys(core.ARMS, "stop"))
    rate(prepared)
    result = trial.summarize(prepared)
    assert all(row["mean_depth"] is None and row["depth_applicable_cases"] == 0 for row in result["aggregates"])
    assert all(row["depth_total"] is None for row in result["case_scores"])
    assert all(comparison["common_depth_case_ids"] == [] and comparison["mean_depth_difference"] is None for comparison in result["comparisons"])
    assert not result["pilot_gate"]["passed"]
    assert all(f"{ident}:depth_common_cases_available" in result["pilot_gate"]["failed_checks"] for ident in trial.ROUND_IDS)
    assert result["new_hypothesis_generation_requests"] == 0


def test_reference_only_quotes_and_positive_reviews_cannot_rescue_missing_acquired_evidence(prepared):
    generate(prepared, {"hypogen": "stop", "direct_astra": "ask"})
    def transform(_round, _case, _arm, item):
        item["findings"][0]["evidence_quotes"] = [{"evidence_id": "result", "quote": "PRIVATE FUTURE EXCERPT"}]
    rate(prepared, transform)
    result = trial.summarize(prepared)
    for aggregate in result["aggregates"]:
        assert aggregate["reviewed_correct_cases"] == (0 if aggregate["arm"] == "hypogen" else 4)
    assert not result["pilot_gate"]["passed"]


@pytest.mark.parametrize("mutation", ["bool_score", "bool_count", "string_bool", "nonliteral_quote", "missing_item", "duplicate_item", "duplicate_hypothesis", "duplicate_flag", "unknown_item", "missing_depth", "out_of_range_count", "wrong_hash"])
def test_review_validation_rejects_bad_types_coverage_quotes_and_scope(prepared, mutation):
    generate(prepared)
    packet = trial.read(prepared / "requests" / "review-1.json")
    response = review(packet)
    item = response["items"][0]
    if mutation == "bool_score": item["first_action"]["depth"]["focus"] = True
    elif mutation == "bool_count": item["false_exclusions"] = False
    elif mutation == "string_bool": item["findings"][0]["decision_correct"] = "true"
    elif mutation == "nonliteral_quote": item["findings"][0]["evidence_quotes"][0]["quote"] = "Invented quote not in the packet."
    elif mutation == "missing_item": response["items"].pop()
    elif mutation == "duplicate_item": response["items"][-1] = deepcopy(response["items"][0])
    elif mutation == "duplicate_hypothesis": item["findings"].append(deepcopy(item["findings"][0]))
    elif mutation == "duplicate_flag": item["major_flags"] = ["other", "other"]
    elif mutation == "unknown_item": item["item_id"] = "not-supplied"
    elif mutation == "missing_depth": item["first_action"]["depth"] = None
    elif mutation == "out_of_range_count": item["false_exclusions"] = 2
    else: response["request_sha256"] = "0" * 64
    with pytest.raises(ValueError):
        trial.validate_review(packet, response)


def test_stop_with_numeric_depth_is_invalid_even_if_review_says_action_appropriate(prepared):
    generate(prepared, dict.fromkeys(core.ARMS, "stop"))
    packet = trial.read(prepared / "requests" / "review-1.json")
    response = review(packet)
    response["items"][0]["first_action"]["depth"] = dict.fromkeys(trial.DEPTH_AXES, 2)
    with pytest.raises(ValueError, match="NA depth"):
        trial.validate_review(packet, response)


@pytest.mark.parametrize("mutation", ["source", "code", "stage_request", "stage_seal", "previous_response", "accepted_event", "mapping", "mapping_resealed", "summary"])
def test_seals_and_reconstruction_detect_changed_inputs_outputs_and_mapping(prepared, frozen_repo, monkeypatch, mutation):
    root = prepared
    if mutation in ("previous_response", "accepted_event", "mapping", "mapping_resealed", "summary"):
        generate(root)
    if mutation == "summary":
        rate(root)
        trial.report(root)
        changed = trial.read(root / "summary-public.json")
        changed["pilot_gate"]["passed"] = True
        save(root / "summary-public.json", changed)
        assert changed != trial.summarize(root)
        monkeypatch.setattr("sys.argv", ["verified-check", "verify", "--out", str(root)])
        with pytest.raises(ValueError, match="summary replay"):
            trial.main()
        return
    if mutation == "source":
        path = root / "source-snapshot.json"
        changed = trial.read(path)
        changed["case_notes"]["P3-01"]["private_note"] = "Changed preregistered note"
        save(path, changed)
    elif mutation == "code":
        path = frozen_repo / "benchmarks/hypothesis_evidence_e3.py"
        path.write_text(path.read_text() + "\n# changed after sealing\n")
    elif mutation == "stage_request":
        path = root / "requests/direct_astra-s0.json"
        changed = trial.read(path)
        changed["instruction"] = "Changed instruction"
        save(path, changed)
    elif mutation == "stage_seal":
        path = root / "stage-seals/stage-0.json"
        changed = trial.read(path)
        changed["seal_sha256"] = "0" * 64
        save(path, changed)
    elif mutation == "previous_response":
        path = root / "responses/direct_astra-s0.json"
        changed = trial.read(path)
        changed["cases"][0]["conclusions"][0]["reason"] = "Changed earlier answer"
        save(path, changed)
    elif mutation == "accepted_event":
        path = root / "events/direct_astra-s2.json"
        changed = trial.read(path)
        changed["semantic_verified"] = True
        save(path, changed)
    else:
        path = root / "private/review-1-map.json"
        changed = trial.read(path)
        changed["I01"]["arm"] = "hypogen" if changed["I01"]["arm"] == "direct_astra" else "direct_astra"
        save(path, changed)
        if mutation == "mapping_resealed":
            seal = trial.read(root / "evaluation-seal.json")
            seal["maps"]["review-1"] = trial.file_hash(path)
            save(root / "evaluation-seal.json", trial._seal({key: value for key, value in seal.items() if key != "seal_sha256"}))
    with pytest.raises(ValueError):
        (trial.load_evaluation if mutation in ("mapping", "mapping_resealed") else trial.verify_generation)(root)


def test_advance_and_ingestion_require_both_arms_and_registered_dispatch(prepared):
    root = prepared
    ident = "direct_astra-s0"
    response = answer(trial.read(root / "requests" / f"{ident}.json"), "ask")
    path = save(root.parent / "response.json", response)
    with pytest.raises(ValueError, match="dispatch"):
        trial.ingest_generation(root, ident, path)
    trial.register_dispatch(root, ident, "scripted-worker")
    with pytest.raises(ValueError, match="pending"):
        trial.register_dispatch(root, ident, "scripted-second-worker")
    trial.ingest_generation(root, ident, path)
    with pytest.raises(ValueError, match="Both arms"):
        trial.advance(root)
    with pytest.raises(ValueError):
        trial.register_dispatch(root, ident, "semantic-redraw-is-forbidden")
    with pytest.raises(ValueError):
        trial.record_failure(root, ident, "Do not like the valid answer")


def test_failed_attempt_is_retained_and_retry_consumes_the_eight_start_budget(prepared):
    root, ident = prepared, "direct_astra-s0"
    invalid = answer(trial.read(root / "requests" / f"{ident}.json"), "ask")
    invalid["request_sha256"] = "0" * 64
    path = save(root.parent / "invalid.json", invalid)
    trial.register_dispatch(root, ident, "scripted-invalid-worker")
    with pytest.raises(ValueError, match="hash"):
        trial.ingest_generation(root, ident, path)
    assert trial.read(root / "attempt-results/001.json")["status"] == "failed"
    assert json.loads(trial.read(root / "attempt-raw/001.json")["response_text"]) == invalid
    assert not (root / "responses" / f"{ident}.json").exists()
    generate(root)
    assert len(trial.dispatches(root)) == 7
    rate(root, rounds=("review-1",))
    assert len(trial.dispatches(root)) == 8
    with pytest.raises(ValueError, match="Eight-start"):
        trial.register_dispatch(root, "review-2", "over-budget-worker")
    assert trial.read(root / "attempt-results/001.json")["status"] == "failed"
    with pytest.raises((ValueError, FileNotFoundError)):
        trial.report(root)
    assert not (root / "summary-public.json").exists()


def test_two_retries_limit_is_separate_from_total_starts_and_failures_remain(prepared):
    ident = "direct_astra-s0"
    for number in range(1, 4):
        trial.register_dispatch(prepared, ident, f"scripted-operational-failure-{number}")
        trial.record_failure(prepared, ident, "Explicit fabricated operational failure")
    assert len(trial.dispatches(prepared)) == 3
    with pytest.raises(ValueError, match="Retry budget"):
        trial.register_dispatch(prepared, ident, "fourth-try")
    assert len(list((prepared / "attempt-results").glob("*.json"))) == 3


def test_accepted_review_cannot_be_redrawn_and_missing_review_stays_incomplete(prepared):
    generate(prepared)
    rate(prepared, rounds=("review-1",))
    with pytest.raises(ValueError, match="already accepted"):
        trial.register_dispatch(prepared, "review-1", "replacement-reviewer")
    with pytest.raises((ValueError, FileNotFoundError)):
        trial.report(prepared)
    assert not (prepared / "summary-public.json").exists()


def test_read_rejects_duplicate_json_keys_and_invalid_reviews_keep_raw_attempt(prepared):
    generate(prepared)
    trial.register_dispatch(prepared, "review-1", "scripted-bad-review")
    path = prepared.parent / "duplicate-review.json"
    path.write_text('{"items":[],"items":[]}')
    with pytest.raises(ValueError, match="Duplicate"):
        trial.ingest_review(prepared, "review-1", path)
    assert trial.read(prepared / "attempt-results/007.json")["status"] == "failed"
    assert trial.read(prepared / "attempt-raw/007.json")["response_text"] == path.read_text()
