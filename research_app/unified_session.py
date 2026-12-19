"""Bind event-only proposals to the joint optimizer and settle immutable checks."""

import json
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import AwareDatetime, Field, StrictBool

from . import (
    adaptive_selection,
    contrast,
    contrast_session,
    economic_focus,
    joint,
    mechanism_compiler,
    settlement,
    unified_pool,
)
from .earnings import EarningsError
from .enrichment import digest
from .schema import Schema

NOTICE = (
    "匿名建議只評選題。聯合決策以你確認的方向、先驗、可判定率、可靠度與成本試算，"
    "未經校準，不能證實原因。各主張等值、共用事件來源。無結論仍計成本。"
    "登記後每次只收目前指定的一項，查核截止後不再開新題。"
)
POOL, PLAN, STEP = "ue_pool", "ue_plan", "ue_step"


class Stale(EarningsError):
    pass


class Setting(Schema):
    id: joint.Id
    side: Literal["upper", "lower"]
    prior: float = Field(strict=True, ge=0.001, le=0.999)
    reliability: float = Field(strict=True, ge=0.5, le=0.999)
    availability: float = Field(strict=True, ge=0, lt=1)
    cost: joint.Price


class Start(Schema):
    pool_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    scope: contrast.Long
    period: contrast.Long
    purpose: Literal["historical_replay", "live"]
    period_end: date | None = None
    deadline: AwareDatetime
    confirmed: StrictBool
    settings: list[Setting] = Field(min_length=1, max_length=4)
    budget: joint.Price
    depth: int = Field(strict=True, ge=1, le=2)
    size: int = Field(strict=True, ge=1, le=3)
    edges: list[joint.Influence] = Field(default_factory=list, max_length=6)


class Check(Schema):
    version: int = Field(strict=True, ge=0)
    id: joint.Id
    observation: contrast.Observation


def _load(store, rid, rev):
    pools, sessions = {}, {}
    with store.connection() as db:
        rows = db.execute(
            "SELECT kind,action_key,recorded_at,payload FROM earnings_log "
            "WHERE report_id=? AND revision=? AND kind IN (?,?,?) ORDER BY rowid",
            (rid, rev, POOL, PLAN, STEP),
        ).fetchall()
    for kind, key, at, raw in rows:
        data = json.loads(raw)
        if kind == POOL:
            pools[key] = dict(data, key=key, recorded_at=at)
        elif kind == PLAN:
            sessions[key] = {
                "key": key,
                "recorded_at": at,
                "config": data,
                "checks": [],
            }
        else:
            sessions[data.pop("session_key")]["checks"].append(
                dict(data, recorded_at=at)
            )
    return pools, sessions


def generate(store, rid, rev, adapter, body):
    generator = {
        mechanism_compiler.Generate: mechanism_compiler,
        mechanism_compiler.Program: mechanism_compiler,
        settlement.Generate: settlement,
        economic_focus.Generate: economic_focus,
        adaptive_selection.Generate: adaptive_selection,
        unified_pool.Generate: unified_pool,
    }[type(body)]
    pool = generator.generate(store.revision(rid, rev), adapter, body)
    key = digest([POOL, rid, rev, pool])
    result = store._earnings_action(rid, rev, POOL, key, pool, datetime.now(UTC))
    return dict(pool, key=key, recorded_at=result["recorded_at"])


def compute_program(store, rid, rev, sheet):
    report = store.revision(rid, rev)
    pools, _ = _load(store, rid, rev)
    pool = pools.get(sheet.pool_key)
    return mechanism_compiler.compute(report, pool, sheet)


