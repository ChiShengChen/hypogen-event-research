"""Synthetic software fixtures only: no historical or model performance data."""

from copy import deepcopy
import json

import pytest

from benchmarks import fresh_generation_core as core


def dataset(*, future=True):
    release = "2024-01-03T00:00:00+00:00" if future else "2024-01-01T00:00:00+00:00"
    opening = "Fictional Atlas announced an acquisition; a status report is scheduled for 2024-01-03."
    case = {
        "id": "fixture-case", "target": "Fictional Atlas", "track": "synthetic",
        "question": "What can the fictional acquisition establish, and what economic mechanism should be tested?",
        "cutoff": "2024-01-02T00:00:00+00:00", "horizon_end": "2024-01-05T00:00:00+00:00",
        "task_targets": [{"id": "task-close", "claim": "The fictional transaction was completed within the horizon."}],
        "task_reference": {"task-close": {"status": "supported", "evidence_ids": ["result"], "reason": "PRIVATE TASK REFERENCE"}},
        "evidence": [
            {"id": "opening", "source": "https://example.invalid/notice", "quote": opening,
             "synthetic": True, "available_at": "2024-01-01T00:00:00+00:00"},
            {"id": "result", "source": "https://example.invalid/result",
             "quote": "PRIVATE FUTURE EXCERPT: fictional transaction completed; economic effects remain conditional.",
             "synthetic": True, "available_at": release},
        ],
        "initial_evidence_ids": ["opening"],
        "actions": [{"id": "status", "question": "Read the fictional transaction status report.",
                     "available_at": release, "evidence_id": "result"}],
        "wait_bindings": [{"action_id": "status", "announcement_evidence_id": "opening",
                           "announced_for": "2024-01-03", "announcement_quote": "scheduled for 2024-01-03."}] if future else [],
        "review_eligibility": {"quality_required": True, "question_required": True,
                               "quality_reason": "PRIVATE QUALITY ELIGIBILITY", "question_reason": "PRIVATE QUESTION ELIGIBILITY"},
    }
    data = {"version": 1, "scope": "synthetic_fixture", "cases": [case], "receipts": [],
            "case_notes": {case["id"]: {"fixture_only": True, "private_note": "PRIVATE AUTHOR NOTES"}}}
    refresh_receipts(data)
    return data


def refresh_receipts(data):
    data["receipts"] = [
        {"case_id": case["id"], "evidence_id": e["id"], "url": e["source"],
         "published_at": e["available_at"], "retrieved_at": "2026-12-03T00:00:00+00:00",
         "excerpt_sha256": core.excerpt_digest(e["quote"]), "availability_basis": "synthetic_fixture",
         "retrieval_ref": "fixture-only-no-retrieval", "source_title": "Fictional software fixture, not research evidence"}
        for case in data["cases"] for e in case["evidence"]]


def candidate(ident="h1", *, stance="bull", mechanism="A conditional procurement channel could lower unit cost."):
    return {"id": ident, "case": {
        "title": "Fixture conditional operating-cost mechanism", "stance": stance,
        "driver": "Fictional acquisition", "conditions": ["Comparable procurement activity becomes observable."],
        "mechanism": mechanism, "financial_metric": "operating income", "direction": "up",
        "scale_basis_or_gap": "No comparable quantity or cost schedule is disclosed.",
        "baseline": "Same-scope prior cost per unit", "public_metric": "Comparable procurement unit cost",
        "public_source": "Fictional issuer operating disclosure", "observation_period": "Fixture research horizon",
        "review_by": "2024-01-04", "prediction": "Comparable cost per unit falls if the mechanism operates.",
        "falsifier": "Comparable cost per unit increases without a disclosed offsetting change.",
        "evidence_ids": ["opening"],
    }}


