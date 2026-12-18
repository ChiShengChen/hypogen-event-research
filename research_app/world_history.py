"""Read-only, point-in-time lessons from the V25 causal ledger."""

import json
from datetime import datetime

from . import causal_model, causal_session, mechanism_audit
from .earnings import EarningsError


def _visible_time(raw, cutoff):
    """Undated or ambiguous observations cannot establish what was known by the cutoff."""
    try:
        at = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return None
    return at if at.utcoffset() is not None and at <= cutoff else None


def _lesson(key, entry):
    # Stored current/score include *all* preceding updates. A skipped observation
    # must not re-enter via a later eligible row's cumulative snapshot.
    observations = entry["observations"]
    plan = causal_model.Plan.model_validate(entry["plan"])
    updates = [causal_session.Update.model_validate(event) for _, event in observations]
    findings = [update.finding for update in updates if update.finding]
    actual = next((update.actual for update in updates if update.actual), None)
    frozen = entry["frozen"]
    state = causal_model.evaluate(plan, findings) if findings else frozen
    score = causal_model.score(plan, frozen, state, actual) if actual else None
    snapshot = mechanism_audit._snapshot(entry, [event for _, event in observations], state, score)
    nodes = {node.id: node for node in plan.graph.nodes}
    checks = []
    for row in snapshot["nodes"]:
        node = nodes[row["id"]]
        checks.append(
            {
                "node_id": node.id,
                "role": node.role,
                "claim": node.claim,
                "check": node.check,
                "metric": node.metric,
                "falsifier": node.falsifier,
                "status": row["status"],
                "observed": bool(row["evidence"]),
                "evidence": row["evidence"],
            }
        )
    return {
        "key": key,
        "issuer": plan.baseline.key.issuer,
        "card_id": plan.card_id,
        "question": entry["question"],
        "mechanism": snapshot["mechanism"],
        "status": snapshot["status"],
        "label": snapshot["label"],
        "recorded_at": max(at for at, _ in observations).isoformat(),
        "purpose": plan.purpose,
        "checks": checks,
    }


def lessons(db, rid, rev, cutoff, *, replay=False):
    """Return observed plans in append order without reading another revision or opening a transaction."""
    if cutoff.utcoffset() is None:
        raise EarningsError("歷史查證截點須包含時區")
    rows = db.execute(
        "SELECT action_key, kind, recorded_at, CAST(payload AS BLOB) FROM earnings_log "
        "WHERE report_id=? AND revision=? AND kind IN ('v25_plan','v25_update') ORDER BY rowid",
        (rid, rev),
    )
    plans = {}
    for key, kind, recorded_at, raw in rows:
        # Compare exact instants, including offsets and microseconds, before JSON decoding.
        at = _visible_time(recorded_at, cutoff)
        if at is None:
            continue
        if kind == "v25_plan":
            entry = json.loads(raw)
            if replay or entry["plan"].get("purpose") == "live":
                plans[key] = {
                    "plan": entry["plan"],
                    "question": entry["question"],
                    "frozen": entry["frozen"],
                    "observations": [],
                }
            continue
        plan_key = key.partition(":")[0]
        if plan_key not in plans:
            continue
        data = json.loads(raw)
        event = data["event"]
        citation = event.get("finding") or event["actual"]
        published = _visible_time(citation.get("published_at"), cutoff)
        obtained = _visible_time(citation.get("obtained_at"), cutoff)
        if data["id"] == plan_key and published and obtained and published <= obtained:
            plans[plan_key]["observations"].append((at, event))

    return [_lesson(key, entry) for key, entry in plans.items() if entry["observations"]]
