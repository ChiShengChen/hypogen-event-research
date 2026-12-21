"""Exploratory robustness checks. Never used to revise the frozen blind experiment."""

from collections import Counter
from statistics import fmean

from research_app.contrast_bounds import bounds
from research_app.intervention_discovery import contrast, fit

from .evaluation import avg
from .worlds import make, value


def check(trials, deploy, truth):
    model = fit(trials)
    pred = [contrast(model, *deploy, z) for z in "01"]
    flags = [bounds(trials, *deploy, z) for z in "01"]
    for f, x in zip(flags, truth, strict=True):
        if f["interval"]:
            low, high = f["interval"]
            if not low <= x <= high:
                raise ValueError("truth outside feasible contrast")
    return {
        "mae": fmean(abs(a - b) for a, b in zip(pred, truth, strict=True)),
        "review": model["selected_rmse"] > 2,
        "sign": fmean((x > 0) == (y > 0) for x, y in zip(pred, truth, strict=True)),
        "status": [f["status"] for f in flags],
    }


def robustness(seeds=range(12000, 12010)):
    reports = {"original": [], "four_way": []}
    for seed in seeds:
        public, trials, truth = make(seed)
        for k, x in public.items():
            deploy = x["deploy"]
            reports["original"].append(check(trials[k], deploy, truth[k]["delta"]))
            law = {"ABCZ": 6}

            def perturb(a, b, law=law):
                return value(law, b) - value(law, a)

            corrupted = [[a, b, y + perturb(a, b)] for a, b, y in trials[k]]
            changes = [
                y + perturb(deploy[0] + z, deploy[1] + z)
                for y, z in zip(truth[k]["delta"], "01", strict=True)
            ]
            reports["four_way"].append(check(corrupted, deploy, changes))
    return {
        a: {
            "n": len(rows),
            "mae": avg(r["mae"] for r in rows),
            "direction": avg(r["sign"] for r in rows),
            "flagged": sum(r["review"] for r in rows),
            "unflagged_mae": avg(r["mae"] for r in rows if not r["review"]),
            "design_only": dict(Counter(t for r in rows for t in r["status"])),
        }
        for a, rows in reports.items()
    }
