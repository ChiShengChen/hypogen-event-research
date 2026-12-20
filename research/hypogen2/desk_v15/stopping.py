"""Chronological continuation calibration and second-query diagnostics."""

from collections import defaultdict
from math import sqrt
from statistics import fmean, stdev

from research_app.desk import strategy
from research_app.desk.strategy_weights import WEIGHTS

from ..desk_v12 import replay as prior


def features(item):
    return {k: item[k] for k in ("eps", "scale", "base", "lastyear")}


def simulate(item, weights, cap, gate=None):
    def lookup(i):
        return None if item["answer"] is None else item["answer"][i]

    return strategy.acquire(features(item), lookup, weights, cap, gate=gate)


def fit(early, calibration):
    if not early or any(r["period"][:4] != "2024" for r in early):
        raise ValueError("require 2024 training data")
    proposal = prior.fit(early)
    buckets = defaultdict(lambda: defaultdict(list))
    for r in calibration:
        if r["period"][:4] != "2025" or r["g"] != "D" or r["actual"] is None:
            raise ValueError("invalid validation row")
        steps = simulate(r, proposal, 2)["steps"]
        if len(steps) < 2:
            continue
        first, second = steps
        key = strategy.gate_key(first, second["field"])
        buckets[key][r["code"]].append(gain(second, r["actual"]))
    result = {}
    for key, group in sorted(buckets.items()):
        scores = [fmean(v) for _, v in sorted(group.items())]
        n = len(scores)
        center = fmean(scores)
        result[key] = {
            "issuers": n,
            "mean": center,
            "lower": center - stdev(scores) / sqrt(n) if n > 1 else None,
        }
    return result


def gain(step, y):
    return abs(step["before_eps"] - y) - abs(step["after_eps"] - y)


def second(ys):
    buckets = defaultdict(list)
    for r, p in ys:
        if p["used"] == 2:
            a, b = p["steps"]
            d = gain(b, r["actual"])
            for key in ("all", b["name"], strategy.gate_key(a, b["field"])):
                buckets[key].append(d)
    return {
        k: {
            "n": len(vals),
            "better": sum(v > 1e-10 for v in vals),
            "worse": sum(v < -1e-10 for v in vals),
            "unchanged": sum(abs(v) <= 1e-10 for v in vals),
            "gain": sum(vals),
            "mean_gain": fmean(vals),
        }
        for k, vals in sorted(buckets.items())
    }


def summarize(batch):
    out = {}
    for name in ("once", "twice", "adaptive"):
        scored = [(r, p[name]) for r, p in batch if r["actual"] is not None]
        used = sum(p["used"] for _, p in scored)
        out[name] = {
            "n": len(batch),
            "settled": len(scored),
            "asked": sum(p[name]["used"] for _, p in batch),
            "stopped_by_gate": sum(
                p[name]["status"] == "insufficient_gain" for _, p in batch
            ),
            "second_attempts": sum(p[name]["used"] == 2 for _, p in batch),
            "settled_asks": used,
            "mae": prior.mean(abs(r["actual"] - p["eps"]) for r, p in scored),
            "sign_errors": sum(
                prior.sign(p["eps"]) != prior.sign(r["actual"]) for r, p in scored
            ),
            "second": second(scored),
        }
    return out


def run(rows):
    if len({(r["code"], r["period"]) for r in rows}) != len(rows):
        raise ValueError("duplicate company-quarter")

    def subset(year):
        return [r for r in rows if r["period"][:4] == year and r["actual"] is not None]

    early, cal = subset("2024"), subset("2025")
    gate = fit(early, cal)
    if prior.fit(early + cal) != WEIGHTS:
        raise ValueError("V12 weights changed")
    hold = [r for r in rows if r["period"] > "2025Q4"]
    if not hold or any(r["period"] not in ("2026Q2", "2026Q3") for r in hold):
        raise ValueError("unexpected test period")
    batch = [
        (
            r,
            {
                "once": simulate(r, WEIGHTS, 1),
                "twice": simulate(r, WEIGHTS, 2),
                "adaptive": simulate(r, WEIGHTS, 2, gate),
            },
        )
        for r in hold
    ]
    results = summarize(batch)
    results.update(training=len(early), calibration=len(cal))
    for arm in ("once", "twice"):
        results["delta_vs_" + arm + "_ci95"] = prior.interval(
            (
                r["code"],
                abs(p["adaptive"]["eps"] - r["actual"])
                - abs(p[arm]["eps"] - r["actual"]),
            )
            for r, p in batch
            if r["actual"] is not None
        )
    for group in ("period", "g"):
        results["by_" + group] = {
            key: summarize([(r, p) for r, p in batch if r[group] == key])
            for key in sorted({r[group] for r in hold})
        }
    return results, gate