def _plans(report, pool, config, now):
    if (
        not pool
        or not pool["ready"]
        or pool["event_sha256"] != digest(contrast.event_card(report))
    ):
        raise EarningsError("請選擇此報告版本內可比較的候選池。")
    selected = {q["id"] for q in config["settings"]}
    if now is not None and pool.get("mode") == "settlement":
        settlement.verify(report, pool)
    if now is not None and pool.get("mode") == "compiler":
        mechanism_compiler.verify(report, pool)
    if len(selected) < 2 and pool.get("mode") not in (
        "adaptive",
        "focus",
        "settlement",
        "compiler",
    ):
        raise EarningsError("多路比較須啟用至少兩項不同指標。")
    plans = {}
    shared = {
        k: config[k]
        for k in ("scope", "period", "deadline", "period_end", "confirmed", "purpose")
    }
    for card in pool["candidates"]:
        if card["id"] in selected:
            plan = contrast.Plan.model_validate(
                {**card["plan"], **shared, "direct": True}
            )
            # Only registration is time-sensitive. Replaying an existing plan cannot re-open it.
            if now is not None:
                audit = contrast.preview(
                    report,
                    plan,
                    now=now,
                    quantity_evidence=(
                        card.get("quantity_evidence", [])
                        if pool.get("focus", {}).get("verify_quantities")
                        else None
                    ),
                )
                if not audit["ready"]:
                    raise EarningsError(" ".join(audit["gaps"]))
            plans[card["id"]] = plan
    if set(plans) != selected:
        raise EarningsError("啟用的指標必須來自指定候選池。")
    return plans


def _sensitivity(state, plan, cards, obs):
    """Replay this history under weaker assumptions. Never modify the registered policy."""
    if state["reason"] in ("deadline", "settlement_only"):
        return []
    alternatives = []
    for name in ("no_signal", "rare_answers"):
        instruments = [
            q.model_copy(
                update={"reliability": 0.5}
                if name == "no_signal"
                else {"availability": q.availability / 4}
            )
            for q in plan.instruments
        ]
        weaker = plan.model_copy(update={"instruments": instruments})
        counter = joint.Optimizer(weaker, cards).state(obs)
        alternatives.append(
            {
                "assumption": name,
                "next_id": counter["next_id"],
                "selected_ids": counter["stop"]["selected_ids"],
                "net": counter["value"] - counter["stop"]["utility"],
            }
        )
    return alternatives


def _ties(state):
    winner = next((q for q in state["questions"] if q["id"] == state["next_id"]), None)
    if not winner:
        return []
    ids = [
        q["id"]
        for q in state["questions"]
        if q["affordable"]
        and q["net"] > joint.EPS
        and all(abs(q[k] - winner[k]) <= joint.EPS for k in ("net", "one_step_net"))
    ]
    return ids if len(ids) > 1 else []


def _evaluate(session):
    config = session["config"]
    cards = []
    instruments = []
    for item in config["settings"]:
        spec = dict(item)
        spec.pop("side")
        instruments.append(joint.Instrument(**spec))
        cards.append(
            {
                "id": item["id"],
                "quality": 1.0,
                "stance": "event",
                "evidence_ids": [config["pool_key"]],
            }
        )
    plan = joint.Plan(
        instruments=instruments,
        edges=config["edges"],
        depth=config["depth"],
        budget=config["budget"],
        size=config["size"],
    )
    obs = []
    for c in session["checks"]:
        source = " ".join(c["observation"]["source"].split()).casefold()
        if len(source) > 500:
            source = digest(source)
        obs.append(
            joint.Observation(
                id=c["id"], outcome=c["outcome"], source=source, note=c["label"]
            )
        )
    state = joint.Optimizer(plan, cards).state(obs)
    end = datetime.fromisoformat(config["deadline"])
    if obs:
        latest = session["checks"][-1]
        expired = datetime.fromisoformat(latest["observation"]["obtained_at"]) >= end
        if config["purpose"] == "live":
            expired |= datetime.fromisoformat(latest["recorded_at"]) >= end
        if expired:
            state.update(
                action="stop",
                reason="deadline",
                next_id=None,
                value=state["stop"]["utility"],
                questions=[],
            )
    # A pending live check can still close as unknown. Do not advertise further gain.
    if config["purpose"] == "live" and datetime.now(UTC) > end and state["next_id"]:
        state.update(
            action="settle",
            reason="settlement_only",
            questions=[],
            value=state["stop"]["utility"],
        )
    state["tied_ids"] = _ties(state)
    state["sensitivity"] = _sensitivity(state, plan, cards, obs)
    return dict(session, version=len(obs), state=state)


