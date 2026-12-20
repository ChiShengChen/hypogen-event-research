"""Next-quarter operating hypotheses from the same point-in-time packet as V1.

No file access, label store, ticker lookup or calibration against the replay panel.
Ratios are dimensionless. Income is in TWD millions and rates are in percentage points.
"""

from itertools import pairwise
from math import exp, isclose, log, sqrt
from statistics import median

from . import analyst_numbers as v1
from .tw_earnings import sign


def transition(previous, current):
    """Only strict sign changes at reporting precision count. Zero is a third state."""
    if current is None:
        return None
    a, b = sign(round(previous, 2)), sign(round(current, 2))
    if a * b < 0:
        return "to_profit" if b > 0 else "to_loss"
    return "break_even" if b == 0 else "no_cross"


def _clip(x, limit):
    return min(limit, max(-limit, x))


def _cost(row):
    return row.revenue_m - row.gross_m


def _history(rows):
    """Separate sales and total cost dynamics. Avoid ratios on near-flat sales."""
    changes = [
        (log(b.revenue_m / a.revenue_m), log(_cost(b) / _cost(a)))
        for a, b in pairwise(rows)
        if min(_cost(a), _cost(b)) > 0
    ]
    slopes = [y / x for x, y in changes if abs(x) >= 0.02]
    # Typical cost sensitivity, bounded between fixed and proportional cost.
    elasticity = max(0.0, min(1.0, median(slopes))) if slopes else 0.5
    cost_moves = [abs(y) for _, y in changes]
    # An extrapolation guard, not an engineering capacity or a probability.
    limit = max(0.04, v1.quantile(cost_moves, 0.75)) if changes else 0.04
    spread = median(abs(y - x) for x, y in changes) if changes else 0.0
    return changes, {
        "transitions": len(changes),
        "elasticity": elasticity,
        "cost_log_limit": limit,
        "cost_share_noise": spread,
    }


def _operating(rows, sales, guide):
    """Forecast the income statement in levels, conditional on a revenue hypothesis."""
    previous = rows[-1]
    changes, model = _history(rows)
    x = log(sales / previous.revenue_m)
    old_cost = _cost(previous)
    if guide:
        gm = v1.band_value(guide.gross_pct, 0.5)
        method = "guidance"
    elif old_cost <= 0 or len(changes) < 2:
        gm = median(100 * r.gross_m / r.revenue_m for r in rows[-4:])
        method = "median_fallback"
    else:
        # A stable cost/sales ratio merits proportional costs. With a volatile
        # ratio, shrink toward a capped response to incremental sales instead.
        noise = model["cost_share_noise"]
        weight = noise**2 / (noise**2 + 0.025**2)
        response = _clip(model["elasticity"] * x, model["cost_log_limit"])
        y = (1 - weight) * x + weight * response
        gm = 100 * (1 - old_cost * exp(y) / sales)
        model.update(response_weight=weight, cost_log_change=y)
        method = "incremental_cost"
    # Expenses in levels can be sticky. Split the change between a trailing
    # level and a sales-linked component. Include other operating items.
    expenses = [r.gross_m - r.operating_m for r in rows[-3:]]
    run_rate = (expenses[-1] + median(expenses)) / 2
    expense_pct = 100 * run_rate * exp(0.25 * x) / sales
    if guide and guide.operating_pct:
        expense_pct = gm - v1.band_value(guide.operating_pct, 0.5)
    elif guide and guide.cost_pct:
        expense_pct = v1.band_value(guide.cost_pct, 0.5)
    # Dilute one-off non-operating gains/losses. A recurring drag on positive
    # operating income may scale with profit, not necessarily with sales.
    op = sales * (gm - expense_pct) / 100
    residuals = [r.net_m - r.operating_m for r in rows[-4:]]
    below = median(residuals)
    drags = [
        (r.net_m - r.operating_m) / r.operating_m
        for r in rows[-4:]
        if r.operating_m > 0.05 * r.revenue_m
    ]
    if op > 0 and len(drags) >= 2 and -0.5 <= median(drags) < 0:
        below = 0.5 * (below + op * median(drags))
    return (gm, expense_pct, 100 * below / sales), dict(model, method=method)


