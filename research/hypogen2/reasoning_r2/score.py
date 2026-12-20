"""Issuer-paired scoring. This file is not read by any respondent or judge."""

from collections import Counter
from math import comb
from random import Random
from statistics import mean

from research_app.reasoning_rank import loss

from .blind import collect
from .packets import ARMS, count, materials
from .sources import adjudicate, digest, put, read


def signs(delta):
    won = sum(x > 0 for x in delta)
    lost = sum(x < 0 for x in delta)
    n = won + lost
    p = 2 * sum(comb(n, i) for i in range(min(won, lost) + 1)) / 2**n
    return {"wins": won, "ties": len(delta) - n, "losses": lost, "p": min(1.0, p)}


def effect(values):
    if not values:
        return None
    rng = Random(4402)
    n = len(values)
    boot = sorted(sum(rng.choices(values, k=n)) / n for _ in range(10000))
    return dict(
        **signs(values),
        mean=round(mean(values), 7),
        interval=[round(boot[j], 7) for j in (249, 9749)],
        omit_best=round((sum(values) - max(values)) / (n - 1), 7) if n > 1 else None,
    )


def evaluate(item, actual, base):
    ranking = item["ranking"]
    choices = {n: x["forecast"] for n, x in ranking["cards"].items()}
    cost = {}
    best = []
    if actual is not None:
        y = actual["level"]
        cost = {
            n: abs(v["R"] - y["R"]) + abs(v["O"] - y["O"]) for n, v in choices.items()
        }
        best = [n for n in choices if cost[n] - min(cost.values()) <= 1e-6]

    def result(n):
        if n is None or actual is None:
            return {"method": n, "hit": 0, "joint": 0, "loss": None}
        x = choices[n]
        joint = (
            abs(x["R"] - y["R"]) <= 0.03 * base and abs(x["O"] - y["O"]) <= 0.02 * base
        )
        return {
            "method": n,
            "hit": int(n in best),
            "joint": int(joint),
            "loss": loss(x, y, base),
        }

    return best, result


def summarize(rows):
    out = {}
    for method in rows[0]:
        group = [row[method] for row in rows]
        observed = [x["loss"] for x in group if x["loss"] is not None]
        out[method] = {
            "n": len(rows),
            "scored": len(observed),
            "first": sum(x["hit"] for x in group),
            "joint": sum(x["joint"] for x in group),
            "mean_loss": round(mean(observed), 7) if observed else None,
        }
    pairs = [(x["expected"], x["robust"]) for x in rows]
    difference = [b["hit"] - a["hit"] for a, b in pairs]
    gains = [
        a["loss"] - b["loss"]
        for a, b in pairs
        if a["loss"] is not None and b["loss"] is not None
    ]
    out["paired"] = {
        "first": effect(difference),
        "loss_reduction": effect(gains),
        "switches": sum(a["method"] != b["method"] for a, b in pairs),
        "joint": signs([b["joint"] - a["joint"] for a, b in pairs]),
    }
    return out


def quality(marks):
    first, second = marks
    results = {}
    for arm in ARMS:
        totals = [sum(sum(v[k][arm]) for v in marks) for k in first]
        results[arm] = {
            "mean_of_3": mean(totals) / 2,
            "axes": [sum(v[k][arm][i] for v in marks for k in first) for i in range(3)],
        }
    results["paired"] = signs(
        [sum(sum(v[k]["robust"]) - sum(v[k]["expected"]) for v in marks) for k in first]
    )
    results["disagreements"] = sum(
        i != j for k in first for a in ARMS for i, j in zip(first[k][a], second[k][a])
    )
    results["axis_total_per_arm"] = len(first) * 2
    results["bits_compared"] = len(first) * 6
    return results


def run(root, *, open_targets=False):
    predictions, replies, usage, marks, checks = collect(root)
    audit = read(root / "audit.json")
    inputs = read(root / "inputs.json")
    roster = {a["cik"]: a for a in audit}
    if open_targets:
        put(root / "targets.json", adjudicate(root / "edgar", audit))
    outcomes = read(root / "targets.json")
    if set(outcomes) != set(inputs):
        raise ValueError("missing or extra outcome key")
    details = []
    for k, p in predictions.items():
        cik = p["cik"]
        source = roster[cik]
        actual = outcomes[cik]
        best, assess = evaluate(p, actual, inputs[cik]["2025Q2"]["level"]["R"])
        picks = p["ranking"]["picks"]
        methods = {a: assess(n) for a, n in picks.items()}
        for n in ("r1", "carry", "seasonal", "recent", "growth", "damped"):
            methods[n] = assess(n)
        row = {
            "id": k,
            "cik": cik,
            "ticker": source["ticker"],
            "strict": source["strict"],
            "best": best,
            "automatic": methods,
        }
        if k in replies["expected"]:
            row["writers"] = {
                a: assess(p["key"][replies[a][k][0]] if replies[a][k] else None)
                for a in ARMS
            }
            row["grades"] = [m[k] for m in marks]
        details.append(row)
    stats = {
        "cohort": dict(
            Counter(x["status"] for x in audit),
            total=len(audit),
            missing_outcomes=sum(y is None for y in outcomes.values()),
            best_ties=sum(len(row["best"]) > 1 for row in details),
        ),
        "ballot": quality(marks),
        "controls": checks,
        "usage": usage,
        "packet_tokens": [count(x) for x in materials(predictions)],
    }
    for arm in ("automatic", "writers"):
        subset = [d for d in details if arm in d]
        strict = [d[arm] for d in subset if d["strict"]]
        stats[arm] = summarize([d[arm] for d in subset])
        stats[arm + "_strict"] = summarize(strict) if strict else None
    stats["same32"] = summarize([d["automatic"] for d in details if "writers" in d])
    stats["agreement"] = {
        a: sum(
            d["automatic"][a]["method"] == d["writers"][a]["method"]
            for d in details
            if "writers" in d
        )
        for a in ARMS
    }
    ps = sorted((stats[a]["paired"]["first"]["p"], a) for a in ("automatic", "writers"))
    low = min(1.0, 2 * ps[0][0])
    stats["holm"] = {ps[0][1]: low, ps[1][1]: max(low, ps[1][0])}
    stats["seals"] = {
        name: digest((root / name).read_bytes())
        for name in (
            "pre.json",
            "response_lock.json",
            "ballot_lock.json",
            "targets.json",
            "tickers.json",
        )
    }
    return stats, details
