"""Scoring for paired mechanism diagnoses and separate issuer forecasts."""

from collections import defaultdict
from itertools import product
from statistics import fmean

from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r7.blind import ARMS
from research_app.mechanism_distribution import (
    AXES,
    infer,
    interval_score,
    plan_query,
    project,
)

from .worlds import REGIMES, make


def avg(values):
    xs = [x for x in values if x is not None]
    return round(fmean(xs), 7) if xs else None


def direction(x):
    return (x > 0) - (x < 0)


def forecast(y, q):
    if q is None or y is None:
        return {}
    lo, m, hi = q
    return {
        "mae": abs(m - y),
        "direction": int(direction(m) == direction(y)),
        "coverage": int(lo <= y <= hi),
        "width": hi - lo,
        "interval_score": interval_score(y, q),
    }


def diagnose(h, p=None, q=None, delta=None):
    if p is None:
        return {"brier": 2.0, "hit": 0, "act": 0}
    if len(p) != 4 or any(not 0 <= v <= 1 for v in p) or abs(sum(p) - 1) > 1e-8:
        raise ValueError("invalid probabilities")
    brier = sum((v - (a == h["leader"])) ** 2 for a, v in zip(AXES, p, strict=True))
    hit = int(AXES[p.index(max(p))] == h["leader"])
    return {
        "brier": brier,
        "hit": hit,
        "act": int(max(p) >= 0.7 - 1e-12),
        "cf_mae": abs(delta - h["delta"]),
        **forecast(h["actual"], q),
    }


def arm_summary(rows, syn):
    result = {"n": len(rows), "numeric": sum("mae" in r for r in rows)}
    for x in ["mae", "direction", "coverage", "width", "interval_score"]:
        result[x] = avg(r.get(x) for r in rows)
    if syn:
        for x in ["brier", "hit", "act", "cf_mae"]:
            result[x] = avg(r.get(x) for r in rows)
        result["selective_hit"] = avg(r["hit"] for r in rows if r["act"])
        result["decisions"] = sum(r["act"] for r in rows)
    return result


def paired(records, key, sign=1):
    groups = defaultdict(list)
    for r in records:
        a, b = (r[arm].get(key) for arm in ARMS)
        groups[r["block"]].append(None if a is None or b is None else sign * (a - b))
    return effect(
        [round(fmean(xs), 12) for _, xs in sorted(groups.items()) if None not in xs]
    )


def compare(records, syn=True):
    metrics = ["mae", "interval_score", "rubric"] + (
        ["brier", "hit", "cf_mae"] if syn else []
    )
    result = {
        "effects": {
            x: paired(records, x, -1 if x in ("hit", "rubric") else 1) for x in metrics
        }
    }
    for a in ARMS:
        rows = [r[a] for r in records]
        result[a] = s = arm_summary(rows, syn)
        s["rubric"] = avg(r["rubric"] for r in rows)
        s["criteria"] = [avg(r["bits"][i] for r in rows) for i in range(6)]
        s["judge_means"] = [avg(r["judges"][j] for r in rows) for j in range(2)]
        s["ceiling"] = avg(r["rubric"] == 6 for r in rows)
        s["agreement"] = avg(r["agreement"] for r in rows)
        if syn:
            groups = defaultdict(list)
            for r in records:
                groups[r["block"]].append(r[a]["hit"])
            s["both_correct"] = sum(all(g) for g in groups.values())
            s["strata"] = {
                m: arm_summary([r[a] for r in records if r["regime"] == m], True)
                for m in REGIMES
            }
            s["optimal_query"] = avg(r["optimal_query"] for r in rows)
    return result


def ratings(votes, a):
    x, y = [d[a] for d in votes]
    bits = [(u + v) * 0.5 for u, v in zip(x, y, strict=True)]
    return {
        "bits": bits,
        "rubric": sum(bits),
        "judges": [sum(x), sum(y)],
        "agreement": fmean(t in (0, 1) for t in bits),
    }


def controlled(public, hidden, responses, votes):
    records = []
    for k, b in public.items():
        h = hidden[k]
        plan = plan_query(b)
        r = {"id": k, "block": h["block"], "regime": h["regime"]}
        for a in ARMS:
            x = responses[a][k]
            if x:
                probs, lo, med, hi, delta, _ = x["final"]
                score = diagnose(h, [t / 100 for t in probs], [lo, med, hi], delta)
                optimal = plan["gain"][x["initial"][0] - 1] == max(plan["gain"])
            else:
                score, optimal = diagnose(h), False
            r[a] = {**score, **ratings(votes[k], a), "optimal_query": int(optimal)}
        records.append(r)
    return records


def policies(b, h):
    for cross in (False, True):
        chosen = plan_query(b, cross)["pick"]
        for alternatives, active in product((False, True), repeat=2):
            j = chosen if active else 0
            f = infer(b, (j, h["replies"][j]), cross=cross, alternatives=alternatives)
            yield f"{int(cross)}{int(alternatives)}{int(active)}", f
    yield "no_query", infer(b)
    m = project(h["weights"], b)
    yield (
        "oracle",
        {
            "probabilities": [int(x == h["leader"]) for x in AXES],
            "q": [m - 2, m, m + 2],
            "remove_F": project(h["weights"], b, "F") - m,
        },
    )


def grid(seeds):
    rows = defaultdict(list)
    for seed in seeds:
        public, hidden = make(seed)
        for k, b in public.items():
            h = hidden[k]
            for name, f in policies(b, h):
                rows[name].append(
                    diagnose(h, f["probabilities"], f["q"], f["remove_F"])
                )
    return {name: arm_summary(ss, True) for name, ss in rows.items()}
