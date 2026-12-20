"""Evaluate answer sets separately from the answers actually selected."""

from collections import Counter
from statistics import mean, median

from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r3.score import flip, holm
from research.hypogen2.reasoning_r3.sources import truth
from research_app.hypothesis_generation import SIZE, joint
from research_app.reasoning_rank import loss

ARMS = ("r3", "simple", "pilot", "r4")
OBJECTIVES = ("hit", "error")


def evaluate(menu, actual, base):
    if menu is None or actual is None:
        return {
            "covered": 0,
            "closest_joint": 0,
            "best_loss": None,
            "qualified": [],
            "best": [],
            "errors": {},
            **{k: {"hit": 0, "joint": 0, "loss": None} for k in OBJECTIVES},
        }
    cards = menu["candidates"]
    if len(cards) != SIZE or not set(menu["picks"].values()) <= set(cards):
        raise ValueError("inconsistent menu or selection")
    costs = {n: loss(c["forecast"], actual, base) for n, c in cards.items()}
    qualified = sorted(
        n for n, c in cards.items() if joint(c["forecast"], actual, base)
    )
    minimum = min(costs.values())
    best = sorted(k for k, v in costs.items() if (v - minimum) * base / 50 <= 1e-6)
    out = {
        "covered": int(bool(qualified)),
        "closest_joint": int(bool(set(best) & set(qualified))),
        "best_loss": minimum,
        "qualified": qualified,
        "best": best,
        "errors": costs,
    }
    for a in OBJECTIVES:
        n = menu["picks"][a]
        out[a] = {"hit": int(n in best), "joint": int(n in qualified), "loss": costs[n]}
    return out


def avg(xs):
    return round(mean(xs), 7) if xs else None


def aggregate(items):
    valid = [i for i in items if i["best_loss"] is not None]
    losses = [i["best_loss"] for i in valid]
    out = {
        "n": len(items),
        "scored": len(valid),
        "joint": sum(i["covered"] for i in items),
        "closest_joint": sum(i["closest_joint"] for i in items),
        "best_loss": avg(losses),
        "median_best": round(median(losses), 7) if valid else None,
        "ties": sum(len(i["best"]) > 1 for i in items),
    }
    for a in OBJECTIVES:
        out[a] = {
            "first": sum(i[a]["hit"] for i in items),
            "joint": sum(i[a]["joint"] for i in items),
            "loss": avg([i[a]["loss"] for i in valid]),
            "regret": avg([i[a]["loss"] - i["best_loss"] for i in valid]),
        }
    return out


def paired(items, primary):
    pairs = [(r["r4"], r["r3"]) for r in items]
    valid = [
        (a, b)
        for a, b in pairs
        if a["best_loss"] is not None and b["best_loss"] is not None
    ]
    delta = [a["covered"] - b["covered"] for a, b in pairs]
    gains = [b["best_loss"] - a["best_loss"] for a, b in valid]
    cover = effect(delta)
    reduction = effect(gains)
    if reduction:
        reduction["sign_p"] = reduction.pop("p")
        reduction["p"] = flip(gains)
    out = {"joint": cover, "best_reduction": reduction}
    if primary:
        out["holm_joint"], out["holm_loss"] = holm(
            cover["p"] if cover else None, reduction["p"] if reduction else None
        )
    for a in OBJECTIVES:
        out[a + "_reduction"] = effect([b[a]["loss"] - x[a]["loss"] for x, b in valid])
        out[a + "_joint"] = effect([x[a]["joint"] - b[a]["joint"] for x, b in pairs])
    return out


def score(root):
    audit = read(root / "audit.json")
    selected = {r["cik"]: r["ticker"] for r in audit if r["status"] == "eligible"}
    summary = {"screen": dict(Counter(r["status"] for r in audit))}
    details = {}
    for q in (2, 3):
        predictions = read(root / f"q{q}.json")
        targets = read(root / f"targets{q}.json")
        if (
            not selected
            or set(predictions) != set(selected)
            or set(targets) != set(selected)
        ):
            raise ValueError("roster changed")
        rows = []
        for c, ticker in sorted(selected.items()):
            pred = predictions[c]
            y = targets[c]
            actual = truth({f"2026Q{q}": y}, 2026, q)
            if y and not actual:
                raise ValueError("late result")
            results = {
                a: evaluate(
                    pred["menus"][a] if pred else None,
                    actual,
                    pred["base"] if pred else None,
                )
                for a in ARMS
            }
            rows.append({"cik": c, "ticker": ticker, "results": results})
        details[f"q{q}"] = rows
        items = [row["results"] for row in rows]
        viable = [i for i in items if i["r4"]["best_loss"] is not None]
        summary[f"q{q}"] = {
            "roster": len(rows),
            "scored": len(viable),
            "missing_prediction": sum(not x for x in predictions.values()),
            "missing_target": sum(not y for y in targets.values()),
            "metrics": {a: aggregate([i[a] for i in items]) for a in ARMS},
            "paired": paired(items, q == 2),
            "r4_qualified": dict(
                Counter(n for i in viable for n in i["r4"]["qualified"])
            ),
            "r4_unique": dict(
                Counter(
                    i["r4"]["qualified"][0]
                    for i in viable
                    if len(i["r4"]["qualified"]) == 1
                )
            ),
            "r4_picks": {
                a: dict(
                    Counter(
                        p["menus"]["r4"]["picks"][a] for p in predictions.values() if p
                    )
                )
                for a in OBJECTIVES
            },
            "lock": digest((root / f"q{q}_lock.json").read_bytes()),
            "targets": digest((root / f"targets{q}.json").read_bytes()),
        }
    return summary, details
