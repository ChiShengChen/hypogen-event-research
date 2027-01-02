"""A paired, deterministic postprocessor. Inputs are exactly the anonymous prompt data."""
import json
from math import isfinite, isclose

from .news_v11 import crps


def verify(rows):
    if not isinstance(rows, list) or len(rows) != 3:
        raise ValueError("three rows")
    for row in rows:
        if not isinstance(row, list) or len(row) != 3:
            raise ValueError("shape")
        p, x, why = row
        if type(p) != int or not 0 < p < 100:
            raise ValueError("mass")
        if type(x) not in (float, int) or not 0 < x <= 10000 or not isfinite(x):
            raise ValueError("support")
        if not isinstance(why, str) or not why.strip():
            raise ValueError("explanation")
    if sum(r[0] for r in rows) != 100 or not rows[0][1] < rows[1][1] < rows[2][1]:
        raise ValueError("simplex or order")
    return [(p / 100, x) for p, x, _ in rows]


def mix(a, b, w):
    return [(p * (1 - w), x) for p, x in a] + [(p * w, x) for p, x in b]


def midpoint(row):
    return (row[1] + row[2]) / 2


def hybrid(history, reply):
    if len(history) != 5 or any(
        len(r) != 3 or any(type(v) not in (float, int) or not 0 < v <= 10000 for v in r)
        or r[1] > r[2] for r in history
    ) or history[-1][0] != 100:
        raise ValueError("invalid five-quarter window")
    g = midpoint(history[-1])
    guide = [(1., g)]
    shocks = [g * b[0] / midpoint(a) for a, b in zip(history, history[1:])]
    empirical = [(0.25, x) for x in shocks]
    try:
        raw = verify(json.loads(reply))
    except (ValueError, TypeError) as e:
        return dict(error=str(e), guide=guide, native=guide, calibrated=guide,
                    empirical=empirical, hybrid=guide)
    # Prior strength four. Assign each settled surprise to the nearest scenario.
    counts = [0] * 3
    for y in shocks:
        counts[min(range(3), key=lambda j: abs(raw[j][1] - y))] += 1
    cal = [((4 * p + n) / 8, x) for (p, x), n in zip(raw, counts)]
    # CRPS differences are piecewise linear in y and constant outside the
    # combined support. Knots suffice for the exact worst comparative regret.
    knots = sorted({x for d in (raw, cal, empirical) for p, x in d})
    curves = [mix(cal, empirical, w) for w in (0., .25, .5, .75, 1.)]
    floor = [min(crps(d, y) for d in (raw, cal, empirical)) for y in knots]
    audit = []
    for j, d in enumerate(curves):
        losses = [crps(d, y) - f for y, f in zip(knots, floor)]
        worst = max(losses)
        audit.append(dict(weight=j / 4, worst=worst, witness=knots[losses.index(worst)]))
    best = min(range(len(audit)), key=lambda i: audit[i]["worst"])
    final = curves[best]
    for dist in (raw, cal, empirical, final):
        if not isclose(sum(p for p, x in dist), 1.) or min(p for p, x in dist) < 0:
            raise ArithmeticError("bad mixture")
    return dict(native=raw, calibrated=cal, empirical=empirical, guide=guide,
                hybrid=final, counts=counts, search=audit, selected=best)
