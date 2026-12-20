"""Offline competing financial hypotheses and sequential value-of-information search.

This module has no access to outcomes, files, external tools or model credentials.
Amounts are absolute quarterly levels in one currency and scale.
"""

from dataclasses import asdict, dataclass
from itertools import product
from math import isclose, isfinite
from statistics import mean

FIELDS = ("R", "C", "E")
NAMES = {"R": "營收", "C": "銷售成本", "E": "其餘營運淨負擔"}
BANDS = ("below", "near", "above")


def number(x):
    if type(x) not in (int, float) or not isfinite(x) or abs(x) > 1e18:
        raise ValueError("finite amount required")
    return x


def check(row):
    if not isinstance(row, dict) or not set("RCEO") <= set(row):
        raise ValueError("missing financial component")
    r, c, e, o = [number(row[k]) for k in "RCEO"]
    if r <= 0 or c < 0 or not isclose(r - c - e, o, abs_tol=0.00001):
        raise ValueError("invalid quarterly identity")
    return row


@dataclass(frozen=True)
class World:
    R: float
    C: float
    E: float
    revenue: str
    intensity: str
    burden: str

    @property
    def O(self):
        return self.R - self.C - self.E

    def public(self):
        return dict(asdict(self), O=self.O)


def enumerate_worlds(data):
    """Factorial prior over rules. Coincident levels retain their rule mass."""
    p, t, b = [check(data[k]) for k in ("p", "last", "prior")]
    scale = b["R"]
    seasonal = scale * (t["R"] / p["R"])
    revenues = {
        "延續最近年增率": seasonal,
        "年增率減半": (scale + seasonal) / 2,
        "維持去年同期": scale,
        "維持上季": t["R"],
    }
    ratios = {
        "延續上季成本率": t["C"] / t["R"],
        "回到去年同期成本率": b["C"] / scale,
        "保留成本率年變化": b["C"] / scale + t["C"] / t["R"] - p["C"] / p["R"],
    }
    for (i, r), (j, k) in product(revenues.items(), ratios.items()):
        if k < 0:
            continue
        burden = {
            "延續負擔年增額": b["E"] + t["E"] - p["E"],
            "延續上季負擔率": r * t["E"] / t["R"],
            "回到去年同期負擔": b["E"],
            "維持上季負擔": t["E"],
        }
        for h, e in burden.items():
            w = World(r, r * k, e, i, j, h)
            check(w.public())
            yield w


def point_risk(worlds, scale):
    """Constrained Bayes action for average absolute revenue and profit loss."""

    def risk(w):
        return 50 * mean(abs(w.R - v.R) + abs(w.O - v.O) for v in worlds) / scale

    chosen = min(worlds, key=risk)
    return chosen, risk(chosen)


def band(value, center, width):
    return (
        "below"
        if value < center - width
        else "above"
        if value > center + width
        else "near"
    )


def menu(worlds, anchor, scale, used, costs, available):
    _, before = point_risk(worlds, scale)
    options = []
    for k in FIELDS:
        if k in used or k not in available:
            continue
        groups = {v: [] for v in BANDS}
        for w in worlds:
            groups[band(getattr(w, k), anchor[k], 0.01 * scale)].append(w)
        expected = sum(
            len(g) * point_risk(g, scale)[1] for g in groups.values() if g
        ) / len(worlds)
        gain = max(0.0, before - expected)
        fee = costs.get(k, 0.0)
        options.append(
            {
                "field": k,
                "fee": fee,
                "gain": gain,
                "net": gain - fee,
                "partitions": {v: len(g) for v, g in groups.items()},
                "question": f"{NAMES[k]}是否落在 {anchor[k] - 0.01 * scale:.6g} 至 {anchor[k] + 0.01 * scale:.6g}？若超出，在哪一側？",
            }
        )
    return sorted(options, key=lambda x: -x["net"])


def counterexample(chosen, worlds, anchor):
    """Find a rival, preferring an operating-profit reversal at identical revenue."""
    rivals = [w for w in worlds if abs(w.O - chosen.O) > 1e-8]
    if not rivals:
        return None

    def rank(w):
        reversal = (w.O - anchor["O"]) * (chosen.O - anchor["O"]) < 0
        same = isclose(w.R, chosen.R, rel_tol=1e-10)
        changes = sum(
            getattr(w, k) != getattr(chosen, k)
            for k in ("revenue", "intensity", "burden")
        )
        return (reversal and same, reversal, same, -changes, abs(w.O - chosen.O))

    other = max(rivals, key=rank)
    k = max(FIELDS, key=lambda f: abs(getattr(other, f) - getattr(chosen, f)))
    threshold = (getattr(other, k) + getattr(chosen, k)) / 2
    op = "大於" if getattr(other, k) > getattr(chosen, k) else "小於"
    return {
        "alternative": other.public(),
        "field": k,
        "midpoint": threshold,
        "reversal": rank(other)[1],
        "same_revenue": rank(other)[2],
        "test": f"若{NAMES[k]}{op} {threshold:.6g}，該分量更接近競爭假說。",
        "break_even_E": chosen.R - chosen.C - anchor["O"],
    }


def reason(data, *, observed=None, costs=None, available=FIELDS):
    """Observed bands must be independent evidence supplied by the caller."""
    anchor = check(data["anchor"])
    scale = check(data["prior"])["R"]
    observed = {} if observed is None else dict(observed)
    costs = {} if costs is None else dict(costs)
    if (
        not (set(observed) | set(costs) | set(available)) <= set(FIELDS)
        or not set(observed.values()) <= set(BANDS)
        or any(number(c) < 0 for c in costs.values())
    ):
        raise ValueError("invalid observations, fields or fees")
    worlds = [
        w
        for w in enumerate_worlds(data)
        if all(
            band(getattr(w, k), anchor[k], 0.01 * scale) == v
            for k, v in observed.items()
        )
    ]
    if not worlds:
        return {
            "status": "off_grid",
            "support": 0,
            "next": None,
            "forecast": None,
            "options": [],
        }
    chosen, risk = point_risk(worlds, scale)
    options = menu(worlds, anchor, scale, observed, costs, available)
    best = options[0] if options and options[0]["net"] > 1e-10 else None
    return {
        "status": "ask" if best else "stop",
        "support": len(worlds),
        "unique_levels": len({(w.R, w.C, w.E) for w in worlds}),
        "forecast": chosen.public(),
        "counterexample": counterexample(chosen, worlds, anchor),
        "risk_pct": risk,
        "next": best,
        "options": options,
    }


def investigate(data, lookup, budget=2, costs=None):
    """Re-plan after each reply. A failed lookup is charged and never repeated."""
    if type(budget) is not int or not 0 <= budget <= 3:
        raise ValueError("budget must be 0..3")
    seen = {}
    remaining = set(FIELDS)
    trace = []
    for _ in range(budget):
        request = reason(data, observed=seen, costs=costs, available=remaining)["next"]
        if request is None:
            break
        k = request["field"]
        remaining.remove(k)
        reply = lookup(k)
        trace.append(dict(request, reply=reply))
        if reply is not None:
            seen[k] = reply
    result = reason(data, observed=seen, costs=costs, available=remaining)
    return dict(
        result, trace=trace, spent=len(trace), fees=sum(x["fee"] for x in trace)
    )
