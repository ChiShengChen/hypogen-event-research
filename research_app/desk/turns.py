"""Independent EPS crossing review. Pure inference, frozen coefficients, no data service."""

import math
from statistics import median

VERSION = "7.0-research"
START = "2026Q2"


def inputs(q, v4, v6, scale, screen, sales):
    prev = round(q[-1].eps, 2)
    if prev == 0:
        return None
    sign = 1 if prev < 0 else -1
    normal = max(0.1, median(abs(x.eps) for x in q))

    def bound(x):
        return max(-5.0, min(5.0, x))

    def pp(x):
        return bound(x * 100 / scale / 5)

    gm = [x.gross_m / x.revenue_m for x in q]
    below = [(x.net_m - x.operating_m) / x.revenue_m for x in q]
    operating = [x.operating_m / x.revenue_m for x in q]
    return {
        "profit": float(sign > 0),
        "persistence": sum(x.eps * sign > 0 for x in q[:-1]) / 3,
        "last_size": bound(abs(prev) / normal),
        "eps_trend": bound(sign * (prev - q[-2].eps) / normal),
        "margin4": sign * pp(v4),
        "margin6": sign * pp(v6),
        "relative_eps": bound(sign * v6 / normal),
        "prior_op": bound(sign * 20 * operating[-1]),
        "cost_change": bound(sign * 20 * (gm[-1] - gm[-2])),
        "cost_range": bound(20 * (max(gm) - min(gm))),
        "below_change": bound(sign * 20 * (below[-1] - below[-2])),
        "nonop": bound(sign * 20 * (below[-1] - median(below))),
        "sales": bound(sign * sales[0] * 4),
        "yoy": bound(sign * sum(sales[1:]) * 2),
        "signal": float(screen in ("to_loss", "to_profit")),
        "abstain": float(screen is None),
    }


def probability(x, model):
    terms = {k: (x[k] - model["center"][k]) * v for k, v in model["slopes"].items()}
    value = model["intercept"] + sum(terms.values())
    return 1 / (1 + math.exp(-max(-40, min(40, value)))), terms


def review(data, r):
    from .turn_weights import WEIGHTS

    p = data.packet
    shadow = r["v6_shadow"]
    base = {
        "version": VERSION,
        "training_end": WEIGHTS["through"],
        "status": "unavailable",
    }
    if round(p.quarters[-1].eps, 2) == 0:
        return base | {"status": "zero"}
    if shadow["reason"]:
        return base | {"status": shadow["reason"]}
    if r["period"] < START:
        return base | {"status": "before_holdout"}
    if data.evidence or p.sales.brief.event.guide or p.eps_basis == "diluted":
        return base | {"status": "extra_evidence"}
    q = p.quarters[-4:]
    f = r["v3"]
    m = p.sales.brief.past
    sales = [math.log(f["revenue_m"] / q[-1].revenue_m)] + [
        math.log(o.sales_m / m[j - 12])
        for j, o in enumerate(sorted(p.sales.observations, key=lambda a: a.month))
    ]
    scale = f["revenue_m"] / r["shares_m"]
    x = inputs(q, f["eps"], shadow["eps"], scale, r["screen"]["call"], sales)
    prob, parts = probability(x, WEIGHTS)
    return base | dict(
        status="research",
        direction="to_profit" if x["profit"] else "to_loss",
        score=prob,
        gap_pp=100 * shadow["eps"] / scale,
        terms=[list(t) for t in sorted(parts.items(), key=lambda v: -abs(v[1]))[:3]],
    )


def queue(reports, rate=0.2):
    """One workspace, one quarter and one row per issuer. No actuals or write access."""
    if not 0 < rate <= 1:
        raise ValueError("invalid capacity")
    if len({r["period"] for r in reports}) > 1 or len(
        {r["code"] for r in reports}
    ) != len(reports):
        raise ValueError("require distinct issuers and one quarter")
    pool = [r for r in reports if r["turn_v7"]["status"] == "research"]
    pool.sort(key=lambda r: (-r["turn_v7"]["score"], r["code"]))
    return [r["code"] for r in pool[: math.ceil(rate * len(pool))]]
