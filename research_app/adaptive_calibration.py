"""Point-in-time diagnostics for the observable answers to registered Unified checks."""

import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from math import fsum, log

from . import contrast, contrast_session, unified_pool, unified_session
from .enrichment import digest
from .world_history import _visible_time
from .world_links import name_key
from .world_memory import UNKNOWN

BINS = 5
MIN_ISSUERS = 3
PRIOR_WEIGHT = 5
UNKNOWN_KEYS = {contrast._key(x) for x in UNKNOWN}
NOTICE = (
    "只計本報告截點前其他公司正式登記、已有回報的查核。方向是可判定時支持指定側的機率，"
    "無結論只計入可判定率。來源和數值由填報者提供，無法藉此確認來源可靠度或機制真偽。"
    "樣本受選題與回報影響，分數僅供診斷，未改動登記或決策。"
)


@dataclass(frozen=True)
class _Case:
    issuer: str
    source: str
    metric: tuple
    route: str
    asked: datetime
    settled: datetime
    support: float
    availability: float
    outcome: str


def _cases(report, issuer, stored, pools, session, cutoff):
    registered, config, checks = session
    if not checks or config["purpose"] != "live":
        return
    pool = pools.get(config["pool_key"])
    if not pool or not stored <= pool["recorded_at"] <= registered < cutoff:
        return
    plans = unified_session._plans(report, pool, config, registered)
    routes = {q["id"]: q["route"] for q in pool["candidates"]}
    settings = {s.id: s for s in unified_session.Start.model_validate(config).settings}
    # Replay exactly the production policy on the validated prefix. A live check
    # pending at expiry retains its next_id, whereas a deadline stop clears it.
    prefix = {"config": config, "checks": []}
    state = unified_session._evaluate(prefix)["state"]
    asked = registered
    for version, (settled, check) in enumerate(checks):
        step = unified_session.Check.model_validate(
            {k: check[k] for k in ("version", "id", "observation")}
        )
        q = step.id
        if (
            step.version != version
            or q != state["next_id"]
            or not asked < settled < cutoff
        ):
            break
        setting = settings[q]
        obs = step.observation
        decision, _, _ = contrast_session.decide(plans[q], obs, registered, settled)
        outcome = "unknown"
        if decision in ("upper", "lower"):
            outcome = "support" if decision == setting.side else "contradict"
        if (decision, outcome, setting.side) != (
            check["decision"],
            check["outcome"],
            check["side"],
        ):
            break
        # Later choices were made only after the previous answer was recorded.
        if obs.obtained_at <= asked or (obs.published_at and obs.published_at <= asked):
            break
        p = state["posterior"][q]
        r = setting.reliability
        prefix["checks"].append(dict(check, recorded_at=settled.isoformat()))
        state = unified_session._evaluate(prefix)["state"]
        route = routes[q]
        if route == "compiler" and pool.get("origin") == "manual":
            route = "compiler_manual"
        if route in unified_pool.ROUTES or route in {
            "repair",
            "challenge",
            "rethink",
            "focus",
            "settlement",
            "compiler",
            "compiler_manual",
        }:
            yield _Case(
                issuer,
                name_key(obs.source),
                (issuer, config["period_end"], unified_pool.unique_metric(obs.metric)),
                route,
                asked,
                settled,
                p * r + (1 - p) * (1 - r),
                setting.availability,
                outcome,
            )
        asked = settled


def _history(db, rid, target, cutoff):
    if not target or target in UNKNOWN_KEYS:
        return
    revisions = db.execute(
        """SELECT report_id, revision, report, recorded_at
           FROM revisions JOIN world_clock USING(report_id, revision)
           WHERE report_id <> ? AND (report_id, revision) IN
           (SELECT report_id, revision FROM earnings_log WHERE kind='ue_step')
           ORDER BY report_id, revision""",
        (rid,),
    )
    for other, revision, raw, stamp in revisions:
        stored = _visible_time(stamp, cutoff)
        if not stored or stored >= cutoff:
            continue
        report = json.loads(raw)
        issuer = contrast._key(report["target"])
        if (
            not issuer
            or issuer == target
            or issuer in UNKNOWN_KEYS
            or not _visible_time(report["as_of"], stored)
            or (report.get("world_memory") or {}).get("mode") == "replay"
        ):
            continue
        rows = db.execute(
            """SELECT kind, action_key, recorded_at, CAST(payload AS BLOB) FROM earnings_log
               WHERE report_id=? AND revision=? AND kind IN ('ue_pool','ue_plan','ue_step')
               ORDER BY rowid""",
            (other, revision),
        )
        pools, sessions = {}, {}
        for kind, key, stamp, raw in rows:
            at = _visible_time(stamp, cutoff)
            if not at or at >= cutoff:
                continue
            try:
                item = json.loads(raw)
            except ValueError:
                continue
            if not isinstance(item, dict):
                continue
            if kind != unified_session.STEP and key != digest(
                [kind, other, revision, item]
            ):
                continue
            if kind == unified_session.POOL:
                pools[key] = dict(item, recorded_at=at)
            elif kind == unified_session.PLAN:
                sessions[key] = (at, item, [])
            else:
                plan = item.get("session_key")
                if (
                    isinstance(plan, str)
                    and plan in sessions
                    and key == digest([plan, item.get("version")])
                ):
                    sessions[plan][-1].append((at, item))
        for session in sessions.values():
            try:
                yield from _cases(report, issuer, stored, pools, session, cutoff)
            except (KeyError, ValueError, TypeError):
                # Never fill gaps or carry an invalid update into subsequent forecasts.
                continue