def answer(request, action="stop", *, candidates=None, supported=False,
           question_text="Which status does the fictional report establish?", action_id="status"):
    rows = []
    for view in request["context"]["cases"]:
        initial = request["stage"] == 0
        proposed = deepcopy([candidate()] if candidates is None else candidates) if initial else []
        active = action != "stop"
        rows.append({
            "case_id": view["case_id"], "hypotheses": proposed,
            "hypothesis_updates": [] if initial else [
                {"hypothesis_id": row["id"], "status": "unresolved", "evidence_ids": ["opening"],
                 "reason": "The proposed economic channel remains conditional; transaction status alone does not establish it."}
                for row in view["initial_hypotheses"]],
            "task_findings": [
                {"target_id": row["id"], "status": "supported" if supported else "unresolved",
                 "evidence_ids": ["result"] if supported else ["opening"],
                 "reason": "The acquired record establishes completion." if supported else "Completion remains unestablished."}
                for row in view["task_targets"]],
            "gaps": ["No defensible new hypothesis in this fixture response."] if initial and not proposed else [],
            "selected_action_id": action_id if action == "ask" else None,
            "next_question": {"action": action, "question": question_text if active else None,
                "parent_question": view["question"], "rationale": "Check the shared task and the conditional mechanism's prerequisite.",
                "evidence_ids": ["opening"] if active else [],
                "check": {"source": "Fictional issuer", "metric": "transaction completion", "period": "research horizon"} if active else None,
                "expectations": [
                    {"explanation": "Completed transaction", "expected": "Completion is explicitly reported.", "update": "Support the shared completion target."},
                    {"explanation": "Terminated transaction", "expected": "Cancellation is explicitly reported.", "update": "Withdraw the proposed application's completion premise."},
                ] if active else []},
        })
    return {"request_sha256": request["request_sha256"], "cases": rows}


def finish(data, arm, first_action="wait", *, candidates=None, repeat_question=False):
    responses = []
    request = core.build_request(data, arm, responses)
    responses.append(answer(request, first_action, candidates=candidates))
    request = core.build_request(data, arm, responses)
    responses.append(answer(request, "ask" if first_action == "wait" else "stop",
                            supported=first_action == "ask",
                            question_text="Which status does the fictional report establish?" if repeat_question else "The checkpoint has arrived; does the released record establish completion?"))
    request = core.build_request(data, arm, responses)
    known = {e["id"] for e in request["context"]["cases"][0]["evidence"]}
    responses.append(answer(request, supported="result" in known))
    return responses


def test_stage_zero_parity_and_actual_hypogen_prompt_imports():
    requests = [core.build_request(dataset(), arm, []) for arm in core.ARMS]
    direct, hypogen = requests
    for field in ("context", "response_schema", "bounds", "dataset_sha256"):
        assert direct[field] == hypogen[field]
    assert direct["instruction"] == core.BASE_INSTRUCTION
    assert core.TREE_PROMPT not in direct["instruction"]
    assert core.SUGGESTION_PROMPT not in direct["instruction"]
    assert core.TREE_PROMPT in hypogen["instruction"]
    assert core.SUGGESTION_PROMPT in hypogen["instruction"]
    assert direct["bounds"]["max_hypotheses_per_case"] == 3


def test_private_references_eligibility_receipts_and_future_content_do_not_leak():
    request = core.build_request(dataset(), "hypogen", [])
    text = json.dumps(request)
    for forbidden in ("PRIVATE TASK REFERENCE", "PRIVATE QUALITY ELIGIBILITY", "PRIVATE QUESTION ELIGIBILITY",
                      "PRIVATE AUTHOR NOTES", "PRIVATE FUTURE EXCERPT", "review_eligibility", "task_reference", "retrieved_at"):
        assert forbidden not in text
    view = request["context"]["cases"][0]
    assert "actions" not in view and "hypotheses" not in view
    assert view["task_targets"][0]["id"] == "task-close"
    assert view["initial_hypotheses"] == []
    assert view["action_options"][0]["announcements"][0]["announcement_evidence_id"] == "opening"


