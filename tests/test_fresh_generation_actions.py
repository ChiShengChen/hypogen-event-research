"""Version 2 software fixtures only; no model run or historical quality score."""

import builtins
from copy import deepcopy
import importlib.util
import json

from jsonschema import Draft202012Validator
import pytest

from benchmarks import fresh_generation_core as core
from benchmarks.fresh_generation_actions import action_contract
from test_fresh_generation_core import answer, candidate, dataset, finish, refresh_receipts


def request(data, arm="direct_astra", responses=None):
    return core.build_request(data, arm, responses or [], action_contract_version=2)


def accept(data, response, arm="direct_astra", responses=None):
    return core.accept_response(data, arm, responses or [], response, action_contract_version=2)


def replay(data, responses, arm="direct_astra"):
    return core.replay(data, arm, responses, action_contract_version=2)


def paired_data(*, second_future=False):
    data = dataset(future=False)
    other = dataset(future=second_future)["cases"][0]
    other["id"] = "fixture-second"
    other["actions"][0]["id"] = "second-status"
    if other["wait_bindings"]:
        other["wait_bindings"][0]["action_id"] = "second-status"
    data["cases"].append(other)
    data["case_notes"][other["id"]] = {"fixture_only": True}
    refresh_receipts(data)
    return data


@pytest.mark.parametrize("version", [True, False, 0, 3, 1.0, 2.0, "2", None])
def test_version_is_a_strict_supported_integer_for_all_public_entry_points(version):
    data = dataset()
    raw = answer(core.build_request(data, "direct_astra", []), "wait")
    for method, args in (
        (core.build_request, (data, "direct_astra", [])),
        (core.accept_response, (data, "direct_astra", [], raw)),
        (core.replay, (data, "direct_astra", [])),
    ):
        with pytest.raises(ValueError, match="integer 1 or 2"):
            method(*args, action_contract_version=version)


@pytest.mark.parametrize("arm", core.ARMS)
def test_default_and_explicit_legacy_shapes_and_errors_remain_unchanged(arm):
    data = dataset()
    legacy = core.build_request(data, arm, [])
    assert legacy == core.build_request(data, arm, [], action_contract_version=1)
    assert legacy["response_schema"] == core.BatchResponse.model_json_schema()
    assert "action_contract_version" not in legacy
    assert "action_contract" not in legacy["context"]["cases"][0]
    responses = finish(data, arm)
    result = core.replay(data, arm, responses)
    assert result == core.replay(data, arm, responses, action_contract_version=1)
    assert "action_contract_version" not in result
    assert all("invalid_action_cases" not in event for event in result["events"])
    data["cases"][0]["wait_bindings"] = []
    legacy = core.build_request(data, arm, [])
    with pytest.raises(ValueError, match="No visibly announced"):
        core.accept_response(data, arm, [], answer(legacy, "wait"))


