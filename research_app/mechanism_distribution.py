"""Finite mechanism inference under supplied measurement and intervention assumptions.

No generator state, test labels, or outcomes are accepted by these estimators.
"""

from itertools import permutations
from math import fsum, isfinite

from .causal_research import bridge
from .research_loop import signals

AXES = "DPFM"


def discrete_quantile(points, q):
    if not 0 <= q <= 1 or not points:
        raise ValueError("invalid quantile")
    if not all(isfinite(x) and isfinite(w) and w > 0 for x, w in points):
        raise ValueError("invalid mass")
    target = q * fsum(w for _, w in points)
    running = 0.0
    for x, w in sorted(points):
        running += w
        if running + 1e-12 >= target:
            return x
    return max(x for x, _ in points)


def quantiles(points):
    return [round(discrete_quantile(points, q), 6) for q in (0.1, 0.5, 0.9)]


def interval_score(y, qs):
    lo, mid, hi = qs
    if not lo <= mid <= hi or not all(isfinite(x) for x in [y, *qs]):
        raise ValueError("bad interval")
    return hi - lo + 10 * max(0, lo - y, y - hi)


def total(w, mask):
    if not mask or not set(mask) <= set(AXES) or len(set(mask)) != len(mask):
        raise ValueError("invalid measurement")
    return sum(w[AXES.index(a)] for a in mask)


def project(w, b, remove=""):
    """Direct intervention, with no automatic reallocation to remaining mechanisms."""
    if not set(remove) <= set(AXES) or len(set(remove)) != len(remove):
        raise ValueError("unknown intervention")
    return b["base"] + sum(
        x * y * b["step"]
        for a, x, y in zip(AXES, w, b["carry"], strict=True)
        if a not in remove
    )


def reconcile(rows):
    accepted = {}
    origins = {}
    audit = []
    for r in rows:
        src = r["origin"]
        if src in origins:
            if r != origins[src]:
                raise ValueError("inconsistent claims from one origin")
            audit.append([src, "repeat"])
            continue
        origins[src] = r
        if r["scope"] not in ("net", "gross"):
            audit.append([src, "exclude " + r["scope"]])
            continue
        value = r["reading"] - (r["returns"] if r["scope"] == "gross" else 0)
        if r["mask"] in accepted and accepted[r["mask"]] != value:
            raise ValueError("unresolved independent contradiction")
        accepted[r["mask"]] = value
        audit.append([src, "deduct returns" if r["scope"] == "gross" else "use"])
    return list(accepted.items()), audit


def candidates(b, cross=True):
    weights = b["bag"]
    if (
        sorted(set(weights)) != sorted(weights)
        or len(weights) != 4
        or min(weights) < 0
        or sum(weights) != 10
    ):
        raise ValueError("invalid mass balance")
    constraints = [b["ledger"]]
    if cross:
        constraints += reconcile(b["reports"])[0]
    viable = [
        v
        for v in permutations(sorted(weights))
        if all(total(v, key) == val for key, val in constraints)
    ]
    if not viable:
        raise ValueError("evidence incompatible with mechanism family")
    return viable


def likelihood(w, probe, value):
    key, accuracy = probe
    if not 0 <= accuracy <= 1:
        raise ValueError("invalid precision")
    error = abs(total(w, key) - value)
    return accuracy if error == 0 else (1 - accuracy) / 2 if error == 1 else 0.0


def leader(w):
    return w.index(max(w))


def probabilities(posterior):
    return [fsum(v for w, v in posterior if leader(w) == i) for i in range(4)]


def query_value(worlds, probe):
    """Expected Brier improvement with a uniform prior over surviving mixtures."""
    prior = probabilities([(w, 1 / len(worlds)) for w in worlds])
    after = 0.0
    for y in range(-1, 12):
        joint = [0.0] * 4
        for w in worlds:
            joint[leader(w)] += likelihood(w, probe, y) / len(worlds)
        if sum(joint) > 0:
            after += sum(z * z for z in joint) / sum(joint)
    return max(0.0, after - sum(z * z for z in prior))


def plan_query(b, cross=True):
    live = candidates(b, cross)
    gains = [round(query_value(live, t), 10) for t in b["tests"]]
    return {"viable": len(live), "gain": gains, "pick": gains.index(max(gains))}


def infer(b, observation=None, *, cross=True, alternatives=True):
    live = candidates(b, cross)
    if observation is not None:
        j, y = observation
        if type(j) != int or not 0 <= j < len(b["tests"]) or type(y) != int:
            raise ValueError("bad test result")
        masses = [likelihood(w, b["tests"][j], y) for w in live]
    else:
        masses = [1.0] * len(live)
    z = fsum(masses)
    if not z:
        raise ValueError("impossible observation")
    post = [(w, m / z) for w, m in zip(live, masses, strict=True) if m]
    if not alternatives:
        # Collapse the final distribution to the first deterministic MAP hypothesis.
        w, _ = max(post, key=lambda pair: pair[1])
        post = [(w, 1.0)]
    p = probabilities(post)
    points = [(project(w, b) + s, m / 3) for w, m in post for s in (-2, 0, 2)]
    effects = [(project(w, b, "F") - project(w, b), m) for w, m in post]
    return {
        "probabilities": p,
        "action": AXES[p.index(max(p))] if max(p) >= 0.7 - 1e-12 else "defer",
        "remaining": len(post),
        "q": quantiles(points),
        "remove_F": discrete_quantile(effects, 0.5),
        "without_F": quantiles(
            [(project(w, b, "F") + s, m / 3) for w, m in post for s in (-2, 0, 2)]
        ),
    }


def filing_forecast(history, quotes=()):
    """Exploratory persistence/reversal mixture. Point-in-time financials only."""
    old, now = (history[k]["level"] for k in ("2025Q1", "2026Q1"))
    bridge_data = bridge(old, now)
    g = bridge_data["growth_pct"]
    anchor = max(-50.0, min(50.0, g))
    step = max(
        5.0, min(25.0, abs(anchor) * 0.45 + abs(bridge_data["gross_margin_pp"]) * 0.25)
    )
    # Count an observed cue once, not once per paragraph. No inference from peers.
    observed = {k for s in quotes for k, v in signals(s).items() if v}
    mass = [0.5, 0.35, 0.15]
    if "scope" in observed or "timing" in observed:
        mass = [0.25, 0.45, 0.30]
    elif "demand" in observed or "units" in observed:
        mass = [0.6, 0.3, 0.1]
    centers = [anchor, 0.45 * anchor, -0.2 * anchor]
    support = [
        (max(-100, c + eps), w * v)
        for c, w in zip(centers, mass, strict=True)
        for eps, v in [
            (-2 * step, 0.15),
            (-step, 0.15),
            (0, 0.4),
            (step, 0.15),
            (2 * step, 0.15),
        ]
    ]
    return {
        "q": quantiles(support),
        "centers": centers,
        "weights": mass,
        "cues": sorted(observed),
        "carry_pct": g,
        "mean": fsum(y * p for y, p in support),
    }
