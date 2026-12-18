"""P3 and P4 one-check register and immutable settlement, scoped to a report revision."""

import json
from datetime import UTC, datetime
from decimal import Decimal

from . import causal_graph, contrast
from .earnings import EarningsError
from .enrichment import digest

REGISTER = "p3_plan"
RESULT = "p3_resolve"


def _records(store, rid, rev):
    with store.connection() as db:
        rows = db.execute(
            "SELECT kind, action_key, recorded_at, payload FROM earnings_log "
            "WHERE report_id=? AND revision=? AND kind IN (?, ?) ORDER BY rowid",
            (rid, rev, REGISTER, RESULT),
        ).fetchall()
    items = {}
    for kind, key, at, raw in rows:
        data = {**json.loads(raw), "recorded_at": at}
        if kind == REGISTER:
            items[key] = {**data, "key": key, "result": None}
        else:
            items[key]["result"] = data
    return items


def view(store, rid, rev):
    report = store.revision(rid, rev)
    return {
        "notice": contrast.NOTICE,
        "event_body": contrast.event_body(report),
        "drafts": [contrast.generate(report, c) for c in causal_graph.cards(report)],
        "records": list(_records(store, rid, rev).values()),
    }


def _canonical(model):
    """Equivalent timestamps and decimal spellings must share a single ledger key."""
    data = model.model_dump(mode="json")
    # Retain P3 keys computed before the optional discovery field existed.
    if data.get("discovery") is None:
        data.pop("discovery", None)
    for name in type(model).model_fields:
        value = getattr(model, name)
        if isinstance(value, datetime):
            data[name] = value.astimezone(UTC).isoformat()
        elif isinstance(value, Decimal):
            data[name] = format(value.normalize(), "f") if value else "0"
    return data


def register(store, rid, rev, plan):
    report = store.revision(rid, rev)
    raw = _canonical(plan)
    plan = contrast.Plan.model_validate(raw)
    key = digest(["P3", rid, rev, raw])
    if saved := _records(store, rid, rev).get(key):
        return saved
    now = datetime.now(UTC)
    audit = contrast.preview(report, plan, now=now)
    if not audit["ready"]:
        raise EarningsError(" ".join(audit["gaps"]))
    question = (
        contrast.event_question(plan)
        if plan.discovery
        else contrast.original(report, plan)["question"]
    )
    payload = {
        "question": question,
        "plan": raw,
        **contrast.rules(plan),
        "availability": audit["availability"],
    }
    store._earnings_action(rid, rev, REGISTER, key, payload, now)
    return _records(store, rid, rev)[key]


def decide(plan, observation, cutoff, now):
    if any(
        getattr(plan, name) != getattr(observation, name)
        for name in ("scope", "period", "metric", "unit")
    ):
        raise EarningsError("範圍、期間、指標與單位須完全符合登記。")
    if not cutoff < observation.obtained_at <= now or (
        observation.published_at is not None
        and not cutoff < observation.published_at <= observation.obtained_at
    ):
        raise EarningsError("須為登記截點之後的新資料，公開與取得時間不得晚於現在。")
    if observation.status == "missing":
        if observation.obtained_at < plan.deadline:
            raise EarningsError("查核期限未到，仍可等待後續揭露。")
        return "missing", "未取得", "已用掉本次查核。缺少揭露不構成反證。"
    if (
        plan.period_end
        and observation.published_at.astimezone(UTC).date() < plan.period_end
    ):
        raise EarningsError("公開時間早於登記期末，不能以期中資料代替全期觀測。")
    if observation.obtained_at > plan.deadline or (
        plan.purpose == "live" and now > plan.deadline
    ):
        return "inconclusive", "逾期", "保留事後資料，不用於期限內的判斷。"
    side = contrast.classify(plan, observation.value, observation.error)
    if side == "inconclusive":
        return side, "無法區分", "觀測或誤差範圍觸及門檻或未決區，沒有排除任何解釋。"
    other = "lower" if side == "upper" else "upper"
    excluded = getattr(plan, other + "_mechanism")
    retained = getattr(plan, side + "_mechanism")
    label = "排除低側預期" if side == "upper" else "排除高側預期"
    explanation = (
        f"在「{plan.assumption}」成立時，觀測與「{excluded}」的預期不符。"
        f"「{retained}」仍可能成立。仍須防範「{plan.confounder}」，不能據此確證原因。"
    )
    return side, label, explanation


def resolve(store, rid, rev, key, observation):
    report = store.revision(rid, rev)
    saved = _records(store, rid, rev).get(key)
    if not saved:
        raise EarningsError("找不到此報告版本的單項查證登記。")
    raw = _canonical(observation)
    if saved["result"]:
        if saved["result"]["observation"] == raw:
            return saved
        raise EarningsError("此登記已使用唯一一次查證，不能更換結果。")
    plan = contrast.Plan.model_validate(saved["plan"])
    cutoff = datetime.fromisoformat(
        saved["recorded_at"] if plan.purpose == "live" else report["as_of"]
    )
    now = datetime.now(UTC)
    side, label, explanation = decide(plan, observation, cutoff, now)
    payload = {
        "decision": side,
        "label": label,
        "explanation": explanation,
        "observation": raw,
    }
    # The (report,revision,kind,key) primary key rejects concurrent conflicting closes.
    store._earnings_action(rid, rev, RESULT, key, payload, now)
    return _records(store, rid, rev)[key]
