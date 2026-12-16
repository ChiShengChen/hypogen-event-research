"""Bind V26 requests to an existing report revision and preserve their complete audit trail."""

import json
from datetime import UTC, datetime
from typing import Annotated

from pydantic import Field

from . import causal_model, causal_session
from . import historical_estimates as direct
from . import historical_sec as sec
from .earnings import EarningsError
from .enrichment import digest
from .schema import Schema

Inputs = Annotated[direct.Direct | sec.FilingInput, Field(discriminator="kind")]


class Freeze(Schema):
    inputs: Inputs
    fingerprint: direct.Hash


def visible_input(req, cutoff):
    if req.kind == "direct":
        return req
    # A replay snapshot can include subsequent filings. Never retain or hash those rows as training data.
    book = req.snapshot
    quarters = sorted(
        (q for q in book.quarters if q.published <= min(cutoff, book.captured_at)), key=lambda q: q.end
    )
    if not quarters:
        raise EarningsError("原稿截點前沒有已取得的申報")
    return req.model_copy(update={"snapshot": book.model_copy(update={"quarters": quarters})})


def calculate(report, rid, rev, inputs):
    req = visible_input(inputs, datetime.fromisoformat(report["as_of"]))
    if req.kind == "sec":
        data = sec.preview(report, req)
    else:
        data = direct.estimate_direct(report, req)
    data.update(
        version=26,
        report_id=rid,
        revision=rev,
        as_of=report["as_of"],
        purpose=req.purpose,
        input_sha256=digest(req.model_dump(mode="json")),
    )
    data["fingerprint"] = digest(data)
    return data


def preview(store, rid, rev, inputs):
    data = calculate(store.revision(rid, rev), rid, rev, inputs)
    if data.get("plan"):
        causal_session.checked(store, rid, rev, causal_model.Plan.model_validate(data["plan"]))
    return data


def verify(store, rid, rev, key):
    """Reconstruct only the registration. Subsequent outcomes must be irrelevant even after period end."""
    report = store.revision(rid, rev)
    with store.connection() as db:
        row = db.execute(
            "SELECT payload FROM earnings_log WHERE report_id=? AND revision=? AND action_key=? "
            "AND kind IN ('v26_sec','v25_plan')",
            (rid, rev, key),
        ).fetchone()
    entry = json.loads(row[0]) if row else {}
    if "history" in entry:
        history = entry["history"]
        archived = dict(history["estimate"], plan=entry["plan"], forecast=entry["frozen"])
        req = direct.Direct.model_validate(history["inputs"])
    elif "estimate" in entry:
        archived = entry["estimate"]
        req = sec.FilingInput.model_validate(entry["inputs"])
    else:
        raise EarningsError("本版沒有這份 V26 封存")
    replay = calculate(report, rid, rev, req)
    return {
        "matches": archived == replay and replay["fingerprint"] == key,
        "registered": key,
        "recomputed": replay["fingerprint"],
    }


def register(store, rid, rev, body):
    result = preview(store, rid, rev, body.inputs)
    if result["fingerprint"] != body.fingerprint:
        raise EarningsError("歷史資料或估計與預覽不符，請重新試算")
    if result["gaps"] or not result["forecast"]:
        raise EarningsError("資料不足，無法封存完整損益試算")
    now = datetime.now(UTC)
    req = visible_input(body.inputs, datetime.fromisoformat(result["as_of"]))
    raw = req.model_dump(mode="json")
    if req.kind == "direct":
        # Insert the ordinary V25 plan and the history in a single transaction. Subsequent findings
        # go through V25's unchanged optimistic locking and independent mechanism/EPS scoring.
        plan = result.pop("plan")
        frozen = result.pop("forecast")
        payload = dict(
            plan=plan, question=result["question"], frozen=frozen, history=dict(estimate=result, inputs=raw)
        )
        store._earnings_action(rid, rev, "v25_plan", body.fingerprint, payload, now)
        return causal_session.record(store, rid, rev, body.fingerprint)
    if req.purpose == "live" and (not req.period_end or req.period_end <= now.date()):
        raise EarningsError("正式登記須指定尚未結束的季末")
    return store._earnings_action(
        rid, rev, "v26_sec", body.fingerprint, dict(estimate=result, inputs=raw), now
    )


def records(store, rid, rev):
    store.revision(rid, rev)
    with store.connection() as db:
        rows = db.execute(
            "SELECT action_key, kind, recorded_at, payload FROM earnings_log WHERE report_id=? AND revision=? "
            "AND kind IN ('v26_sec','v26_actual') ORDER BY rowid",
            (rid, rev),
        ).fetchall()
    result = {}
    for key, kind, at, payload in rows:
        if kind == "v26_sec":
            result[key] = dict(id=key, recorded_at=at, **json.loads(payload))
        else:
            result[key]["actual"] = json.loads(payload)
    return result


def settle(store, rid, rev, key, snapshot):
    entry = records(store, rid, rev).get(key)
    if not entry:
        raise EarningsError("本版沒有這份 V26 季報登記")
    result = sec.resolve(entry["estimate"], snapshot, datetime.fromisoformat(entry["recorded_at"]))
    if entry.get("actual"):
        if entry["actual"]["filing"] != result["filing"]:
            raise EarningsError("實績已鎖定，不能換成不同申報或數字")
        return entry["actual"]
    store._earnings_action(rid, rev, "v26_actual", key, result, datetime.now(UTC))
    return result