def _split(rows, first, trigger):
    """Find and challenge the minimum-penalty log-volume explanation.

    If log sales and cost change by x and y, v implies log price x-v and
    log unit cost y-v. Penalize all three changes using only lagged scales.
    The minimizer is a conditional hypothesis, not an identified quantity.
    """
    rivals = v1.operating_paths(rows[-1], first, trigger)
    changes, _ = _history(rows)
    if not rivals["paths"] or len(changes) < 2:
        return {"status": "insufficient_cost_history", "paths": [], "lead": None}
    x, y = log(rivals["revenue_ratio"]), log(rivals["cogs_ratio"])
    # The difference of the two log changes measures price vs. cost movement.
    # Split its scale between price and cost with an explicit unit-cost prior.
    spread = median(abs(a - b) for a, b in changes)
    scales = {
        "volume": max(0.04, median(abs(b) for _, b in changes)),
        "price": max(0.02, spread),
        "unit_cost": max(0.02, spread / 2),
    }
    wq, wp, wc = (s**-2 for s in scales.values())
    best = (wp * x + wc * y) / (wp + wc + wq)

    def hypothesis(v, fixed):
        price, cost = exp(x - v), exp(y - v)
        return {
            "fixed": fixed,
            "volume_ratio": exp(v),
            "price_ratio": price,
            "cost_ratio": cost,
            "penalty": wq * v**2 + wp * (x - v) ** 2 + wc * (y - v) ** 2,
        }

    lead = hypothesis(best, None)
    alternatives = [
        hypothesis(log(r["volume_ratio"]), r["fixed"])
        for r in rivals["paths"]
        if not isclose(lead["volume_ratio"], r["volume_ratio"], abs_tol=1e-9)
    ]
    paths = [lead, *sorted(alternatives, key=lambda r: r["penalty"])]
    # Within one extra unit of penalty, can either direction flip?
    radius = 1 / sqrt(wp + wc + wq)
    split = None
    if alternatives:
        split = 50 * (lead["volume_ratio"] + paths[1]["volume_ratio"] - 2)
    unit = rivals["unit"]
    return {
        "status": "conditional",
        "unit": unit,
        "scales": scales,
        "lead": lead,
        "paths": paths,
        "volume_fragile": abs(best) <= radius,
        "price_fragile": abs(x - best) <= radius,
        "question": f"查證{unit}季增率是否高於 {split:+.2f}%，區分前兩個解釋。"
        if split is not None
        else "先查同口徑的實際出貨量。",
    }


def _turn(rows, first, shares):
    """Separate improvement, crossing zero and sensitivity to model error."""
    last = rows[-1]
    threshold = first["cost_pct"] - first["below_pct"]
    # Walk forward on past statements, condition on each past quarter's sales.
    # The residual includes the below-operating bridge and expenses as well as GM.
    misses = []
    for i in range(3, len(rows)):
        real = rows[i]
        gm, cost, below = _operating(rows[:i], real.revenue_m, None)[0]
        misses.append(abs(gm - cost + below - 100 * real.net_m / real.revenue_m))
    width = max(1.0, median(misses)) if misses else 1.0
    lo, hi = first["gross_pct"] - width, min(100.0, first["gross_pct"] + width)
    stress = [
        v1.income(
            first["period"],
            first["revenue_m"],
            (gm, first["cost_pct"], first["below_pct"]),
            shares,
        )
        for gm in (lo, hi)
    ]
    eps = first["eps"]
    return {
        "crossing": transition(last.eps, eps),
        "eps_move": None if eps is None else sign(round(eps, 2) - round(last.eps, 2)),
        "operating_crossing": transition(last.operating_m, first["operating_m"]),
        "gross_zero_pct": threshold,
        "gross_eps_parity_pct": None
        if not shares
        else threshold + 100 * last.eps * shares / first["revenue_m"],
        "headroom_pp": first["gross_pct"] - threshold,
        "stress_pp": width,
        "residual_n": len(misses),
        "sensitive": lo <= threshold <= hi,
        "stress": stress,
        "question": f"毛利率能否高於 {threshold:.2f}%？先核對存貨成本、產能利用率和一次性業外損益。",
    }


def forecast(packet: v1.Packet):
    """V2 changes the next quarter only. Preserve V1 sales and share policy exactly."""
    old = v1.forecast(packet)
    base = old["scenarios"]["base"]["quarters"][0]
    shares = old["shares_m"]
    rows = packet.quarters[-8:]
    last = rows[-1]
    sales = base["revenue_m"]
    if sales <= 0:
        raise ValueError("營收低於可辨識精度，請核對百萬元單位。")
    margins, model = _operating(rows, sales, packet.guide)
    first = v1.income(base["period"], sales, margins, shares)
    drivers = _split(rows, first, old["sales"]["reasoning"]["trigger"])
    bridge = None
    if shares:
        bridge = {
            "sales": (sales - last.revenue_m) / shares,
            "cogs": (_cost(last) - (sales - first["gross_m"])) / shares,
            "operating_expenses": (
                last.gross_m
                - last.operating_m
                - (first["gross_m"] - first["operating_m"])
            )
            / shares,
            "below_operating": (
                first["net_m"] - first["operating_m"] - (last.net_m - last.operating_m)
            )
            / shares,
            "denominator": last.net_m / shares - last.eps,
        }
    return {
        "version": 2,
        "code": packet.code,
        "issuer": packet.sales.brief.event.issuer,
        "as_of": packet.as_of.isoformat(),
        "unit": packet.unit,
        "eps_basis": packet.eps_basis,
        "observations": [r.model_dump(mode="json") for r in packet.sales.observations],
        "previous": last.model_dump(mode="json"),
        "shares_m": shares,
        "share_method": old["share_method"],
        "reference": old["sales"]["lead"]["reference"],
        "v1": base,
        "v2": first,
        "cost_model": model,
        "drivers": drivers,
        "turn": _turn(rows, first, shares),
        "eps_bridge": bridge,
        "identification": "unresolved",
    }