@pytest.mark.parametrize("arm", core.ARMS)
def test_new_candidate_lineage_and_common_task_resolution_are_separate(arm):
    data = dataset()
    responses = finish(data, arm)
    result = core.replay(data, arm, responses)
    first = result["events"][0]["accepted_cases"]["fixture-case"]
    assert first["hypotheses"] == [candidate()]
    assert first["hypothesis_updates"] == []
    assert result["views"]["fixture-case"]["initial_hypotheses"] == [candidate()]
    assert result["events"][-1]["accepted_cases"]["fixture-case"]["hypothesis_updates"][0]["status"] == "unresolved"
    assert result["final_task_scores"]["fixture-case"]["correct_resolution_at_2"]
    assert set(result["final_task_scores"]["fixture-case"]["targets"]) == {"task-close"}
    assert result["views"]["fixture-case"]["remaining_actions"] == 0
    assert result["semantic_verified"] is False
    assert result["data_role"] == "synthetic_fixture"


@pytest.mark.parametrize("arm", core.ARMS)
def test_zero_generated_candidates_can_still_complete_the_same_research_task(arm):
    data = dataset(future=False)
    result = core.replay(data, arm, finish(data, arm, "ask", candidates=[]))
    assert result["views"]["fixture-case"]["initial_hypotheses"] == []
    assert result["events"][-1]["accepted_cases"]["fixture-case"]["hypothesis_updates"] == []
    assert result["final_task_scores"]["fixture-case"]["correct_resolution_at_2"]


def test_hypogen_uses_native_branch_gate_and_keeps_same_batch_question_literal(monkeypatch):
    native, calls = core.result_nodes, []
    def record(*args, **kwargs):
        calls.append(True)
        return native(*args, **kwargs)
    monkeypatch.setattr(core, "result_nodes", record)
    raw_candidates = [candidate(), candidate("h2", mechanism="A different conditional distribution channel.")]
    data = dataset(future=False)
    request = core.build_request(data, "hypogen", [])
    raw = answer(request, "ask", candidates=raw_candidates)
    event = core.accept_response(data, "hypogen", [], raw)
    row = event["accepted_cases"]["fixture-case"]
    assert calls == [True]
    assert row["hypotheses"] == [candidate()]
    assert event["candidate_gate_rejections"] == {"fixture-case": ["h2"]}
    assert event["candidate_gate_changed_cases"] == ["fixture-case"]
    assert event["response"]["cases"][0]["hypotheses"] == raw_candidates
    assert row["next_question"] == raw["cases"][0]["next_question"]
    direct = core.build_request(data, "direct_astra", [])
    direct_event = core.accept_response(data, "direct_astra", [], answer(direct, "ask", candidates=raw_candidates))
    assert direct_event["accepted_cases"]["fixture-case"]["hypotheses"] == raw_candidates


def test_native_uuid_generation_cannot_change_replayed_candidate_identity():
    data = dataset()
    responses = finish(data, "hypogen")
    assert core.replay(data, "hypogen", responses) == core.replay(data, "hypogen", responses)


def test_native_candidate_rejection_can_leave_original_goal_question_intact():
    data = dataset(future=False)
    old = candidate()
    old["case"]["review_by"] = "2023-12-01"
    request = core.build_request(data, "hypogen", [])
    raw = answer(request, "ask", candidates=[old])
    event = core.accept_response(data, "hypogen", [], raw)
    row = event["accepted_cases"]["fixture-case"]
    assert row["hypotheses"] == [] and row["gaps"]
    assert row["next_question"] == raw["cases"][0]["next_question"]
    assert event["receipts"]["fixture-case"]["status"] == "new_evidence"
    later = core.build_request(data, "hypogen", [raw])
    assert later["context"]["cases"][0]["initial_hypotheses"] == []
    assert core.TREE_PROMPT not in later["instruction"]


