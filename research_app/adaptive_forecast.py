"""V27 paid, revenue-first evidence acquisition. Free-form research runs independently."""

from decimal import Decimal as D

from . import active_forecast as active
from . import adaptive_routing as route
from . import economic_forecast as econ
from . import sequential_forecast as seq
from .earnings_baseline import fmt

NOTICE = (
    "V27 用已查數字加權費用彈性、直接延續與歷史幅度。異常僅提示需要查證，不能確認經營原因。"
    "每次計一個當季指標，首項營收也計費。US GAAP 單季合併，美元，固定股數，預設邊際稅率 21%。"
    "歷史誤差範圍沒有保證覆蓋率。"
)


def lower_gain(stats, contributions, available, scale, full):
    """Stress the *gain table*, holding the walk-forward fits and similarity weights fixed."""
    issuers = {r[0] for r in contributions}
    by_company = len(issuers) > 1
    groups = {}
    for idx, (issuer, tier, weight, delta, usable) in enumerate(contributions):
        key = issuer if by_company else idx
        totals = groups.setdefault(key, [tier, D(0), D(0), 0, 0])
        totals[1] += weight
        totals[2] += delta
        totals[3] += 1
        totals[4] += usable
    low = full
    for tier, weight, delta, count, hits in groups.values():
        if available - hits < 3:
            return None
        x, y, n = stats[tier]
        mu, _ = econ.posterior(stats | {tier: [x - weight, y - delta, n - count]})
        low = min(low, mu * scale)
    return low, {
        "unit": "company" if by_company else "pair",
        "deletions": len(groups),
        "full_gain_eps": fmt(full),
    }


def rank(replay, signals, actions, base, cost, *, stable=False):
    """Paired changes in forecast error. Unavailable follow-ups have zero benefit and still cost one."""
    levels = econ.LEVELS
    _, before = replay.simulate(signals)
    after = {k: replay.simulate([*signals, k])[1] for k in actions}
    stats = {k: {level: [D(0), D(0), 0] for level in levels} for k in actions}
    errors = {level: [] for level in levels}
    available = dict.fromkeys(actions, 0)
    contributions = {k: [] for k in actions}
    index = {id(s): i for i, s in enumerate(replay.rows)}
    for s, weight in seq.weights(replay.rows, signals):
        i = index[id(s)]
        if before[i] is None:
            continue
        tier = s.level(replay.issuer, replay.industry)
        errors[tier].append((before[i], weight))
        for k in actions:
            gain = D(0)
            if after[k][i] is not None:
                available[k] += 1
                gain = before[i] - after[k][i]
            bucket = stats[k][tier]
            bucket[0] += weight
            delta = weight * max(D("-.05"), min(D(".05"), gain))
            if stable:
                contributions[k].append((s.issuer, tier, weight, delta, after[k][i] is not None))
            bucket[1] += delta
            bucket[2] += 1
    ranking = []
    for k in actions:
        if available[k] < 3 and k != "revenue":
            continue
        gain, audit = econ.posterior(stats[k])
        gain *= econ.scale(base)
        extra = {}
        if stable:
            stress = lower_gain(stats[k], contributions[k], available[k], econ.scale(base), gain)
            if stress is None:
                continue
            gain, extra = stress
        ranking.append(
            {
                "driver": k,
                "label": seq.DRIVERS[k][1],
                "check": seq.DRIVERS[k][2],
                "support": available[k],
                "attempts": sum(x[2] for x in stats[k].values()),
                "gain_eps": fmt(gain),
                "cost_eps": fmt(cost),
                "net_eps": fmt(gain - cost),
                "levels": audit,
                **extra,
            }
        )
    ranking.sort(key=lambda x: D(x["net_eps"]), reverse=True)
    return ranking, errors


