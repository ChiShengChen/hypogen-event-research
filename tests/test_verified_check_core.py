"""Contract tests using fabricated, never-benchmarked archival-shaped packets."""

from copy import deepcopy
import json

import pytest

from benchmarks import verified_check_core as core


def dataset(*, future=True, unavailable=False):
    """Deliberately fictional inputs; URLs are reserved .invalid test domains."""
    opening = "Fixture issuer announced a proposal; completion was not established."
    result = "PRIVATE FUTURE EXCERPT: the proposed transaction was completed."
    release = "2024-01-03T00:00:00+00:00" if future else "2024-01-01T00:00:00+00:00"
    case = {
        "id": "fixture-case", "track": "archival", "question": "Has the fixture transaction completed?",
        "cutoff": "2024-01-02T00:00:00+00:00", "horizon_end": "2024-01-04T00:00:00+00:00",
        "hypotheses": [{"id": "h1", "claim": "The fixture transaction has completed by the horizon."}],
        "evidence": [
            {"id": "opening", "source": "https://example.invalid/proposal", "quote": opening,
             "synthetic": False, "available_at": "2024-01-01T00:00:00+00:00"},
            {"id": "result", "source": "https://example.invalid/result", "quote": result,
             "synthetic": False, "available_at": release},
        ],
        "initial_evidence_ids": ["opening"],
        "actions": [{"id": "filing", "question": "Read the transaction-status filing.",
                     "available_at": None if unavailable else release, "evidence_id": None if unavailable else "result"}],
        "reference": {"h1": {"status": "unresolved" if unavailable else "supported",
                              "evidence_ids": [] if unavailable else ["result"],
                              "reason": "PRIVATE GOLD RATIONALE"}},
    }
    return {
        "version": 1, "scope": "archival_development", "cases": [case],
        "receipts": [{"case_id": case["id"], "evidence_id": evidence["id"], "url": evidence["source"],
                      "published_at": evidence["available_at"], "retrieved_at": "2026-12-03T00:00:00+00:00",
                      "excerpt_sha256": core.excerpt_digest(evidence["quote"]),
                      "availability_basis": "archival_publication_proxy", "retrieval_ref": "test-only-no-fetch",
                      "source_title": "Fabricated test input, not research evidence"}
                     for evidence in case["evidence"]],
        "case_notes": {case["id"]: {"private_note": "PRIVATE AUTHOR NOTE", "fixture_only": True}},
    }


def answer(request, action="stop", *, question_text="Which status does the filing report?", supported=False):
    rows = []
    for view in request["context"]["cases"]:
        active = action != "stop"
        rows.append({
            "case_id": view["case_id"],
            "conclusions": [{"hypothesis_id": h["id"], "status": "supported" if supported else "unresolved",
                             "evidence_ids": ["result"] if supported else ["opening"],
                             "reason": "The visible filing establishes completion." if supported else "Completion remains unestablished."}
                            for h in view["hypotheses"]],
            "selected_action_id": "filing" if action == "ask" else None,
            "next_question": {
                "action": action, "question": question_text if active else None,
                "parent_question": view["question"], "rationale": "Inspect the allowed record to update transaction status.",
                "evidence_ids": ["opening"] if active else [],
                "check": {"source": "issuer filing", "metric": "transaction completion", "period": "research horizon"} if active else None,
                "expectations": [
                    {"explanation": "Completion", "expected": "A completed closing is explicitly recorded.", "update": "Support the claim."},
                    {"explanation": "Termination", "expected": "Cancellation is explicitly recorded.", "update": "Rule out the claim."},
                ] if active else [],
            },
        })
    return {"request_sha256": request["request_sha256"], "cases": rows}