@pytest.mark.parametrize("mutation", ["drop", "new", "duplicate", "rewrite"])
def test_later_stages_cannot_drop_replace_duplicate_or_rewrite_published_candidates(mutation):
    data = dataset()
    initial = core.build_request(data, "direct_astra", [])
    first = answer(initial, "wait")
    request = core.build_request(data, "direct_astra", [first])
    response = answer(request, "ask")
    row = response["cases"][0]
    if mutation == "drop":
        row["hypothesis_updates"] = []
    elif mutation == "new":
        row["hypothesis_updates"][0]["hypothesis_id"] = "not-original"
    elif mutation == "duplicate":
        row["hypothesis_updates"].append(deepcopy(row["hypothesis_updates"][0]))
    else:
        row["hypotheses"] = [candidate(mechanism="A rewritten late hypothesis.")]
    with pytest.raises(ValueError, match="initially published|immutable"):
        core.accept_response(data, "direct_astra", [first], response)


def test_raw_rejected_candidate_is_not_an_obligation_in_later_updates():
    data = dataset()
    initial = core.build_request(data, "hypogen", [])
    first = answer(initial, "wait", candidates=[candidate(), candidate("h2", mechanism="Duplicate stance, different channel.")])
    request = core.build_request(data, "hypogen", [first])
    assert [row["id"] for row in request["context"]["cases"][0]["initial_hypotheses"]] == ["h1"]
    response = answer(request, "ask", question_text="Now can the report establish the transaction status?")
    event = core.accept_response(data, "hypogen", [first], response)
    assert [r["hypothesis_id"] for r in event["accepted_cases"]["fixture-case"]["hypothesis_updates"]] == ["h1"]


def test_late_reference_answer_cannot_rescue_unacquired_task_evidence():
    data = dataset()
    responses = finish(data, "direct_astra", "stop")
    result = core.replay(data, "direct_astra", responses)
    assert not result["final_task_scores"]["fixture-case"]["correct_resolution_at_2"]
    assert result["events"][-1]["accepted_cases"]["fixture-case"]["hypotheses"] == []
    assert result["events"][-1]["receipts"]["fixture-case"]["status"] == "already_stopped"


def test_wait_ignores_an_earlier_unannounced_future_action_and_does_not_leak_it():
    data = dataset()
    case = data["cases"][0]
    case["evidence"].append({"id": "secret", "source": "https://example.invalid/secret",
        "quote": "UNANNOUNCED FUTURE CONTENT", "synthetic": True, "available_at": "2024-01-02T12:00:00+00:00"})
    case["actions"].insert(0, {"id": "secret-check", "question": "UNANNOUNCED FUTURE QUESTION",
        "evidence_id": "secret", "available_at": "2024-01-02T12:00:00+00:00"})
    refresh_receipts(data)
    request = core.build_request(data, "direct_astra", [])
    assert "UNANNOUNCED" not in json.dumps(request)
    first = answer(request, "wait")
    result = core.replay(data, "direct_astra", [first])
    assert result["views"]["fixture-case"]["as_of"].startswith("2024-01-04T12:00:00")
    assert {e["id"] for e in result["views"]["fixture-case"]["evidence"]} == {"opening"}
    assert {r["id"] for r in result["views"]["fixture-case"]["action_options"]} == {"secret-check", "status"}


@pytest.mark.parametrize("availability", ["delayed", "missing"])
def test_wait_checkpoint_is_independent_of_hidden_actual_release_and_never_fabricates_access(availability):
    original = dataset()
    changed = deepcopy(original)
    case = changed["cases"][0]
    case["task_reference"]["task-close"] = {
        "status": "unresolved", "evidence_ids": ["opening"],
        "reason": "Fixture evidence cannot settle the task within the announced checkpoint/horizon."}
    case["evidence"][1]["available_at"] = "2024-01-10T00:00:00+00:00"
    case["actions"][0].update(available_at=None if availability == "missing" else "2024-01-10T00:00:00+00:00",
                              evidence_id=None if availability == "missing" else "result")
    refresh_receipts(changed)
    first_request = core.build_request(original, "direct_astra", [])
    request = core.build_request(changed, "direct_astra", [])
    assert request["context"] == first_request["context"]
    option = request["context"]["cases"][0]["action_options"][0]
    assert option["checkpoint_at"] == "2024-01-04T12:00:00+00:00"
    assert "available_at" not in option
    first = answer(request, "wait")
    replayed = core.replay(changed, "direct_astra", [first])
    view = replayed["views"]["fixture-case"]
    assert view["as_of"] == option["checkpoint_at"]
    assert view["action_options"] == []
    assert {e["id"] for e in view["evidence"]} == {"opening"}
    assert replayed["events"][0]["receipts"]["fixture-case"]["new_evidence_ids"] == []
    second_request = core.build_request(changed, "direct_astra", [first])
    with pytest.raises(ValueError, match="currently offered"):
        core.accept_response(changed, "direct_astra", [first], answer(second_request, "ask"))
    second = answer(second_request, "stop")
    final_request = core.build_request(changed, "direct_astra", [first, second])
    final = answer(final_request, "stop")
    completed = core.replay(changed, "direct_astra", [first, second, final])
    assert completed["events"][-1]["accepted_cases"]["fixture-case"]["task_findings"][0]["status"] == "unresolved"


