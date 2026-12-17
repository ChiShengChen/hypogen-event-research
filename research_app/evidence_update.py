"""V27.5. Evaluate how far a paid observation should move an existing forecast."""

from decimal import Decimal as D

from . import adaptive_routing as route
from . import economic_forecast as econ
from . import sequential_forecast as seq
from .earnings_baseline import fmt

NOTICE = (
    " 取數順序沿用 V27 全額試算。採信比例只控制新增資料對 EPS 的影響，不代表假說機率。"
    "部分採信時取查前與全額試算的歷史範圍聯集外界，作為方向壓力測試。"
)


def combine(before, proposal, fraction):
    """Mix statement dollars. Preserve both gross profit and net, including when tax changes."""
    if not 0 <= fraction <= 1 or before["diluted_shares"] != proposal["diluted_shares"]:
        raise ValueError("Incompatible statement mixture")
    if fraction == 0 or fraction == 1:
        return (before if not fraction else proposal).copy()

    def average(f):
        return (1 - fraction) * f(before) + fraction * f(proposal)

    shares = before["diluted_shares"]
    revenue = average(lambda x: x["revenue"])
    gross = average(lambda x: x["gross_margin"] * x["revenue"])
    expense = average(lambda x: x["opex"])
    tax = average(lambda x: x["tax_rate"])
    net = average(route.eps) * shares
    return {
        "revenue": revenue,
        "gross_margin": gross / revenue,
        "opex": expense,
        "tax_rate": tax,
        "diluted_shares": shares,
        "other_after_tax": net - (gross - expense) * (1 - tax),
    }


def fraction(samples, adjustment, scale):
    """Fit bounded oracle fractions. Limit leverage in units of base sales per share."""
    if len(samples) < 3 or not adjustment:
        return D(0), {"n": len(samples), "reason": "no_change" if not adjustment else "history"}
    total = sum(w for _, _, w in samples)
    raw = sum(w * z for _, z, w in samples) / (4 + total)
    left = D(0)
    for move, _, w in sorted(samples):
        left += w
        if left >= D(".75") * total:
            break
    cap = move * scale
    used = min(raw, cap / abs(adjustment))
    return used, {
        "n": len(samples),
        "raw": fmt(raw),
        "cap_eps": fmt(cap),
        "reason": "limited" if used < raw else "weighted",
    }


def evidence(rows, earlier, proposed, signals):
    """One pair contributes once. Avoid fitting on a rounded, numerically zero increment."""
    pairs = []
    indexes = {id(r): i for i, r in enumerate(rows)}
    for row, weight in seq.weights(rows, signals):
        i = indexes[id(row)]
        if earlier[i] is None or proposed[i] is None:
            continue
        delta = proposed[i] - earlier[i]
        if not delta:
            continue
        residual = row.season.target.eps - earlier[i]
        z = min(D(1), max(D(0), residual / delta))
        pairs.append((abs(delta) / econ.scale(row.season.base), z, weight))
    return pairs


def historical_prefix(replay, keys):
    """Recreate the accepted estimate for each historical prefix without any later label."""
    previous = replay.predictions(keys[:1])
    for depth in range(2, len(keys) + 1):
        next_keys = keys[:depth]
        proposed = replay.predictions(next_keys)
        accepted = []
        for i, row in enumerate(replay.rows):
            if previous[i] is None or proposed[i] is None:
                accepted.append(None)
                continue
            idx = [j for j, s in enumerate(replay.rows) if s.season.target.filed < row.event.filed]
            pairs = evidence(
                [replay.rows[j] for j in idx],
                [previous[j] for j in idx],
                [proposed[j] for j in idx],
                {k: row.scales[k] for k in next_keys},
            )
            delta = proposed[i] - previous[i]
            alpha, _ = fraction(pairs, delta, econ.scale(row.season.base))
            accepted.append(D(fmt(previous[i] + alpha * delta)))
        previous = accepted
    return previous


def probabilities(replay, signals, nodes):
    """Condition on exactly the purchased prefix. Refresh every eligible node from scratch."""
    weighted = [(replay.observations[id(s)], w) for s, w in seq.weights(replay.rows, signals)]
    for key, node in nodes.items():
        if node.get("probability") is None:
            continue
        local, peer = [], []
        for obs, w in weighted:
            if obs.eligible(key):
                values = local if obs.sample.issuer == replay.issuer else peer
                values.append((int(obs.continued[key]), w))
        node["static_probability"] = node["probability"]
        node["comparable"] = len(local) + len(peer)
        if node["comparable"] < 3:
            continue

        def rates(data):
            return sum((y * w for y, w in data), D(0)), sum((w for _, w in data), D(0))

        k, n = rates(local)
        a, b = rates(peer)
        p = (k + 4 * (1 + a) / (2 + b)) / (n + 4) if peer else (1 + k) / (2 + n)
        node["probability"] = fmt(p)


def envelope(earlier, proposed, alpha):
    if alpha == 1:
        return proposed
    if not alpha:
        return earlier
    if not earlier or not proposed:
        return None
    return {
        "low": fmt(min(D(earlier["low"]), D(proposed["low"]))),
        "high": fmt(max(D(earlier["high"]), D(proposed["high"]))),
        "support": min(earlier["support"], proposed["support"]),
        "kind": "stress",
    }


def apply(mode, replay, base, prior_revenue, changes, proposals, audit):
    """The V27 selector has already finished. No event reader or outcome is passed here."""
    from .active_forecast import baseline

    inputs = baseline(base)
    bounds = routing = None
    paid = {}
    target, band = D(audit["target_eps"]), D(audit["band_eps"])
    audit.update(adoption=mode, selection_verdict=audit["verdict"])
    for step, candidate in zip(audit["steps"], proposals, strict=True):
        prior = seq.eps(inputs)
        raw = D(step["after"])
        alpha, details = D(0), {"reason": "unavailable"}
        if step["applied"]:
            k = step["driver"]
            paid[k] = changes[k]
            signals = seq.scaled(paid, prior_revenue)
            routing = step["routing"]
            probabilities(replay, signals, routing["nodes"])
            if len(paid) == 1:
                alpha, details = D(1), {"reason": "anchor"}
            elif mode == "half":
                alpha, details = D(".5"), {"reason": "half"}
            else:
                previous = historical_prefix(replay, list(paid)[:-1])
                pairs = evidence(replay.rows, previous, replay.predictions(paid), signals)
                alpha, details = fraction(pairs, raw - prior, econ.scale(base))
            inputs = combine(inputs, candidate, alpha)
            bounds = envelope(bounds, step["interval"], alpha)
        point = seq.eps(inputs)
        step.update(
            before=fmt(prior),
            after=fmt(point),
            delta=fmt(point - prior),
            interval=bounds,
            verdict=econ.verdict(bounds, target, band),
            routing=routing,
            update=dict(**details, full_eps=fmt(raw), alpha=fmt(alpha), remaining_eps=fmt(raw - point)),
        )
    verdict = econ.verdict(bounds, target, band)
    audit.update(
        routing=routing,
        interval=bounds,
        verdict=verdict,
        point_verdict=seq.direction(seq.eps(inputs), target, band) if paid else None,
        deferred_reason=None
        if verdict != "defer"
        else "查證後的方向範圍仍跨過判斷門檻"
        if bounds
        else "可用數字或歷史配對不足",
    )
    return inputs, audit
