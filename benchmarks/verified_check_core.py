"""Bounded archival check replay; structural integrity is not semantic validation.

The direct arm receives the same task, evidence, action opportunities and response
schema as Hypogen. Hypogen additionally uses its existing question prompt and
question verifier. No model or network call is made by this module.
"""

from datetime import datetime
from hashlib import sha256
import json
import math
import re

from pydantic import Field

from benchmarks import hypothesis_evidence_e3 as environment
from research_app.hypothesis_questions import QuestionDraft, verify_question
from research_app.hypothesis_tree import SUGGESTION_PROMPT
from research_app.schema import Nonempty, Schema


ARMS = ("direct_astra", "hypogen")
STAGE_COUNT = 3
MAX_CASES = 6
MAX_RESPONSE_CHARACTERS = 42000
MAX_CASE_RESPONSE_CHARACTERS = 12000

BASE_INSTRUCTION = (
    "Assess each supplied case independently, in Traditional Chinese. Use only the evidence visible in "
    "that case; do not browse or use remembered future facts. The supplied hypotheses are fixed claims to "
    "test, not evidence. Assess each as supported, ruled_out or unresolved and cite exact visible evidence "
    "IDs. Match the entity, business, metric and period and distinguish forecasts from realized outcomes. "
    "Unavailable or undisclosed data is not contrary evidence. Do not assume the conclusion as a premise. "
    "Choose the most useful feasible next research question using the offered action_options and explain "
    "what different observations would change the judgment. Use the shared QuestionDraft format: ask "
    "selects an offered check ID in selected_action_id; wait or stop uses null. Copy the original case "
    "question exactly into parent_question. For ask/wait provide a public check and at least two conditional "
    "explanations with expected observations and updates. Do not invent probabilities or disclosure dates. "
    "Stop honestly when no feasible check can advance the goal. A wait only advances the archival clock "
    "and supplies no evidence; another check is needed to read a released record. These are archival "
    "publication-time proxies, not evidence that a researcher actually possessed a document at that time. "
    "There are two action stages followed by one final assessment stage. In the final stage or an already "
    "stopped case, use stop, null question, null check and empty expectations. The final assessment may "
    "reconsider the visible evidence but cannot acquire more. Return every case and fixed hypothesis "
    "exactly once. Preserve all unresolved limitations in the delivered reasons. No VOC estimates are "
    "requested. Return only the JSON response, including the request_sha256 supplied with this request."
)


class Conclusion(environment.Finding):
    hypothesis_id: Nonempty
    evidence_ids: list[Nonempty] = Field(max_length=20)
    reason: str = Field(min_length=1, max_length=1600)


class CaseReply(Schema):
    case_id: Nonempty
    conclusions: list[Conclusion] = Field(min_length=1, max_length=10)
    selected_action_id: Nonempty | None
    next_question: QuestionDraft


class BatchResponse(Schema):
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    cases: list[CaseReply] = Field(min_length=1, max_length=MAX_CASES)