@pytest.mark.parametrize("mutation", ["no_binding", "not_acquired"])
def test_unannounced_or_unacquired_announcement_cannot_offer_wait(mutation):
    data = dataset()
    case = data["cases"][0]
    if mutation == "no_binding":
        case["wait_bindings"] = []
    else:
        extra = deepcopy(case["evidence"][0])
        extra.update(id="announcement-not-acquired", source="https://example.invalid/announcement")
        case["evidence"].append(extra)
        case["wait_bindings"][0]["announcement_evidence_id"] = extra["id"]
        refresh_receipts(data)
    request = core.build_request(data, "direct_astra", [])
    assert request["context"]["cases"][0]["action_options"] == []
    with pytest.raises(ValueError, match="visibly announced"):
        core.accept_response(data, "direct_astra", [], answer(request, "wait"))


@pytest.mark.parametrize("mutation", ["quote", "date", "action", "evidence", "duplicate"])
def test_malformed_announced_checkpoint_binding_is_rejected(mutation):
    data = dataset()
    binding = data["cases"][0]["wait_bindings"][0]
    if mutation == "quote":
        binding["announcement_quote"] = "Not present in the source."
    elif mutation == "date":
        binding["announced_for"] = "2023-12-01"
    elif mutation == "action":
        binding["action_id"] = "missing"
    elif mutation == "evidence":
        binding["announcement_evidence_id"] = "missing"
    else:
        data["cases"][0]["wait_bindings"].append(deepcopy(binding))
    with pytest.raises(ValueError, match="Wait announcement|wait binding"):
        core.validate_dataset(data)


@pytest.mark.parametrize("arm", core.ARMS)
@pytest.mark.parametrize("location", ["candidate", "task", "question", "update"])
def test_future_or_unknown_evidence_is_rejected_for_every_generated_component(arm, location):
    data = dataset()
    history = []
    request = core.build_request(data, arm, history)
    if location == "update":
        history = [answer(request, "wait")]
        request = core.build_request(data, arm, history)
    response = answer(request, "ask" if history else "wait")
    row = response["cases"][0]
    target = {"candidate": row["hypotheses"][0]["case"] if row["hypotheses"] else None,
              "task": row["task_findings"][0], "question": row["next_question"],
              "update": row["hypothesis_updates"][0] if row["hypothesis_updates"] else None}[location]
    target["evidence_ids"] = ["result"]
    with pytest.raises(ValueError, match="visible evidence reference"):
        core.accept_response(data, arm, history, response)


def test_existing_hypogen_repeat_question_gate_is_preserved_without_redrawing():
    data = dataset()
    result = core.replay(data, "hypogen", finish(data, "hypogen", repeat_question=True))
    event = result["events"][1]
    assert event["response"]["cases"][0]["next_question"]["action"] == "ask"
    assert event["accepted_cases"]["fixture-case"]["next_question"]["action"] == "stop"
    assert event["gate_changed_cases"] == ["fixture-case"]
    assert not result["final_task_scores"]["fixture-case"]["correct_resolution_at_2"]
    direct = core.replay(data, "direct_astra", finish(data, "direct_astra", repeat_question=True))
    assert direct["final_task_scores"]["fixture-case"]["correct_resolution_at_2"]


