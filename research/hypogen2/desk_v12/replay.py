"""Rebuild Core 1.1 aggregate results from the two private replay bundles."""

import json
import sys
from collections import defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from random import Random
from statistics import fmean, quantiles

from research_app.desk import inquiry, strategy
from research_app.desk.inquiry_weights import WEIGHTS as V8

from ..desk_v9 import evaluate as v9

POLICIES = ("fixed", "impact", "static", "active")


def mean(rows):
    rows = list(rows)
    return fmean(rows) if rows else None


def interval(pairs):
    """Resample companies, retaining all their starting dates."""
    totals = defaultdict(list)
    for code, delta in pairs:
        totals[code].append(delta)
    if not totals:
        return None
    clusters = [(sum(v), len(v)) for v in totals.values()]
    rng = Random(1201)
    samples = []
    for _ in range(5000):
        draws = rng.choices(clusters, k=len(clusters))
        samples.append(sum(v for v, n in draws) / sum(n for v, n in draws))
    cuts = quantiles(samples, n=40, method="inclusive")
    return [cuts[0], cuts[-1]]


def fit(train):
    """Estimate gain of the next field, averaging prior subsets within issuer-date."""
    bins = defaultdict(lambda: [0.0, 0.0])
    for r in train:
        if r["g"] != "D" or r["period"] > "2025Q4" or r["actual"] is None:
            raise ValueError("invalid training row")
        changes = [
            inquiry.revise(r, i, r["answer"][i] if r["answer"] else None) - r["eps"]
            for i in range(3)
        ]
        for i in range(3):
            for n in range(3):
                if n and not r["answer"]:
                    continue
                subsets = list(combinations([j for j in range(3) if j != i], n))
                for subset in subsets:
                    d = sum(changes[j] for j in subset)
                    e = r["eps"] + d - r["actual"]
                    gain = abs(e) - abs(e + changes[i])
                    key = strategy.state(n, d, inquiry.cell(r, i))
                    bins[key][0] += 1 / len(subsets)
                    bins[key][1] += gain / len(subsets)
    return {k: {"n": n, "gain": g / (n + 20)} for k, (n, g) in sorted(bins.items())}


def predict_eps(features, lookup, weights):
    row = {k: features[k] for k in ("eps", "scale", "lastyear", "base")}
    return {
        f"{arm}_{cap}": strategy.acquire(row, lookup, weights, cap, policy=arm)
        for cap in range(1, 4)
        for arm in POLICIES
    }


def sign(e):
    return 0 if round(e, 2) == 0 else (1 if e > 0 else -1)


def eps_summary(batch, bootstrap=False):
    scored = [(r, calls) for r, calls in batch if r["actual"] is not None]
    rows = {"n": len(batch), "settled": len(scored)}
    for key in ["baseline", *batch[0][1]]:

        def get(r, calls, arm=key):
            return (
                calls[arm]
                if arm != "baseline"
                else {"eps": r["eps"], "steps": [], "used": 0}
            )

        ys = [(r, get(r, calls)) for r, calls in scored]
        qs = sum(p["used"] for _, p in ys)
        diffs = [
            (r["code"], abs(p["eps"] - r["actual"]) - abs(r["eps"] - r["actual"]))
            for r, p in ys
        ]
        rows[key] = {
            "mae": mean(abs(p["eps"] - r["actual"]) for r, p in ys),
            "asked": sum(get(r, calls)["used"] for r, calls in batch),
            "missing": sum(
                s["answer_pct"] is None
                for r, calls in batch
                for s in get(r, calls)["steps"]
            ),
            "settled_asks": qs,
            "revisions": sum(abs(p["eps"] - r["eps"]) > 1e-10 for r, p in ys),
            "sign_errors": sum(sign(p["eps"]) != sign(r["actual"]) for r, p in ys),
            "gain_per100": -100 * sum(d for _, d in diffs) / qs if qs else None,
        }
        if bootstrap and key.endswith("_2"):
            rows[key]["mae_delta_vs_baseline_ci95"] = interval(diffs)
    if bootstrap:
        for other in ("fixed_2", "impact_2", "static_2", "static_1"):
            rows["active_2"]["delta_vs_" + other + "_ci95"] = interval(
                (
                    r["code"],
                    abs(c["active_2"]["eps"] - r["actual"])
                    - abs(c[other]["eps"] - r["actual"]),
                )
                for r, c in scored
            )
    return rows