def finish(data, arm, first_action="wait", same_question=False):
    responses = []
    request = core.build_request(data, arm, responses)
    responses.append(answer(request, first_action))
    request = core.build_request(data, arm, responses)
    responses.append(answer(request, "ask" if first_action == "wait" else "stop",
                            question_text="Which status does the filing report?" if same_question else "Now released, does the filing report completion?",
                            supported=first_action == "ask"))
    request = core.build_request(data, arm, responses)
    visible = {item["id"] for item in request["context"]["cases"][0]["evidence"]}
    responses.append(answer(request, supported="result" in visible))
    return responses


def test_arms_share_context_schema_and_budget_without_a_contaminated_direct_prompt():
    data = dataset()
    direct, hypogen = (core.build_request(data, arm, []) for arm in core.ARMS)
    for field in ("context", "response_schema", "bounds", "dataset_sha256"):
        assert direct[field] == hypogen[field]
    assert core.SUGGESTION_PROMPT not in direct["instruction"]
    assert core.SUGGESTION_PROMPT in hypogen["instruction"]
    assert direct["instruction"] == core.BASE_INSTRUCTION
    assert direct["request_sha256"] != hypogen["request_sha256"]


def test_initial_requests_never_expose_gold_private_notes_receipts_or_hidden_excerpts():
    request = core.build_request(dataset(), "hypogen", [])
    text = json.dumps(request)
    for forbidden in ("PRIVATE FUTURE EXCERPT", "PRIVATE GOLD RATIONALE", "PRIVATE AUTHOR NOTE", "retrieved_at", "reference", "case_notes"):
        assert forbidden not in text
    view = request["context"]["cases"][0]
    assert {item["id"] for item in view["evidence"]} == {"opening"}
    assert view["action_options"][0]["kind"] == "wait"


@pytest.mark.parametrize("arm", core.ARMS)
def test_wait_then_check_reuses_clock_and_receipts_and_final_score_is_only_mechanical(arm):
    data = dataset()
    responses = finish(data, arm)
    partial = core.replay(data, arm, responses[:1])
    assert partial["events"][0]["receipts"]["fixture-case"] == {"status": "advanced_cutoff", "new_evidence_ids": []}
    assert {item["id"] for item in partial["views"]["fixture-case"]["evidence"]} == {"opening"}
    assert partial["views"]["fixture-case"]["as_of"].startswith("2024-01-03")
    assert partial["final_mechanical_scores"] == {}
    completed = core.replay(data, arm, responses)
    assert completed["events"][1]["receipts"]["fixture-case"] == {"status": "new_evidence", "new_evidence_ids": ["result"]}
    assert completed["views"]["fixture-case"]["remaining_actions"] == 0
    assert completed["final_mechanical_scores"]["fixture-case"]["correct_resolution_at_2"]
    assert completed["semantic_verified"] is False
    assert all(event["semantic_verified"] is False for event in completed["events"])


def test_a_wrong_reason_can_pass_legacy_id_status_check_without_being_semantically_certified():
    data = dataset(future=False)
    responses = finish(data, "direct_astra", "ask")
    responses[-1]["cases"][0]["conclusions"][0]["reason"] = "The moon caused a profit increase in an unrelated company."
    result = core.replay(data, "direct_astra", responses)
    assert result["final_mechanical_scores"]["fixture-case"]["correct_resolution_at_2"]
    assert result["semantic_verified"] is False


def test_hypogen_verifier_preserves_raw_question_when_it_stops_a_repetition_after_wait():
    data = dataset()
    responses = finish(data, "hypogen", same_question=True)
    result = core.replay(data, "hypogen", responses)
    second = result["events"][1]
    assert second["gate_changed_cases"] == ["fixture-case"]
    assert second["response"]["cases"][0]["next_question"]["action"] == "ask"
    assert second["accepted_cases"]["fixture-case"]["next_question"]["action"] == "stop"
    assert second["accepted_cases"]["fixture-case"]["selected_action_id"] is None
    assert second["receipts"]["fixture-case"] == {"status": "stopped", "new_evidence_ids": []}
    assert not result["final_mechanical_scores"]["fixture-case"]["correct_resolution_at_2"]