def _render(session):
    try:
        return _evaluate(session)
    except ValueError as exc:
        raise EarningsError(str(exc)) from exc


def view(store, rid, rev):
    report = store.revision(rid, rev)
    pools, sessions = _load(store, rid, rev)
    local = settlement.generate(report)
    hint = {}
    if local["ready"]:
        spec = local["settlement"]
        hint["settlement_hint"] = {k: spec[k] for k in ("title", "risk")}
    return {
        **hint,
        "notice": NOTICE,
        "event_body": contrast.event_body(report),
        "pools": list(pools.values()),
        "sessions": [_render(row) for row in sessions.values()],
    }


def start(store, rid, rev, body, *, preview=False):
    report = store.revision(rid, rev)
    config = contrast_session._canonical(body)
    config["settings"].sort(key=lambda x: x["id"])
    config["edges"].sort(key=lambda x: (x["parent"], x["child"]))
    key = digest([PLAN, rid, rev, config])
    pools, sessions = _load(store, rid, rev)
    if key in sessions:
        return _render(sessions[key])
    now = datetime.now(UTC)
    _plans(report, pools.get(body.pool_key), config, now)
    result = _render({"key": key, "recorded_at": None, "config": config, "checks": []})
    if preview:
        return result
    store._earnings_action(rid, rev, PLAN, key, config, now)
    return _render(_load(store, rid, rev)[1][key])


def observe(store, rid, rev, key, body):
    report = store.revision(rid, rev)
    pools, sessions = _load(store, rid, rev)
    if key not in sessions:
        raise EarningsError("找不到此報告版本的聯合登記。")
    current = _render(sessions[key])
    raw = contrast_session._canonical(body.observation)
    checks = current["checks"]
    if body.version < len(checks):
        saved = checks[body.version]
        if saved["id"] == body.id and saved["observation"] == raw:
            return current
        raise Stale("這一步已有不同紀錄。")
    pending = current["state"]["next_id"]
    if body.version != len(checks) or pending != body.id:
        raise Stale("請重新讀取目前步驟，只能回報指定且尚未完成的查核。")
    config = current["config"]
    plan = _plans(report, pools.get(config["pool_key"]), config, None)[body.id]
    side = next(x["side"] for x in config["settings"] if x["id"] == body.id)
    cutoff = datetime.fromisoformat(
        current["recorded_at"] if plan.purpose == "live" else report["as_of"]
    )
    if checks and body.observation.obtained_at < datetime.fromisoformat(
        checks[-1]["observation"]["obtained_at"]
    ):
        raise EarningsError("新觀測的取得時間不可早於前一步。")
    now = datetime.now(UTC)
    decision, label, explanation = contrast_session.decide(
        plan, body.observation, cutoff, now
    )
    outcome = "unknown"
    if decision in ("upper", "lower"):
        outcome = "support" if side == decision else "contradict"
    step = {
        "id": body.id,
        "version": body.version,
        "observation": raw,
        "side": side,
        "decision": decision,
        "outcome": outcome,
        "label": label,
        "explanation": explanation,
    }
    _render(dict(current, checks=[*checks, dict(step, recorded_at=now.isoformat())]))
    try:
        store._earnings_action(
            rid,
            rev,
            STEP,
            digest([key, body.version]),
            dict(step, session_key=key),
            now,
        )
    except EarningsError as exc:
        raise Stale("這一步已有不同紀錄。") from exc
    return _render(_load(store, rid, rev)[1][key])