def price_summary(rows, bootstrap=False):
    result = {"n": len(rows)}
    for cohort in ("all", "accepted"):
        sample = [r for r in rows if cohort == "all" or r["target"] is not None]
        part = {"n": len(sample)}
        for key in ("flat", "v9", "v10"):
            part[key] = {
                "error_pct": mean(r[key] for r in sample),
                "direction": mean(r[key + "_correct"] for r in sample),
            }
        if bootstrap:
            for ref in ("flat", "v9"):
                part["v10_minus_" + ref + "_ci95"] = interval(
                    (r["code"], r["v10"] - r[ref]) for r in sample
                )
        result[cohort] = part
    return result


def prices(folder):
    inputs = json.loads((folder / "inputs.json").read_bytes())
    if len({x["id"] for x in inputs}) != len(inputs):
        raise ValueError("duplicate origin")
    calls = []
    for x in inputs:
        if x["snapshot"] > x["as_of"] or x["id"] != x["code"] + "-" + x["period"]:
            raise ValueError("invalid cutoff or origin")
        p = v9.predict(x)
        calls.append((p, strategy.guard(p.get("market"))))
    # All calls exist before any prices or actions from the outcome file are read.
    panel = []
    outcomes = json.loads((folder / "outcomes.json").read_bytes())
    for (p, decision), y in zip(calls, outcomes, strict=True):
        scored = v9.settle(p, y)
        if scored["price_status"] != "scored":
            continue
        start, end = p["close"], scored["end"]
        target = decision["target"]
        row = {"code": p["code"], "period": p["period"], "target": target}
        for name, value in (
            ("flat", start),
            ("v9", p["market"]["prices"]["both"]),
            ("v10", start if target is None else target),
        ):
            row[name] = 100 * abs(value - end) / start
            row[name + "_correct"] = v9.direction(value, start) == v9.direction(
                end, start
            )
        panel.append(row)
    result = price_summary(panel, True)
    result["origins"] = len(inputs)
    result["by_period"] = {
        k: price_summary([r for r in panel if r["period"] == k])
        for k in sorted({r["period"] for r in panel})
    }
    return result


def run(derived, market, dest):
    data = json.loads(derived.read_bytes())
    if len({(r["code"], r["period"]) for r in data}) != len(data):
        raise ValueError("duplicate issuer and quarter")
    train = [r for r in data if r["period"] <= "2025Q4" and r["actual"] is not None]
    hold = [r for r in data if r["period"] > "2025Q4"]
    if any(r["period"] not in ("2026Q2", "2026Q3") for r in hold):
        raise ValueError("unexpected evaluation period")
    weights = fit(train)
    for i, orig in enumerate(V8):
        entry = weights[strategy.state(0, 0, i)]
        if entry["n"] != orig["n"] or abs(entry["gain"] - orig["gain"]) > 1e-10:
            raise ValueError("V8 training mismatch")
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "strategy_weights.py").write_text(
        '"""D only through 2025Q4. Regenerate with desk_v12.replay."""\n\nWEIGHTS = '
        + json.dumps(weights, indent=4)
        + "\n"
    )
    batch = []
    for r in hold:
        answers = r["answer"]
        features = {k: r[k] for k in ("eps", "scale", "lastyear", "base")}
        calls = predict_eps(
            features, lambda i, a=answers: None if a is None else a[i], weights
        )
        batch.append((r, calls))
    eps = eps_summary(batch, True)
    for key in ("period", "g"):
        eps["by_" + key] = {
            k: eps_summary([b for b in batch if b[0][key] == k])
            for k in sorted({r[key] for r in hold})
        }
    price = prices(market)
    results = {
        "protocol_sha256": sha256(
            Path(__file__).with_name("PROTOCOL.md").read_bytes()
        ).hexdigest(),
        "training_rows": len(train),
        "cost": strategy.DEFAULT_COST,
        "eps": eps,
        "price": price,
    }
    (dest / "summary.json").write_text(
        json.dumps(results, indent=2, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    run(*(Path(x) for x in sys.argv[1:]))
