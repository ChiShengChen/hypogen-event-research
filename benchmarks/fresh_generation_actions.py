"""Versioned control contracts for the offline fresh-generation adapter.

Contracts and diagnostics use only the public case view. Private action
availability must never be consulted to explain why a proposed ID is illegal.
The response schema advertises legal controls; runtime validation separately
records structurally valid control violations without repairing the proposal.
"""

from copy import deepcopy

from research_app.hypothesis_questions import QuestionDraft


class _LiteralQuestionDraft(QuestionDraft):
    # Preserve the native shape and validators, but check the literal outer
    # strings before a rejected proposal is delivered without normalization.
    model_config = {"str_strip_whitespace": False}


def validate_literal_question(question):
    """Check native field bounds before retaining literal rejected prose."""
    _LiteralQuestionDraft.model_validate(question)


ACTION_CONTRACT_INSTRUCTION = (
    "\n\nAction contract version 2: each case's action_contract is authoritative. "
    "Choose only an allowed_actions value. For ask, selected_action_id must be one of legal_check_ids; "
    "for wait or stop it must be null. Stop is always allowed. Wait is allowed only when an explicit "
    "wait option supplies a precise publicly announced checkpoint listed in wait_checkpoints. "
    "If no wait is offered, you cannot advance the clock. A month-only schedule or an unknown release "
    "date does not authorize wait: stop honestly or choose an offered check, and do not invent a date. "
    "A recognizable invalid control choice is preserved as an invalid_action receipt, acquires no "
    "evidence and does not advance time. At an active stage 0 or 1 it consumes one of the existing "
    "two action opportunities; there is no extra attempt or replacement answer. Final or closed cases "
    "must use stop, and invalid controls there consume no additional opportunity."
)


def validate_version(value=1):
    """Return a supported literal integer version, never a coerced boolean."""
    if type(value) is not int or value not in (1, 2):
        raise ValueError("action_contract_version must be the integer 1 or 2")
    return value


def action_contract(view, stage, *, final_stage):
    """Derive a case's complete legal control menu from its visible state."""
    if view["stopped"]:
        reason = "already_stopped"
    elif stage >= final_stage:
        reason = "final_assessment"
    elif view["remaining_actions"] <= 0:
        reason = "action_budget_exhausted"
    else:
        reason = "active"
    active = reason == "active"
    options = view["action_options"] if active else []
    check_ids = [option["id"] for option in options if option["kind"] == "check"]
    checkpoints = [option["checkpoint_at"] for option in options if option["kind"] == "wait"]
    allowed = (["ask"] if check_ids else []) + (["wait"] if checkpoints else []) + ["stop"]
    return {"allowed_actions": allowed, "legal_check_ids": check_ids,
            "wait_checkpoints": checkpoints, "restriction_reason": reason}


def bind_response_schema(schema, views):
    """Constrain case-specific controls without imposing an array order.

    Structural Pydantic validation remains the runtime boundary. These JSON
    Schema constraints guide generation and deliberately reject proposals that
    runtime version 2 can retain as identifiable invalid-action receipts.
    """
    result = deepcopy(schema)
    cases = result["properties"]["cases"]
    ids = [view["case_id"] for view in views]
    cases["minItems"] = cases["maxItems"] = len(ids)
    items = cases["items"]
    items["properties"] = {"case_id": {"enum": ids}}
    items["allOf"] = []
    # contains counts enforce exact coverage while allowing any case order.
    cases["allOf"] = []
    for view in views:
        contract = view["action_contract"]
        identity = {"properties": {"case_id": {"const": view["case_id"]}}, "required": ["case_id"]}
        selected = {"enum": contract["legal_check_ids"]} if contract["legal_check_ids"] else {"not": {}}
        items["allOf"].append({
            "if": identity,
            "then": {
                "properties": {"next_question": {"properties": {
                    "action": {"enum": contract["allowed_actions"]}}}},
                "allOf": [{
                    "if": {"properties": {"next_question": {
                        "properties": {"action": {"const": "ask"}}, "required": ["action"]}},
                           "required": ["next_question"]},
                    "then": {"properties": {"selected_action_id": selected}},
                    "else": {"properties": {"selected_action_id": {"type": "null"}}},
                }],
            },
        })
        cases["allOf"].append({"contains": identity, "minContains": 1, "maxContains": 1})
    return result


def control_violations(contract, action, selected_action_id):
    """Identify illegal controls without learning hidden/future ID meanings."""
    codes = []
    if contract["restriction_reason"] != "active" and action != "stop":
        codes.append("non_stop_in_closed_case")
    if action == "ask" and selected_action_id not in contract["legal_check_ids"]:
        codes.append("check_not_offered")
    elif action != "ask" and selected_action_id is not None:
        codes.append("selected_action_id_must_be_null")
    if action == "wait" and "wait" not in contract["allowed_actions"]:
        codes.append("wait_not_offered")
    return codes


def invalid_action_receipt(session, stage, action, selected_action_id, codes, *, final_stage):
    """Charge one active opportunity without executing or repairing a control.

    Final-stage completion is enforced by stage count, not by inventing a stop
    action. A final or already-stopped case retains its actual terminal state.
    """
    before = session.cutoff.isoformat()
    consumed = (stage < final_stage and not session.stopped and
                session.view()["remaining_actions"] > 0)
    if consumed:
        session.actions_used += 1
    return {"status": "invalid_action", "violation_codes": list(codes),
            "proposed_action": action, "proposed_action_id": selected_action_id,
            "consumed_action": consumed, "new_evidence_ids": [],
            "as_of_before": before, "as_of_after": session.cutoff.isoformat()}