@pytest.mark.parametrize("mutation", ["missing_target", "self_selected_target", "duplicate_target", "duplicate_candidate", "initial_update"])
def test_fixed_task_coverage_and_initial_identity_contracts(mutation):
    data = dataset()
    request = core.build_request(data, "direct_astra", [])
    response = answer(request, "wait")
    row = response["cases"][0]
    if mutation == "missing_target":
        row["task_findings"] = []
    elif mutation == "self_selected_target":
        row["task_findings"][0]["target_id"] = "h1"
    elif mutation == "duplicate_target":
        row["task_findings"].append(deepcopy(row["task_findings"][0]))
    elif mutation == "duplicate_candidate":
        row["hypotheses"].append(deepcopy(row["hypotheses"][0]))
    else:
        row["hypothesis_updates"] = [{"hypothesis_id": "h1", "status": "unresolved", "evidence_ids": [], "reason": "Initial update is disallowed."}]
    with pytest.raises(ValueError):
        core.accept_response(data, "direct_astra", [], response)


@pytest.mark.parametrize("mutation", ["relabel_fixture", "wrong_basis", "non_boolean_synthetic", "non_boolean_eligibility", "receipt_hash", "missing_receipt"])
def test_fixture_and_source_provenance_cannot_be_silently_relabelled(mutation):
    data = dataset()
    if mutation == "relabel_fixture":
        data["scope"] = "archival_development"
        data["cases"][0]["track"] = "archival"
        for e in data["cases"][0]["evidence"]:
            e["synthetic"] = False
        for receipt in data["receipts"]:
            receipt["availability_basis"] = "archival_publication_proxy"
    elif mutation == "wrong_basis":
        data["receipts"][0]["availability_basis"] = "archival_publication_proxy"
    elif mutation == "non_boolean_synthetic":
        data["cases"][0]["evidence"][0]["synthetic"] = "true"
    elif mutation == "non_boolean_eligibility":
        data["cases"][0]["review_eligibility"]["quality_required"] = 1
    elif mutation == "receipt_hash":
        data["receipts"][0]["excerpt_sha256"] = "0" * 64
    else:
        data["receipts"].pop()
    with pytest.raises(ValueError):
        core.validate_dataset(data)


def test_empty_pool_needs_gap_and_raw_candidate_cap_is_shared():
    data = dataset()
    for arm in core.ARMS:
        request = core.build_request(data, arm, [])
        response = answer(request, "wait", candidates=[])
        response["cases"][0]["gaps"] = []
        with pytest.raises(ValueError, match="explicit gap"):
            core.accept_response(data, arm, [], response)
        response = answer(request, "wait", candidates=[candidate(str(i)) for i in range(4)])
        with pytest.raises(ValueError):
            core.accept_response(data, arm, [], response)


def test_dataset_question_respects_native_branch_limit_for_both_arms_before_dispatch():
    data = dataset()
    data["cases"][0]["question"] = "x" * 2401
    with pytest.raises(ValueError):
        core.validate_dataset(data)


def test_late_invalid_batch_row_never_mutates_supplied_data_or_history():
    data = dataset()
    extra = deepcopy(data["cases"][0])
    extra["id"] = "fixture-second"
    data["cases"].append(extra)
    data["case_notes"][extra["id"]] = {"fixture_only": True}
    refresh_receipts(data)
    before = deepcopy(data)
    request = core.build_request(data, "direct_astra", [])
    response = answer(request, "wait")
    response["cases"][1]["next_question"]["parent_question"] = "Wrong parent"
    with pytest.raises(ValueError, match="parent_question"):
        core.accept_response(data, "direct_astra", [], response)
    assert data == before
    assert core.build_request(data, "direct_astra", []) == request