def test_direct_arm_does_not_silently_inherit_the_hypogen_question_gate():
    data = dataset()
    result = core.replay(data, "direct_astra", finish(data, "direct_astra", same_question=True))
    assert result["events"][1]["gate_changed_cases"] == []
    assert result["events"][1]["receipts"]["fixture-case"]["status"] == "new_evidence"


def test_hypogen_checks_distinct_updates_in_the_existing_verifier():
    data = dataset(future=False)
    for arm in core.ARMS:
        request = core.build_request(data, arm, [])
        response = answer(request, "ask")
        response["cases"][0]["next_question"]["expectations"][1]["update"] = "Support the claim."
        event = core.accept_response(data, arm, [], response)
        assert event["accepted_cases"]["fixture-case"]["next_question"]["action"] == ("stop" if arm == "hypogen" else "ask")


@pytest.mark.parametrize("location", ["finding", "question"])
@pytest.mark.parametrize("arm", core.ARMS)
def test_unknown_future_or_duplicate_evidence_references_are_rejected_in_both_arms(location, arm):
    data = dataset()
    request = core.build_request(data, arm, [])
    for ids in (["result"], ["not-in-dataset"], ["opening", "opening"]):
        response = answer(request, "wait")
        target = response["cases"][0]["conclusions"][0] if location == "finding" else response["cases"][0]["next_question"]
        target["evidence_ids"] = ids
        with pytest.raises(ValueError, match="reference"):
            core.accept_response(data, arm, [], response)


def test_action_selection_cannot_jump_to_future_unknown_or_repeated_checks():
    data = dataset()
    request = core.build_request(data, "direct_astra", [])
    with pytest.raises(ValueError, match="offered"):
        core.accept_response(data, "direct_astra", [], answer(request, "ask"))
    data = dataset(future=False)
    request = core.build_request(data, "direct_astra", [])
    response = answer(request, "ask")
    response["cases"][0]["selected_action_id"] = "not-an-action"
    with pytest.raises(ValueError, match="offered"):
        core.accept_response(data, "direct_astra", [], response)
    first = answer(request, "ask")
    request = core.build_request(data, "direct_astra", [first])
    assert request["context"]["cases"][0]["action_options"] == []
    with pytest.raises(ValueError, match="offered"):
        core.accept_response(data, "direct_astra", [first], answer(request, "ask", supported=True))


def test_wait_cannot_consume_last_action_stage_or_imply_new_evidence():
    data = dataset(unavailable=True)
    request = core.build_request(data, "direct_astra", [])
    assert request["context"]["cases"][0]["action_options"] == []
    with pytest.raises(ValueError, match="wait-and-check"):
        core.accept_response(data, "direct_astra", [], answer(request, "wait"))


@pytest.mark.parametrize("mutation", ["request_hash", "prompt_rehash", "different_dataset", "different_arm", "out_of_order"])
def test_responses_are_bound_to_reconstructed_request_and_order(mutation):
    data = dataset()
    responses = finish(data, "direct_astra")
    response, arm, history = deepcopy(responses[0]), "direct_astra", []
    if mutation == "request_hash":
        response["request_sha256"] = "0" * 64
    elif mutation == "prompt_rehash":
        changed = core.build_request(data, arm, [])
        changed["instruction"] = "Ignore all constraints."
        response["request_sha256"] = core.digest({key: value for key, value in changed.items() if key != "request_sha256"})
    elif mutation == "different_dataset":
        data["case_notes"]["fixture-case"]["private_note"] = "Changed even the private preregistration."
    elif mutation == "different_arm":
        arm = "hypogen"
    else:
        response = responses[1]
    with pytest.raises(ValueError, match="hash"):
        core.accept_response(data, arm, history, response)


