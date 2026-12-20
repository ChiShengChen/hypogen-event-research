"""Historical measurements. Coarse oracle answers are for stress tests only."""

from collections import Counter, defaultdict
from csv import DictReader
from itertools import permutations
from random import Random
from statistics import mean

from research_app.reasoning_lab import FIELDS, band, check, investigate, reason

from .blind import ARCHIVE, answers, comparison, read, valid


def numeric(pred, target, scale):
    err = {k: 100 * abs(pred[k] - target[k]) / scale for k in "RO"}
    return {"loss": mean(err.values()), "joint": int(err["R"] <= 3 and err["O"] <= 2)}


def summarize(rows):
    return {k: round(mean(x[k] for x in rows), 6) for k in rows[0]}


def oracle(x, target, budget, fee=0):
    """Keep the last supported forecast on off-grid signals, with the miss counted."""

    def observe(k):
        return band(target[k], x["anchor"][k], x["prior"]["R"] * 0.01)

    plan = investigate(x, observe, budget=budget, costs=dict.fromkeys(FIELDS, fee))
    paid = plan["spent"]

    cache = {(): reason(x)}

    def replay(keys):
        accepted = cache[()]["forecast"]
        seen = {}
        miss = 0
        for k in keys:
            seen[k] = observe(k)
            signature = tuple(sorted(seen.items()))
            if signature not in cache:
                cache[signature] = reason(x, observed=seen)
            w = cache[signature]
            if w["forecast"] is None:
                miss = 1
            else:
                accepted = w["forecast"]
        return dict(
            **numeric(accepted, target, x["prior"]["R"]), off_grid=miss, paid=paid
        )

    order = [item["field"] for item in plan["trace"]]
    return {
        "adaptive": replay(order),
        "fixed": replay(FIELDS[:paid]),
        "permutation_mean": summarize([replay(a[:paid]) for a in permutations(FIELDS)]),
        "order": order,
    }


def paired_effect(values):
    """Exploratory issuer bootstrap. Positive means less loss with assistance."""
    rng = Random(19298)
    n = len(values)
    boot = sorted(sum(rng.choices(values, k=n)) / n for _ in range(10000))
    return dict(
        **comparison(values),
        mean_improvement=round(mean(values), 6),
        percentile_95=[round(boot[i], 6) for i in (249, 9749)],
        after_removing_best=round((sum(values) - max(values)) / (n - 1), 6),
    )


def study(folder=None):
    with (ARCHIVE / "forecasts.csv").open() as handle:
        rows = list(DictReader(handle))
    result = {}
    if folder:
        mapping = {v: k for k, v in read(folder / "map.json").items()}
        raw = answers(folder)
    for q in (2, 3):
        folder_q = ARCHIVE / f"q{q}"
        cases = read(folder_q / "plan.json")["cases"]
        archived = read(folder_q / "answers.json")
        scores = defaultdict(list)
        stress = defaultdict(list)
        counts = Counter()
        for company, x in cases.items():
            base = reason(x)
            alt = base["counterexample"]
            counts["counterexample"] += bool(alt)
            counts["same_revenue_reversal"] += bool(
                alt and alt["same_revenue"] and alt["reversal"]
            )
            predictions = {
                "mechanical": x["anchor"],
                "engine": base["forecast"],
                "archive": archived[f"Astra-{company}-direct"],
                "economic": archived[f"Astra-{company}-economic"],
            }
            if q == 2 and folder:
                for arm in ("direct", "assisted"):
                    v = raw[mapping[company]][arm]
                    predictions[arm] = v if valid(v) else None
            selected = [r for r in rows if r["ticker"] == company and int(r["q"]) == q]
            levels = {tuple(float(r["actual_" + k]) for k in "RCEO") for r in selected}
            if len(levels) != 1:
                raise ValueError("ambiguous reported target")
            y = check(dict(zip("RCEO", levels.pop())))
            for method, p in predictions.items():
                scores[method].append(numeric(p, y, x["prior"]["R"]) if p else None)
            for b, c in ((1, 0), (2, 0), (2, 0.1)):
                run = oracle(x, y, b, c)
                stress[f"budget_{b}_fee_{c}"].append(run)
        report = {}
        for arm, values in scores.items():
            valid_rows = [row for row in values if row is not None]
            report[arm] = {
                "n": len(values),
                "invalid": len(values) - len(valid_rows),
                "mean_loss": summarize(valid_rows)["loss"] if valid_rows else None,
                "joint": sum(r["joint"] for r in valid_rows),
            }
        if q == 2 and folder and all(scores["assisted"]) and all(scores["direct"]):
            report["paired_assisted_loss_improvements"] = paired_effect(
                [
                    a["loss"] - b["loss"]
                    for a, b in zip(scores["direct"], scores["assisted"])
                ]
            )
        result[f"q{q}"] = {
            "counts": dict(counts),
            "point": report,
            "simulation": {
                k: {
                    a: summarize([u[a] for u in trials])
                    for a in ("adaptive", "fixed", "permutation_mean")
                }
                for k, trials in stress.items()
            },
        }
    return result
