"""Utility-based decision trees. The label and split rule depend on the decision."""

from collections import Counter
from hashlib import sha256
from random import Random
from statistics import mean

import numpy as np

from research_app.dual_objective import NAMES, OBJECTIVES, SCHEMA, describe, estimates
from research_app.reasoning_rank import loss

from .sources import QUARTERS, YEARS, history, truth

GRID = ((0, 0),) + tuple((depth, prior) for depth in (2, 4) for prior in (0, 24, 96))
TREES = 48
MIN_LEAF = 16


def fold(cik):
    return int(sha256(("dual-fold/" + cik).encode()).hexdigest(), 16) % 4


def training_rows(archive):
    rows = []
    for cik, periods in sorted(archive.items()):
        for year in YEARS:
            for q in QUARTERS:
                h, y = history(periods, year, q), truth(periods, year, q)
                if not h or not y:
                    continue
                record = describe(h, year, q)
                base = record["base"]
                costs = [loss(record["forecasts"][n], y, base) for n in NAMES]
                hits = [int((v - min(costs)) * base / 50 <= 1e-6) for v in costs]
                rows.append(
                    {
                        "issuer": cik,
                        "year": year,
                        "quarter": q,
                        "x": record["features"],
                        "hit": [v / sum(hits) for v in hits],
                        "error": costs,
                    }
                )
    return rows


def split(rows, k):
    development = [r for r in rows if r["year"] <= 2021 and fold(r["issuer"]) != k]
    held = [r for r in rows if 2022 <= r["year"] <= 2025 and fold(r["issuer"]) == k]
    if not development or not held:
        raise ValueError("empty validation fold")
    return development, held


def grow(rows, objective, depth, *, trees=TREES):
    if objective not in OBJECTIVES or depth not in (0, 2, 4) or not rows:
        raise ValueError("unsupported forest")
    fields = sorted(rows[0]["x"])
    x = np.asarray([[r["x"][f] for f in fields] for r in rows], dtype=float)
    target = np.asarray([r[objective] for r in rows], dtype=float)
    if not np.isfinite(x).all() or not np.isfinite(target).all():
        raise ValueError("nonfinite training data")
    sign = 1.0 if objective == "hit" else -1.0
    issuers, groups = np.unique([r["issuer"] for r in rows], return_inverse=True)
    rng = Random(3109)

    def tree(ids, remaining):
        size = len(ids)
        total = target[ids].sum(axis=0)
        leaf = {"sum": total.tolist(), "n": size}
        if not remaining or size < 2 * MIN_LEAF:
            return leaf
        best = float((sign * total).max()) + 1e-10
        choice = None
        # Search the 10th to 90th percentiles on a random half of the covariates.
        positions = sorted(
            {
                size * i // 10
                for i in range(1, 10)
                if MIN_LEAF <= size * i // 10 <= size - MIN_LEAF
            }
        )
        for j in rng.sample(range(len(fields)), max(1, len(fields) // 2)):
            order = ids[np.argsort(x[ids, j], kind="stable")]
            cumsum = np.cumsum(target[order], axis=0)
            for pos in positions:
                a, b = x[order[pos - 1], j], x[order[pos], j]
                if a >= b:
                    continue
                left = cumsum[pos - 1]
                utility = float((sign * left).max() + (sign * (total - left)).max())
                if utility <= best:
                    continue
                if (
                    min(len(set(groups[order[:pos]])), len(set(groups[order[pos:]])))
                    < 4
                ):
                    continue
                best = utility
                threshold = a + (b - a) / 2
                choice = (
                    j,
                    float(a if threshold >= b else threshold),
                    order[:pos],
                    order[pos:],
                )
        if choice is None:
            return leaf
        j, threshold, left, right = choice
        return {
            "field": fields[j],
            "threshold": threshold,
            "left": tree(left, remaining - 1),
            "right": tree(right, remaining - 1),
        }

    if depth == 0:
        forest = [tree(np.arange(len(rows)), 0)]
    else:
        forest = []
        for _ in range(trees):
            bag = rng.sample(range(len(issuers)), max(1, len(issuers) * 4 // 5))
            forest.append(tree(np.flatnonzero(np.isin(groups, bag)), depth))
    return {
        "objective": objective,
        "depth": depth,
        "global": target.mean(axis=0).tolist(),
        "trees": forest,
    }


def smooth(raw, prior):
    """Publish aggregate leaves and split thresholds, without issuer identifiers."""
    if prior < 0:
        raise ValueError("negative shrinkage")

    def node(t):
        if "field" in t:
            return dict(t, left=node(t["left"]), right=node(t["right"]))
        return {
            "values": [
                round((s + prior * m) / (t["n"] + prior), 12)
                for s, m in zip(t["sum"], raw["global"], strict=True)
            ]
        }

    return {
        "objective": raw["objective"],
        "depth": raw["depth"],
        "prior": prior,
        "trees": [node(t) for t in raw["trees"]],
    }


def tune(rows, objective):
    outcomes = {k: [] for k in GRID}
    for k in range(4):
        fit, valid = split(rows, k)
        for depth in (0, 2, 4):
            raw = grow(fit, objective, depth)
            for d, prior in GRID:
                if d != depth:
                    continue
                model = smooth(raw, prior)
                for example in valid:
                    values = estimates(model, example["x"], objective)
                    best = (max if objective == "hit" else min)(NAMES, key=values.get)
                    j = NAMES.index(best)
                    outcomes[(depth, prior)].append(
                        (int(example["hit"][j] > 0), example["error"][j])
                    )
    stats = []
    for (depth, prior), scores in outcomes.items():
        stats.append(
            {
                "depth": depth,
                "prior": prior,
                "n": len(scores),
                "wins": sum(h for h, _ in scores),
                "loss": mean(e for _, e in scores),
            }
        )
    chosen = (
        max(stats, key=lambda s: s["wins"])
        if objective == "hit"
        else min(stats, key=lambda s: s["loss"])
    )
    final = smooth(grow(rows, objective, chosen["depth"]), chosen["prior"])
    return final, {"grid": stats, "selected": chosen}


def learn(archive):
    rows = training_rows(archive)
    result = {"schema": SCHEMA, "names": list(NAMES), "trained_through": 2025}
    stats = {
        "rows": len(rows),
        "issuers": len({r["issuer"] for r in rows}),
        "years": dict(Counter(str(r["year"]) for r in rows)),
        "validation_issuers": len({r["issuer"] for r in rows if r["year"] >= 2022}),
    }
    for target in OBJECTIVES:
        result[target], stats[target] = tune(rows, target)
    return result, stats