def acquire(req, base, prior_revenue, replay, beta, read, target, *, tax_anchor=True):
    """Only read() can see current-quarter values. Never infer an unpurchased driver from its answer."""
    cost, band = req.cost_eps, req.material_eps
    stable = req.followup == "stable"
    changes, observed, steps = {}, {}, []
    proposals = []
    inputs = active.baseline(base)
    first, _ = rank(replay, {}, ["revenue"], base, cost)
    ranking = first
    bounds = routing = None
    decision = "defer"
    while True:
        if len(observed) == len(seq.DRIVERS):
            reason = "complete"
        elif len(steps) >= req.budget:
            reason = "budget"
        elif decision != "defer":
            reason = "stable"
        elif not ranking:
            reason = "history"
        elif steps and D(ranking[0]["net_eps"]) <= 0:
            reason = "cost"
        else:
            reason = None
        if reason:
            break
        chosen = ranking[0]
        k = chosen["driver"]
        before = seq.eps(inputs)
        delta, value = read(k)
        result = None
        if delta is not None:
            result = replay.predict(base, prior_revenue, changes | {k: delta}, beta)
        if result:
            changes[k] = delta
            inputs = result["inputs"]
            routing = route.audit(result)
        else:
            value = dict(value, failure="無可比數字" if delta is None else "外推超出可用範圍")
        proposals.append(inputs)
        observed[k] = value
        after = seq.eps(inputs)
        selected = ranking
        remaining = [a for a in seq.DRIVERS if a not in observed]
        if stable and not tax_anchor and "tax_rate" in remaining:
            remaining.remove("tax_rate")
        ranking, errors = rank(
            replay, seq.scaled(changes, prior_revenue), remaining, base, cost, stable=stable
        )
        bounds = econ.interval(errors, base, after) if changes else None
        decision = econ.verdict(bounds, target, band)
        steps.append(
            {
                "number": len(steps) + 1,
                "driver": k,
                "label": chosen["label"],
                "question": chosen["check"],
                "value": value,
                "applied": result is not None,
                "ranking": selected,
                "routing": routing,
                "interval": bounds,
                "before": fmt(before),
                "after": fmt(after),
                "delta": fmt(after - before),
                "verdict": decision,
            }
        )
    audit = {
        "steps": steps,
        "queries": len(steps),
        "observed": observed,
        "applied": list(changes),
        "stop_code": reason,
        "stop": econ.REASONS[reason],
        "remaining_ranking": ranking,
        "ranking": first,
        "total_cost_eps": fmt(len(steps) * cost),
        "target_eps": fmt(target),
        "band_eps": fmt(band),
        "budget": req.budget,
        "cost_eps": fmt(cost),
        "verdict": decision,
        "interval": bounds,
        "point_verdict": seq.direction(seq.eps(inputs), target, band) if changes else None,
        "deferred_reason": None
        if decision != "defer"
        else "未取得可用數字"
        if not changes
        else "歷史配對不足四組"
        if not bounds
        else "誤差範圍跨越判斷門檻",
        "routing": routing,
        **({"followup": "stable", "tax_anchor": tax_anchor} if stable else {}),
    }
    if req.adoption != "full":
        from .evidence_update import apply

        return apply(req.adoption, replay, base, prior_revenue, changes, proposals, audit)
    return inputs, audit


def resolve_nodes(forecast, residuals):
    """Settle only the purchased, identifiable events. Never use EPS as evidence for a mechanism."""
    nodes = (forecast.get("routing") or {}).get("nodes", {})
    states = {}
    scores = {}
    for key, parents in route.sec.PARENTS.items():
        if key not in nodes:
            continue
        x = nodes[key]["direction"]
        y = D(residuals[key]["vs_baseline"])
        states[key] = x * y > 0 if x else None
        probability = nodes[key]["probability"]
        eligible = states[key] is not None and all(states.get(p) is True for p in parents)
        brier = None
        if eligible and probability is not None:
            brier = fmt((D(probability) - int(states[key])) ** 2)
        scores[key] = {"continued": states[key], "eligible": eligible, "brier": brier}
    return scores