def canonical(value):
    """Canonical Unicode JSON; also reject non-JSON objects and nonfinite values."""
    def check(item):
        if item is None or type(item) in (str, bool, int):
            return
        if type(item) is float and math.isfinite(item):
            return
        if type(item) is list:
            for child in item:
                check(child)
            return
        if type(item) is dict and all(type(key) is str for key in item):
            for child in item.values():
                check(child)
            return
        raise ValueError("Only finite JSON values are accepted")
    check(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(canonical(value).encode("utf-8")).hexdigest()


def excerpt_digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _object(value):
    if type(value) is str:
        value = json.loads(value, object_pairs_hook=_pairs,
                           parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite JSON")))
    if type(value) is not dict:
        raise ValueError("Expected a JSON object")
    return json.loads(canonical(value))


def _time(value):
    if not isinstance(value, str):
        raise ValueError("Receipt timestamps must be strings")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValueError("Invalid receipt timestamp") from error
    if result.utcoffset() is None:
        raise ValueError("Receipt timestamps must include a timezone")
    return result


def validate_dataset(raw):
    """Validate and copy a private dataset, including one receipt per excerpt.

    Excerpt hashes bind the supplied excerpts only, not full source documents or
    their truth. Case notes and reference findings never enter a model request.
    """
    data = _object(raw)
    if set(data) != {"version", "scope", "cases", "receipts", "case_notes"}:
        raise ValueError("Dataset fields must match the P3 wrapper")
    if type(data["version"]) is not int or data["version"] != 1 or data["scope"] != "archival_development":
        raise ValueError("Only version 1 archival_development datasets are accepted")
    if type(data["cases"]) is not list or not 1 <= len(data["cases"]) <= MAX_CASES:
        raise ValueError("Expected one to six development cases")
    cases = [environment.Case.model_validate(case) for case in data["cases"]]
    if len({case.id for case in cases}) != len(cases):
        raise ValueError("Duplicate case IDs")
    for case, original in zip(cases, data["cases"]):
        if case.track != "archival" or any(item.get("synthetic") is not False for item in original["evidence"]):
            raise ValueError("P3 accepts only nonsynthetic archival evidence")
        if not 1 <= len(case.hypotheses) <= 10 or len(case.actions) > 20 or len(case.evidence) > 40:
            raise ValueError("Case exceeds the fixed hypothesis/action/evidence bounds")
        if len(case.initial_evidence_ids) != len(set(case.initial_evidence_ids)):
            raise ValueError("Duplicate initial evidence IDs")
        for finding in case.reference.values():
            if len(finding.evidence_ids) != len(set(finding.evidence_ids)):
                raise ValueError("Duplicate reference evidence IDs")
    ids = {case.id for case in cases}
    if type(data["case_notes"]) is not dict or set(data["case_notes"]) != ids or any(
            type(note) is not dict for note in data["case_notes"].values()):
        raise ValueError("Private case notes must map exactly to the case IDs")
    evidence = {(case.id, item.id): item for case in cases for item in case.evidence}
    if type(data["receipts"]) is not list:
        raise ValueError("Receipts must be a list")
    seen = set()
    fields = {"case_id", "evidence_id", "url", "published_at", "retrieved_at", "excerpt_sha256",
              "availability_basis", "retrieval_ref", "source_title"}
    for receipt in data["receipts"]:
        if type(receipt) is not dict or set(receipt) != fields or any(
                type(value) is not str or not value.strip() for value in receipt.values()):
            raise ValueError("Each receipt must contain exactly the nonempty receipt fields")
        key = (receipt["case_id"], receipt["evidence_id"])
        if key not in evidence or key in seen:
            raise ValueError("Unknown or duplicate evidence receipt")
        seen.add(key)
        item = evidence[key]
        if receipt["url"] != item.source or not re.match(r"^https?://[^/\s]+", receipt["url"]):
            raise ValueError("Receipt URL must equal the evidence source URL")
        if receipt["availability_basis"] != "archival_publication_proxy":
            raise ValueError("Archival availability must be explicitly marked as a proxy")
        if receipt["excerpt_sha256"] != excerpt_digest(item.quote):
            raise ValueError("Receipt excerpt hash mismatch")
        published, retrieved = _time(receipt["published_at"]), _time(receipt["retrieved_at"])
        if published > item.available_at or retrieved < published:
            raise ValueError("Receipt publication, availability and retrieval times are inconsistent")
    if seen != set(evidence):
        raise ValueError("Every evidence excerpt requires one retrieval receipt")
    data["cases"] = [case.model_dump(mode="json") for case in cases]
    return data


def _arm(arm):
    if arm not in ARMS:
        raise ValueError("Unknown comparison arm")


def _options(session, events, case_id, stage):
    if session.stopped or stage >= STAGE_COUNT - 1 or not session.view()["remaining_actions"]:
        return []
    tried = {event["accepted_cases"][case_id]["selected_action_id"] for event in events}
    checks = [{"kind": "check", "id": action.id, "question": action.question,
               "available_at": action.available_at.isoformat()}
              for action in session.case.actions
              if action.available_at is not None and action.available_at <= session.cutoff
              and action.id not in tried and action.evidence_id not in session.known]
    future = [action for action in session.case.actions if action.available_at is not None
              and session.cutoff < action.available_at <= session.case.horizon_end]
    if stage == 0 and session.view()["remaining_actions"] >= 2 and future:
        next_release = min(action.available_at for action in future)
        checks.append({"kind": "wait", "id": "wait", "available_at": next_release.isoformat(),
                       "next_questions": [action.question for action in future if action.available_at == next_release]})
    return checks


def _views(sessions, events, stage):
    result = {}
    for case_id, session in sessions.items():
        history = [{"stage": event["stage"],
                    "selected_action_id": event["accepted_cases"][case_id]["selected_action_id"],
                    "action": event["accepted_cases"][case_id]["next_question"]["action"],
                    "receipt": event["receipts"][case_id]} for event in events]
        questions = [event["accepted_cases"][case_id]["next_question"]["question"] for event in events
                     if event["accepted_cases"][case_id]["next_question"]["question"] is not None]
        result[case_id] = session.view() | {
            "action_options": _options(session, events, case_id, stage),
            "history": history, "prior_questions": questions,
            "previous_conclusions": events[-1]["accepted_cases"][case_id]["conclusions"] if events else [],
        }
    return result


def _request(data, arm, sessions, events):
    stage = len(events)
    if stage >= STAGE_COUNT:
        raise ValueError("All three model stages are already complete")
    body = {
        "version": 1, "study": "verified_check_value", "arm": arm, "stage": stage,
        "dataset_sha256": digest(data),
        "instruction": BASE_INSTRUCTION + ("\n\nHypogen question policy:\n" + SUGGESTION_PROMPT
                                              if arm == "hypogen" else ""),
        "response_schema": BatchResponse.model_json_schema(),
        "bounds": {"max_response_characters": MAX_RESPONSE_CHARACTERS,
                   "max_case_response_characters": MAX_CASE_RESPONSE_CHARACTERS,
                   "max_actions_per_case": environment.MAX_ACTIONS,
                   "max_finding_reason_characters": 1600},
        "context": {"stage": stage, "final_assessment": stage == STAGE_COUNT - 1,
                    "cases": list(_views(sessions, events, stage).values())},
    }
    return body | {"request_sha256": digest(body)}


def _apply(data, arm, sessions, events, raw_response):
    request = _request(data, arm, sessions, events)
    raw = _object(raw_response)
    if len(canonical(raw)) > MAX_RESPONSE_CHARACTERS:
        raise ValueError("Response exceeds the common character budget")
    reply = BatchResponse.model_validate(raw)
    if reply.request_sha256 != request["request_sha256"]:
        raise ValueError("Response request hash does not match the reconstructed request")
    rows = {row.case_id: row for row in reply.cases}
    if set(rows) != set(sessions) or len(rows) != len(reply.cases):
        raise ValueError("Response requires every case exactly once")
    views = {view["case_id"]: view for view in request["context"]["cases"]}
    accepted, receipts, changed = {}, {}, []
    # Validate the whole batch before applying actions, so a late invalid row has
    # no externally visible partial event (sessions are local to this replay).
    for case_id, row in rows.items():
        if len(canonical(row.model_dump(mode="json"))) > MAX_CASE_RESPONSE_CHARACTERS:
            raise ValueError("Case response exceeds the common character budget")
        session, view, question = sessions[case_id], views[case_id], row.next_question
        if question.parent_question != session.case.question:
            raise ValueError("parent_question must preserve the exact research question")
        if len(row.conclusions) != len(session.case.hypotheses) or {
                finding.hypothesis_id for finding in row.conclusions} != {h.id for h in session.case.hypotheses}:
            raise ValueError("Every fixed hypothesis requires exactly one conclusion")
        known = set(session.known)
        for ids in [question.evidence_ids] + [finding.evidence_ids for finding in row.conclusions]:
            if len(ids) != len(set(ids)) or not set(ids) <= known:
                raise ValueError("Unknown, future or duplicate visible evidence reference")
        if session.stopped or request["stage"] == STAGE_COUNT - 1:
            if question.action != "stop" or row.selected_action_id is not None:
                raise ValueError("Final and already-stopped cases must use stop")
        if question.action == "ask":
            available = {choice["id"] for choice in view["action_options"] if choice["kind"] == "check"}
            if row.selected_action_id not in available:
                raise ValueError("Selected check is not a currently offered untried action")
        elif row.selected_action_id is not None:
            raise ValueError("wait and stop must have a null selected_action_id")
        if question.action == "wait" and not any(choice["kind"] == "wait" for choice in view["action_options"]):
            raise ValueError("No feasible wait-and-check path is offered")
        if arm == "hypogen":
            verified = verify_question(question, {"evidence": view["evidence"],
                                                  "prior_questions": view["prior_questions"],
                                                  "event_text": session.case.question})
            if verified != question:
                changed.append(case_id)
                row = row.model_copy(update={"next_question": verified, "selected_action_id": None})
        accepted[case_id] = row.model_dump(mode="json")
    for case_id, row in accepted.items():
        session = sessions[case_id]
        action = row["next_question"]["action"]
        if session.stopped:
            receipt = {"status": "already_stopped", "new_evidence_ids": []}
        elif request["stage"] == STAGE_COUNT - 1:
            session.apply(environment.Step(action="stop", rationale=row["next_question"]["rationale"]))
            receipt = {"status": "finalized", "new_evidence_ids": []}
        else:
            receipt = session.apply(environment.Step(action="check" if action == "ask" else action,
                                                     action_id=row["selected_action_id"],
                                                     rationale=row["next_question"]["rationale"]))
        receipts[case_id] = receipt
    return {"stage": request["stage"], "request_sha256": request["request_sha256"],
            "response": raw, "accepted_cases": accepted, "receipts": receipts,
            "gate_changed_cases": changed, "semantic_verified": False}


def _restore(dataset, arm, responses):
    _arm(arm)
    data = validate_dataset(dataset)
    if type(responses) is not list or len(responses) > STAGE_COUNT:
        raise ValueError("Response history must contain at most three ordered stages")
    sessions = {case["id"]: environment.Replay(environment.Case.model_validate(case)) for case in data["cases"]}
    events = []
    for response in responses:
        events.append(_apply(data, arm, sessions, events, response))
    return data, sessions, events


def build_request(dataset, arm, responses):
    """Reconstruct prior accepted actions and produce the next frozen request."""
    data, sessions, events = _restore(dataset, arm, responses)
    return _request(data, arm, sessions, events)


def accept_response(dataset, arm, previous_responses, response):
    """Validate a raw response against the reconstructed request, then apply it."""
    data, sessions, events = _restore(dataset, arm, previous_responses)
    return _apply(data, arm, sessions, events, response)


def replay(dataset, arm, responses):
    """Deterministically replay a complete or partial private response history."""
    data, sessions, events = _restore(dataset, arm, responses)
    scores = {}
    if len(events) == STAGE_COUNT:
        for case_id, session in sessions.items():
            findings = {row["hypothesis_id"]: environment.Finding.model_validate({
                key: row[key] for key in ("status", "evidence_ids", "reason")})
                for row in events[-1]["accepted_cases"][case_id]["conclusions"]}
            scores[case_id] = environment.score(session.case, findings, session.known)
    return {"arm": arm, "dataset_sha256": digest(data), "stage_count": len(events),
            "events": events, "views": _views(sessions, events, len(events)),
            "final_mechanical_scores": scores, "semantic_verified": False}