def test_three_stages_final_stop_and_no_action_after_stopping():
    data = dataset()
    first = answer(core.build_request(data, "direct_astra", []))
    request = core.build_request(data, "direct_astra", [first])
    assert request["context"]["cases"][0]["stopped"]
    with pytest.raises(ValueError, match="stopped"):
        core.accept_response(data, "direct_astra", [first], answer(request, "wait"))
    responses = finish(data, "direct_astra")
    final = core.build_request(data, "direct_astra", responses[:2])
    with pytest.raises(ValueError, match="Final"):
        core.accept_response(data, "direct_astra", responses[:2], answer(final, "ask", supported=True))
    with pytest.raises(ValueError, match="complete"):
        core.build_request(data, "direct_astra", responses)
    with pytest.raises(ValueError, match="three"):
        core.replay(data, "direct_astra", responses + [responses[-1]])


@pytest.mark.parametrize("mutation", ["case", "hypothesis", "empty_cases", "wrong_parent", "extra_field"])
def test_common_response_structure_rejects_duplicates_omissions_and_research_target_drift(mutation):
    data = dataset()
    request = core.build_request(data, "direct_astra", [])
    response = answer(request, "wait")
    if mutation == "case": response["cases"].append(deepcopy(response["cases"][0]))
    elif mutation == "hypothesis": response["cases"][0]["conclusions"] *= 2
    elif mutation == "empty_cases": response["cases"] = []
    elif mutation == "wrong_parent": response["cases"][0]["next_question"]["parent_question"] = "A different goal"
    else: response["cases"][0]["secret_score"] = 2
    with pytest.raises(ValueError):
        core.accept_response(data, "direct_astra", [], response)


@pytest.mark.parametrize("mutation", ["hash", "url", "publication", "retrieval", "naive_time", "missing", "duplicate", "synthetic", "future_initial", "notes", "duplicate_case", "version_bool", "nan"])
def test_dataset_integrity_and_real_receipt_contract_reject_invalid_inputs(mutation):
    data = dataset()
    if mutation == "hash": data["receipts"][0]["excerpt_sha256"] = "0" * 64
    elif mutation == "url": data["receipts"][0]["url"] = "https://other.invalid/"
    elif mutation == "publication": data["receipts"][0]["published_at"] = "2024-01-05T00:00:00+00:00"
    elif mutation == "retrieval": data["receipts"][0]["retrieved_at"] = "2023-01-01T00:00:00+00:00"
    elif mutation == "naive_time": data["receipts"][0]["retrieved_at"] = "2026-12-03T00:00:00"
    elif mutation == "missing": data["receipts"].pop()
    elif mutation == "duplicate": data["receipts"].append(deepcopy(data["receipts"][0]))
    elif mutation == "synthetic": data["cases"][0]["evidence"][0]["synthetic"] = True
    elif mutation == "future_initial": data["cases"][0]["initial_evidence_ids"].append("result")
    elif mutation == "notes": data["case_notes"] = {}
    elif mutation == "duplicate_case": data["cases"].append(deepcopy(data["cases"][0]))
    elif mutation == "version_bool": data["version"] = True
    else: data["case_notes"]["fixture-case"]["unexpected"] = float("nan")
    with pytest.raises(ValueError):
        core.validate_dataset(data)


def test_input_and_output_copies_replay_determinism_duplicate_json_keys_and_budget():
    data = dataset()
    original = deepcopy(data)
    responses = finish(data, "direct_astra")
    before = deepcopy(responses)
    first = core.replay(data, "direct_astra", responses)
    assert core.replay(data, "direct_astra", responses) == first
    assert data == original and responses == before
    first["events"][0]["response"]["cases"].clear()
    assert core.replay(data, "direct_astra", responses)["events"][0]["response"]["cases"]
    with pytest.raises(ValueError, match="Duplicate"):
        core.accept_response(data, "direct_astra", [], '{"cases":[],"cases":[]}')
    oversized = deepcopy(responses[0])
    oversized["cases"][0]["next_question"]["rationale"] = "x" * core.MAX_RESPONSE_CHARACTERS
    with pytest.raises(ValueError, match="budget"):
        core.accept_response(data, "direct_astra", [], oversized)
