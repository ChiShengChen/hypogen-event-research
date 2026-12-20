"""Monthly ranks, paired errors and directional scores for the same observations."""

from collections import defaultdict
from itertools import combinations
from math import isfinite
from statistics import correlation, fmean

from ..desk_v12.replay import interval, mean


def sign(z):
    return int(z > 1e-12) - int(z < -1e-12)


def ranks(values):
    if not all(isfinite(x) for x in values):
        raise ValueError("nonfinite score")
    ties = defaultdict(list)
    for i, x in enumerate(sorted(values)):
        ties[x].append(i + 1)
    table = {x: fmean(v) for x, v in ties.items()}
    return [table[x] for x in values]


def rank_metrics(rows, arm):
    x, y = (ranks([r[k] for r in rows]) for k in (arm, "target"))
    ic = correlation(x, y) if min(len(set(x)), len(set(y))) > 1 else None
    wins = []
    for a, b in combinations(rows, 2):
        if a["sector"] != b["sector"]:
            continue
        actual = sign(a["target"] - b["target"])
        if actual:
            wins.append((1 + sign(a[arm] - b[arm]) * actual) / 2)
    return {"ic": ic, "pairs": len(wins), "agreement": mean(wins)}


def signs(rows, arm):
    counts, hits = defaultdict(int), defaultdict(int)
    for r in rows:
        a, y = sign(r[arm]), sign(r["target"])
        counts[y] += 1
        hits[y] += int(a == y and a != 0)
    return {
        "positive": sum(sign(r[arm]) > 0 for r in rows),
        "abstain": sum(sign(r[arm]) == 0 for r in rows),
        "hits": sum(hits.values()),
        "balanced_accuracy": fmean(hits[k] / counts[k] for k in (-1, 1))
        if counts[1] and counts[-1]
        else None,
    }


def loss(r, arm):
    return abs(r["target"] - r[arm])


def compare(rows, base, by_month):
    pairs = [(r["code"], loss(r, base) - loss(r, "v22")) for r in rows]
    drop = [
        fmean(v for r, (_, v) in zip(rows, pairs, strict=True) if r["month"] != m)
        for m in by_month
    ]
    return {
        "mae_gain": fmean(v for _, v in pairs),
        "issuer_ci95": interval(pairs),
        "leave_month_out_range": [min(drop), max(drop)],
        "months_won": sum(
            fmean(loss(r, base) - loss(r, "v22") for r in group) > 0
            for group in by_month.values()
        ),
    }


def summarize(rows):
    by_month = defaultdict(list)
    for r in rows:
        by_month[r["month"]].append(r)
    if len(by_month) < 2:
        raise ValueError("multiple monthly cross-sections required")
    controls = ("zero", "v35", "without_eps")
    estimates = (*controls, "v22")
    scores = (*estimates, "v20_raw", "v26_raw")
    metrics, monthly = {}, {}
    for arm in scores:
        months = {}
        for m, part in sorted(by_month.items()):
            d = rank_metrics(part, arm)
            if arm in estimates:
                d["mae"] = fmean(loss(r, arm) for r in part)
            months[m] = d
            monthly.setdefault(m, {"n": len(part)})[arm] = d
        valid = [d["ic"] for d in months.values() if d["ic"] is not None]
        a = {
            "monthly_mean_ic": mean(valid),
            "positive_ic_months": sum(v > 0 for v in valid),
            "ic_months": len(valid),
            "within_sector_pairs": sum(d["pairs"] for d in months.values()),
            "monthly_pair_agreement": mean(
                d["agreement"] for d in months.values() if d["agreement"] is not None
            ),
        }
        if arm in estimates:
            a["mae"] = fmean(loss(r, arm) for r in rows)
        if arm != "zero":
            a.update(signs(rows, arm))
        metrics[arm] = a
    return {
        "n": len(rows),
        "issuers": len({r["code"] for r in rows}),
        "actual_positive": sum(sign(r["target"]) > 0 for r in rows),
        "actual_negative": sum(sign(r["target"]) < 0 for r in rows),
        "scores": metrics,
        "monthly": monthly,
        "paired": {k: compare(rows, k, by_month) for k in controls},
    }