def test_hash_binding_final_stop_budget_and_duplicate_json_keys():
    data = dataset()
    request = core.build_request(data, "direct_astra", [])
    response = answer(request, "wait")
    response["request_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="request hash"):
        core.accept_response(data, "direct_astra", [], response)
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        core.accept_response(data, "direct_astra", [], '{"cases":[],"cases":[]}')
    responses = finish(data, "direct_astra")
    last = deepcopy(responses[-1])
    request = core.build_request(data, "direct_astra", responses[:2])
    last = answer(request, "ask", supported=True)
    with pytest.raises(ValueError, match="must use stop"):
        core.accept_response(data, "direct_astra", responses[:2], last)
    with pytest.raises(ValueError, match="already complete"):
        core.build_request(data, "direct_astra", responses)


def test_mechanical_task_status_match_is_not_a_semantic_quality_certificate():
    data = dataset(future=False)
    responses = finish(data, "direct_astra", "ask")
    responses[-1]["cases"][0]["task_findings"][0]["reason"] = "An unrelated moon event established profits, contrary to the source scope."
    result = core.replay(data, "direct_astra", responses)
    assert result["final_task_scores"]["fixture-case"]["correct_resolution_at_2"]
    assert result["semantic_verified"] is False


def test_common_character_limits_apply_before_any_native_filter():
    data = dataset()
    for arm in core.ARMS:
        request = core.build_request(data, arm, [])
        response = answer(request, "wait")
        response["cases"][0]["hypotheses"][0]["case"]["title"] = "x" * core.MAX_CASE_RESPONSE_CHARACTERS
        with pytest.raises(ValueError, match="Case response exceeds"):
            core.accept_response(data, arm, [], response)
        response["cases"][0]["hypotheses"][0]["case"]["title"] = "x" * core.MAX_RESPONSE_CHARACTERS
        with pytest.raises(ValueError, match="Response exceeds"):
            core.accept_response(data, arm, [], response)


def test_private_reference_reachability_uses_announced_clock_and_does_not_rewrite_inputs():
    data = dataset()
    before = deepcopy(data)
    result = core.reference_reachability(data)["fixture-case"]
    assert result["reachable"]
    assert [step["action"] for step in result["action_witness"]] == ["wait", "check"]
    assert result["action_witness"][0]["as_of"] == "2024-01-04T12:00:00+00:00"
    assert result["semantic_verified"] is False
    assert data == before
    data["cases"][0]["wait_bindings"] = []
    assert core.reference_reachability(data)["fixture-case"]["reachable"] is False


def test_reference_reachability_rejects_delayed_source_after_the_only_known_checkpoint():
    data = dataset()
    case = data["cases"][0]
    case["actions"][0]["available_at"] = "2024-01-04T18:00:00+00:00"
    case["evidence"][1]["available_at"] = "2024-01-04T18:00:00+00:00"
    refresh_receipts(data)
    # E3 allows the reference because the source arrives before horizon, but
    # the shared announced-clock policy cannot reach it within two actions.
    core.validate_dataset(data)
    result = core.reference_reachability(data)["fixture-case"]
    assert not result["reachable"]
    assert result["required_evidence_ids"] == ["result"]
    assert case["task_reference"]["task-close"]["status"] == "supported"


def test_reference_reachability_requires_joint_budget_not_individual_source_availability():
    data = dataset(future=False)
    case = data["cases"][0]
    for i in (2, 3):
        evidence = deepcopy(case["evidence"][1])
        evidence.update(id=f"result-{i}", source=f"https://example.invalid/result-{i}")
        case["evidence"].append(evidence)
        case["actions"].append({"id": f"check-{i}", "question": f"Read fixture source {i}.",
                                "available_at": evidence["available_at"], "evidence_id": evidence["id"]})
        case["task_reference"]["task-close"]["evidence_ids"].append(evidence["id"])
    refresh_receipts(data)
    assert not core.reference_reachability(data)["fixture-case"]["reachable"]
    case["initial_evidence_ids"].extend(["result", "result-2", "result-3"])
    result = core.reference_reachability(data)["fixture-case"]
    assert result["reachable"] and result["action_witness"] == []