def _bin(p):
    return min(BINS - 1, int(BINS * p))


def _scores(pairs):
    if not pairs:
        return {"brier": None, "log_loss": None, "ece": None}
    n = len(pairs)
    errors = defaultdict(list)
    for p, y in pairs:
        errors[_bin(p)].append(p - y)
    return {
        "brier": fsum((p - y) ** 2 for p, y in pairs) / n,
        "log_loss": -fsum(log(max(1e-15, p if y else 1 - p)) for p, y in pairs) / n,
        "ece": fsum(abs(fsum(v)) for v in errors.values()) / n,
    }


def _temporal(data):
    """Walk forward by selection time. Each prior issuer contributes one mean per bin."""
    pending = sorted(data, key=lambda x: x[0].settled, reverse=True)
    history = defaultdict(dict)
    raw, fitted, held_out = [], [], set()
    for case, p, y in sorted(data, key=lambda x: x[0].asked):
        while pending and pending[-1][0].settled < case.asked:
            old, forecast, result = pending.pop()
            row = history[_bin(forecast)].setdefault(old.issuer, [0, 0])
            row[0] += result
            row[1] += 1
        rates = [s / n for k, (s, n) in history[_bin(p)].items() if k != case.issuer]
        if len(rates) < MIN_ISSUERS:
            continue
        adjusted = (PRIOR_WEIGHT * p + fsum(rates)) / (PRIOR_WEIGHT + len(rates))
        held_out.add(case.issuer)
        raw.append((p, y))
        fitted.append((adjusted, y))
    return {
        "n": len(raw),
        "issuers": len(held_out),
        "raw": _scores(raw),
        "fitted": _scores(fitted),
    }


def _report(rows):
    direction = [
        (c, c.support, int(c.outcome == "support"))
        for c in rows
        if c.outcome != "unknown"
    ]
    availability = [(c, c.availability, int(c.outcome != "unknown")) for c in rows]
    result = {}
    for prefix, data in (("", direction), ("availability_", availability)):
        result[prefix + "n"] = len(data)
        result[prefix + "issuers"] = len({c.issuer for c, _, _ in data})
        for key, value in _scores([(p, y) for _, p, y in data]).items():
            result[prefix + key] = value
        result[prefix + "temporal"] = _temporal(data)
    return result


def summary(store, rid, rev):
    """Read only previously recorded observations. Return aggregate statistics only."""
    report = store.revision(rid, rev)
    with store.connection() as db:
        stamp = db.execute(
            "SELECT recorded_at FROM world_clock WHERE report_id=? AND revision=?",
            (rid, rev),
        ).fetchone()[0]
        cutoff = min(
            datetime.fromisoformat(report["as_of"]),
            datetime.fromisoformat(stamp),
            datetime.now(UTC),
        )
        cases = sorted(
            _history(db, rid, contrast._key(report["target"]), cutoff),
            key=lambda c: c.settled,
        )
    rows, sources, metrics = [], set(), set()
    groups = defaultdict(list)
    for case in cases:
        duplicate = case.source in sources or case.metric in metrics
        sources.add(case.source)
        metrics.add(case.metric)
        if not duplicate:
            rows.append(case)
            groups[case.route].append(case)
    result = _report(rows)
    supported = result["temporal"]["n"] > 0
    return dict(
        result,
        status="evaluated" if supported else "insufficient",
        notice=NOTICE
        if supported
        else "樣本不足以比較方向校準前後的樣本外分數。" + NOTICE,
        cutoff=cutoff.isoformat(),
        duplicates=len(cases) - len(rows),
        by_route={k: _report(v) for k, v in groups.items()},
    )