def test_legacy_import_build_accept_and_replay_do_not_depend_on_v2_helper(monkeypatch):
    original_import = builtins.__import__

    def without_helper(name, *args, **kwargs):
        if name == "benchmarks.fresh_generation_actions":
            raise ImportError("Version 2 helper deliberately unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_helper)
    spec = importlib.util.spec_from_file_location("fresh_generation_legacy_isolated", core.__file__)
    isolated = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(isolated)
    for arm in core.ARMS:
        data = dataset()
        first = answer(isolated.build_request(data, arm, []), "wait")
        event = isolated.accept_response(data, arm, [], first)
        result = isolated.replay(data, arm, [first])
        assert event == result["events"][0]
        assert "action_contract_version" not in result


@pytest.mark.parametrize("arm", core.ARMS)
def test_versioned_request_hash_cannot_be_silently_reinterpreted(arm):
    data = dataset()
    old = answer(core.build_request(data, arm, []), "wait")
    new = answer(request(data, arm), "wait")
    with pytest.raises(ValueError, match="request hash"):
        accept(data, old, arm)
    with pytest.raises(ValueError, match="request hash"):
        core.accept_response(data, arm, [], new)


def test_v2_contract_schema_and_bounds_are_shared_by_both_arms():
    data = paired_data(second_future=True)
    direct, hypogen = (request(data, arm) for arm in core.ARMS)
    for field in ("context", "response_schema", "bounds", "dataset_sha256"):
        assert direct[field] == hypogen[field]
    assert direct["action_contract_version"] == hypogen["action_contract_version"] == 2
    assert direct["bounds"] == core.build_request(data, "direct_astra", [])["bounds"]
    first, second = direct["context"]["cases"]
    assert first["action_contract"] == {
        "allowed_actions": ["ask", "stop"], "legal_check_ids": ["status"],
        "wait_checkpoints": [], "restriction_reason": "active"}
    assert second["action_contract"] == {
        "allowed_actions": ["wait", "stop"], "legal_check_ids": [],
        "wait_checkpoints": ["2024-01-04T12:00:00+00:00"], "restriction_reason": "active"}
    for shared in ("If no wait is offered, you cannot advance the clock", "month-only", "do not invent a date"):
        assert shared in direct["instruction"] and shared in hypogen["instruction"]


def test_schema_binds_per_case_controls_and_ids_without_ordering_the_case_array():
    data = paired_data(second_future=True)
    req = request(data)
    validator = Draft202012Validator(req["response_schema"])
    validator.check_schema(req["response_schema"])
    valid = answer(req, "wait")
    valid["cases"][0] = answer(req, "ask")["cases"][0]
    assert validator.is_valid(valid)
    valid["cases"].reverse()
    assert validator.is_valid(valid)
    for case_index, action, selected in (
        (0, "ask", "second-status"), (0, "wait", None), (0, "ask", None),
        (1, "ask", "second-status"), (1, "wait", "second-status"), (1, "stop", "second-status"),
    ):
        bad = answer(req, action)
        bad["cases"] = deepcopy(list(reversed(valid["cases"])))
        bad["cases"][case_index]["next_question"]["action"] = action
        bad["cases"][case_index]["selected_action_id"] = selected
        assert not validator.is_valid(bad), (case_index, action, selected)
    bad = deepcopy(valid)
    bad["cases"][0] = deepcopy(bad["cases"][1])
    assert not validator.is_valid(bad)


@pytest.mark.parametrize("change", ["hidden_date", "missing_release", "unannounced_action"])
def test_contract_and_schema_do_not_reveal_hidden_future_availability(change):
    data = dataset()
    baseline = request(data)
    case = data["cases"][0]
    if change in ("hidden_date", "missing_release"):
        case["task_reference"]["task-close"] = {
            "status": "unresolved", "evidence_ids": ["opening"], "reason": "Synthetic unavailable result."}
        case["evidence"][1]["available_at"] = "2024-02-20T00:00:00+00:00"
        case["actions"][0].update(available_at="2024-02-20T00:00:00+00:00", evidence_id="result")
        if change == "missing_release":
            case["actions"][0].update(available_at=None, evidence_id=None)
    else:
        case["evidence"].append({"id": "hidden-result", "source": "https://example.invalid/hidden",
            "quote": "PRIVATE HIDDEN RESULT", "synthetic": True, "available_at": "2024-01-02T13:31:59+00:00"})
        case["actions"].append({"id": "hidden-check", "question": "PRIVATE HIDDEN CHECK",
            "evidence_id": "hidden-result", "available_at": "2024-01-02T13:31:59+00:00"})
    refresh_receipts(data)
    changed = request(data)
    assert changed["context"] == baseline["context"]
    assert changed["response_schema"] == baseline["response_schema"]
    for hidden in ("PRIVATE FUTURE EXCERPT", "PRIVATE TASK REFERENCE", "PRIVATE HIDDEN", "13:31:59", "2024-02-20"):
        assert hidden not in json.dumps(changed)


@pytest.mark.parametrize("arm", core.ARMS)
def test_unoffered_wait_preserves_the_proposal_and_charges_one_without_time_or_evidence(arm):
    data = dataset(future=False)
    req = request(data, arm)
    raw = answer(req, "wait")
    before = deepcopy(raw)
    assert not Draft202012Validator(req["response_schema"]).is_valid(raw)
    event = accept(data, json.dumps(raw), arm)
    assert raw == before and event["response"] == raw
    assert event["action_contract_version"] == 2
    assert event["invalid_action_cases"] == ["fixture-case"]
    assert event["gate_changed_cases"] == []
    assert event["accepted_cases"]["fixture-case"]["next_question"] == raw["cases"][0]["next_question"]
    receipt = event["receipts"]["fixture-case"]
    assert receipt == {
        "status": "invalid_action", "violation_codes": ["wait_not_offered"],
        "proposed_action": "wait", "proposed_action_id": None, "consumed_action": True,
        "new_evidence_ids": [], "as_of_before": "2024-01-02T00:00:00+00:00",
        "as_of_after": "2024-01-02T00:00:00+00:00"}
    result = replay(data, [raw], arm)
    view = result["views"]["fixture-case"]
    assert result["action_contract_version"] == 2
    assert view["remaining_actions"] == 1 and view["version"] == 1 and not view["stopped"]
    assert view["as_of"] == req["context"]["cases"][0]["as_of"]
    assert {e["id"] for e in view["evidence"]} == {"opening"}
    assert view["history"][0]["next_question"] == raw["cases"][0]["next_question"]
    assert view["history"][0]["receipt"] == receipt
    assert view["prior_questions"] == []


@pytest.mark.parametrize("arm", core.ARMS)
@pytest.mark.parametrize("selected", [None, "does-not-exist"])
def test_invalid_check_does_not_suppress_a_later_valid_check_or_native_question(arm, selected):
    data = dataset(future=False)
    first = answer(request(data, arm), "ask", action_id=selected)
    event = accept(data, first, arm)
    assert event["receipts"]["fixture-case"]["violation_codes"] == ["check_not_offered"]
    assert event["accepted_cases"]["fixture-case"]["selected_action_id"] == selected
    next_request = request(data, arm, [first])
    view = next_request["context"]["cases"][0]
    assert view["action_contract"]["legal_check_ids"] == ["status"]
    assert not view["prior_questions"]
    second = answer(next_request, "ask")  # The exact same question is now feasible.
    result = replay(data, [first, second], arm)
    assert result["events"][1]["receipts"]["fixture-case"]["status"] == "new_evidence"
    assert result["events"][1]["gate_changed_cases"] == []
    assert result["views"]["fixture-case"]["remaining_actions"] == 0


@pytest.mark.parametrize("arm", core.ARMS)
def test_previously_tried_check_is_invalid_and_cannot_be_native_rewritten_to_stop(arm):
    data = dataset(future=False)
    first = answer(request(data, arm), "ask")
    second = answer(request(data, arm, [first]), "ask")
    result = replay(data, [first, second], arm)
    event = result["events"][1]
    receipt = event["receipts"]["fixture-case"]
    assert receipt["violation_codes"] == ["check_not_offered"]
    assert receipt["consumed_action"] and receipt["new_evidence_ids"] == []
    assert event["accepted_cases"]["fixture-case"]["next_question"] == second["cases"][0]["next_question"]
    assert not event["gate_changed_cases"]
    assert result["views"]["fixture-case"]["remaining_actions"] == 0
    assert {e["id"] for e in result["views"]["fixture-case"]["evidence"]} == {"opening", "result"}


@pytest.mark.parametrize("action", ["wait", "stop"])
def test_illegal_nonnull_id_does_not_execute_stop_wait_or_mark_the_id_tried(action):
    data = dataset(future=False)
    first = answer(request(data, "hypogen"), action)
    first["cases"][0]["selected_action_id"] = "status"
    event = accept(data, first, "hypogen")
    assert "selected_action_id_must_be_null" in event["receipts"]["fixture-case"]["violation_codes"]
    assert event["accepted_cases"]["fixture-case"]["selected_action_id"] == "status"
    followup = request(data, "hypogen", [first])
    view = followup["context"]["cases"][0]
    assert view["remaining_actions"] == 1 and not view["stopped"]
    assert view["action_contract"]["legal_check_ids"] == ["status"]
    second = answer(followup, "ask")
    assert accept(data, second, "hypogen", [first])["receipts"]["fixture-case"]["status"] == "new_evidence"


def test_offered_wait_with_nonnull_id_fails_without_advancing_the_clock():
    data = dataset()
    first = answer(request(data), "wait")
    first["cases"][0]["selected_action_id"] = "status"
    receipt = accept(data, first)["receipts"]["fixture-case"]
    assert receipt["violation_codes"] == ["selected_action_id_must_be_null"]
    assert receipt["as_of_before"] == receipt["as_of_after"]
    assert receipt["consumed_action"] and not receipt["new_evidence_ids"]


@pytest.mark.parametrize("arm", core.ARMS)
def test_invalid_proposal_retains_literal_whitespace_and_never_repairs_a_selected_id(arm):
    data = dataset(future=False)
    raw = answer(request(data, arm), "ask", action_id=" status ")
    question = raw["cases"][0]["next_question"]
    question["question"] = "  " + question["question"] + "\n"
    question["rationale"] = "  " + question["rationale"] + "\n"
    question["check"]["source"] = "  Fictional issuer  "
    question["expectations"][0]["update"] += "  "
    event = accept(data, raw, arm)
    receipt = event["receipts"]["fixture-case"]
    assert receipt["violation_codes"] == ["check_not_offered"]
    assert receipt["proposed_action_id"] == " status "
    assert event["accepted_cases"]["fixture-case"]["selected_action_id"] == " status "
    assert event["accepted_cases"]["fixture-case"]["next_question"] == question
    assert event["response"] == raw
    view = request(data, arm, [raw])["context"]["cases"][0]
    assert view["history"][0]["next_question"] == question
    assert view["action_contract"]["legal_check_ids"] == ["status"]
    assert {e["id"] for e in view["evidence"]} == {"opening"}


@pytest.mark.parametrize("arm", core.ARMS)
def test_one_invalid_case_does_not_discard_another_cases_valid_evidence_action(arm):
    data = paired_data()
    req = request(data, arm)
    raw = answer(req, "ask", action_id="second-status")
    raw["cases"][0] = answer(req, "wait")["cases"][0]
    result = replay(data, [raw], arm)
    event = result["events"][0]
    assert event["invalid_action_cases"] == ["fixture-case"]
    assert event["receipts"]["fixture-case"]["status"] == "invalid_action"
    assert event["receipts"]["fixture-second"] == {"status": "new_evidence", "new_evidence_ids": ["result"]}
    assert all(view["remaining_actions"] == 1 for view in result["views"].values())
    assert {e["id"] for e in result["views"]["fixture-case"]["evidence"]} == {"opening"}
    assert {e["id"] for e in result["views"]["fixture-second"]["evidence"]} == {"opening", "result"}


@pytest.mark.parametrize("arm", core.ARMS)
def test_legal_wait_and_check_keep_existing_environment_results(arm):
    data = dataset()
    responses = []
    for action, question_text in (("wait", "Which status will the scheduled report establish?"),
                                  ("ask", "Does the now-visible report establish completion?"),
                                  ("stop", "Unused final question")):
        req = request(data, arm, responses)
        raw = answer(req, action, supported=action == "stop", question_text=question_text)
        Draft202012Validator(req["response_schema"]).validate(raw)
        responses.append(raw)
    result = replay(data, responses, arm)
    legacy = core.replay(data, arm, finish(data, arm))
    assert [event["receipts"] for event in result["events"]] == [event["receipts"] for event in legacy["events"]]
    assert all(event["invalid_action_cases"] == [] for event in result["events"])
    assert result["final_task_scores"] == legacy["final_task_scores"]
    assert result["views"]["fixture-case"]["as_of"] == "2024-01-04T12:00:00+00:00"


@pytest.mark.parametrize("final_action", ["ask", "wait", "stop"])
def test_final_invalid_controls_cost_zero_and_cannot_reopen_or_invent_a_stop(final_action):
    data = dataset(future=False)
    first = answer(request(data), "wait")
    second = answer(request(data, responses=[first]), "wait")
    req = request(data, responses=[first, second])
    contract = req["context"]["cases"][0]["action_contract"]
    assert contract["allowed_actions"] == ["stop"]
    assert contract["restriction_reason"] == "final_assessment"
    final = answer(req, final_action)
    if final_action == "stop":
        final["cases"][0]["selected_action_id"] = "status"
    assert not Draft202012Validator(req["response_schema"]).is_valid(final)
    result = replay(data, [first, second, final])
    receipt = result["events"][2]["receipts"]["fixture-case"]
    assert receipt["status"] == "invalid_action" and receipt["consumed_action"] is False
    assert not result["views"]["fixture-case"]["stopped"]
    assert result["views"]["fixture-case"]["remaining_actions"] == 0
    assert receipt["as_of_before"] == receipt["as_of_after"] and not receipt["new_evidence_ids"]
    with pytest.raises(ValueError, match="All three"):
        request(data, responses=[first, second, final])


def test_already_stopped_invalid_controls_cost_zero_and_preserve_closed_state():
    data = dataset(future=False)
    first = answer(request(data), "stop")
    req = request(data, responses=[first])
    assert req["context"]["cases"][0]["action_contract"] == {
        "allowed_actions": ["stop"], "legal_check_ids": [], "wait_checkpoints": [],
        "restriction_reason": "already_stopped"}
    second = answer(req, "ask")
    final = answer(request(data, responses=[first, second]), "wait")
    result = replay(data, [first, second, final])
    for event in result["events"][1:]:
        receipt = event["receipts"]["fixture-case"]
        assert receipt["consumed_action"] is False
        assert "non_stop_in_closed_case" in receipt["violation_codes"]
    assert result["views"]["fixture-case"]["stopped"]
    assert result["views"]["fixture-case"]["remaining_actions"] == 2


def test_visible_zero_budget_contract_only_allows_stop_even_if_options_are_present():
    view = request(dataset(future=False))["context"]["cases"][0]
    view["remaining_actions"] = 0
    contract = action_contract(view, 1, final_stage=2)
    assert contract == {"allowed_actions": ["stop"], "legal_check_ids": [], "wait_checkpoints": [],
                        "restriction_reason": "action_budget_exhausted"}


def test_invalid_controls_keep_native_candidate_publication_but_skip_semantic_question_rewrite(monkeypatch):
    data = dataset(future=False)
    raw = answer(request(data, "hypogen"), "wait", candidates=[candidate(), candidate("h2")])
    raw["cases"][0]["next_question"]["expectations"][1] = deepcopy(raw["cases"][0]["next_question"]["expectations"][0])

    def must_not_verify(*args, **kwargs):
        raise AssertionError("Invalid controls must not be rewritten by the semantic question gate")

    monkeypatch.setattr(core, "verify_question", must_not_verify)
    event = accept(data, raw, "hypogen")
    assert event["accepted_cases"]["fixture-case"]["hypotheses"] == [candidate()]
    assert event["candidate_gate_rejections"] == {"fixture-case": ["h2"]}
    assert event["candidate_gate_changed_cases"] == ["fixture-case"]
    assert event["accepted_cases"]["fixture-case"]["next_question"] == raw["cases"][0]["next_question"]
    assert event["gate_changed_cases"] == []


def test_legal_controls_still_run_the_existing_native_question_gate():
    data = dataset(future=False)
    raw = answer(request(data, "hypogen"), "ask")
    raw["cases"][0]["next_question"]["expectations"][1] = deepcopy(raw["cases"][0]["next_question"]["expectations"][0])
    event = accept(data, raw, "hypogen")
    assert event["accepted_cases"]["fixture-case"]["next_question"]["action"] == "stop"
    assert event["receipts"]["fixture-case"]["status"] == "stopped"
    assert event["gate_changed_cases"] == ["fixture-case"] and event["invalid_action_cases"] == []


@pytest.mark.parametrize("mutation", ["hash", "padded_hash", "missing_case", "duplicate_case", "padded_case", "parent",
                                     "padded_parent", "future_citation", "unknown_citation", "duplicate_citation",
                                     "padded_citation", "initial_update", "oversized_raw_case",
                                     "oversized_raw_question", "malformed_json"])
def test_structural_or_non_action_errors_stay_hard_and_no_session_is_mutated(mutation):
    data, sessions, events = core._restore(paired_data(), "direct_astra", [], action_contract_version=2)
    req = core._request(data, "direct_astra", sessions, events, action_contract_version=2)
    raw = answer(req, "wait")  # The first control is invalid, but must not yet be charged.
    second = raw["cases"][1]
    if mutation == "hash":
        raw["request_sha256"] = "0" * 64
    elif mutation == "padded_hash":
        raw["request_sha256"] += " "
    elif mutation == "missing_case":
        raw["cases"].pop()
    elif mutation == "duplicate_case":
        raw["cases"][1] = deepcopy(raw["cases"][0])
    elif mutation == "padded_case":
        second["case_id"] += " "
    elif mutation == "parent":
        second["next_question"]["parent_question"] = "Wrong parent"
    elif mutation == "padded_parent":
        second["next_question"]["parent_question"] += " "
    elif mutation.endswith("citation"):
        second["task_findings"][0]["evidence_ids"] = {
            "future_citation": ["result"], "unknown_citation": ["missing"],
            "duplicate_citation": ["opening", "opening"], "padded_citation": [" opening "]}[mutation]
    elif mutation == "initial_update":
        second["hypothesis_updates"] = [{"hypothesis_id": "h1", "status": "unresolved", "evidence_ids": [], "reason": "Illegal early update."}]
    elif mutation == "oversized_raw_case":
        second["next_question"]["rationale"] += " " * core.MAX_CASE_RESPONSE_CHARACTERS
    elif mutation == "oversized_raw_question":
        second["next_question"]["question"] += " " * 2400
    else:
        raw = '{"cases": [], "cases": []}'
    before = {ident: deepcopy(session.view()) for ident, session in sessions.items()}
    with pytest.raises(ValueError):
        core._apply(data, "direct_astra", sessions, events, raw, action_contract_version=2)
    assert {ident: session.view() for ident, session in sessions.items()} == before


@pytest.mark.parametrize("mutation", ["new_candidate", "missing_update", "unknown_update_citation"])
def test_later_candidate_immutability_and_citations_remain_hard(mutation):
    source = dataset(future=False)
    first = answer(request(source), "wait")
    data, sessions, events = core._restore(source, "direct_astra", [first], action_contract_version=2)
    req = core._request(data, "direct_astra", sessions, events, action_contract_version=2)
    raw = answer(req, "wait")
    if mutation == "new_candidate":
        raw["cases"][0]["hypotheses"] = [candidate()]
    elif mutation == "missing_update":
        raw["cases"][0]["hypothesis_updates"] = []
    else:
        raw["cases"][0]["hypothesis_updates"][0]["evidence_ids"] = ["result"]
    before = deepcopy(sessions["fixture-case"].view())
    with pytest.raises(ValueError, match="immutable|initially published|visible evidence"):
        core._apply(data, "direct_astra", sessions, events, raw, action_contract_version=2)
    assert sessions["fixture-case"].view() == before
