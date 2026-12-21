"""Paired program replays. Outcomes are indexed only after an action is chosen."""

from collections import Counter
from itertools import combinations
from statistics import fmean

from research_app.active_contrasts import evaluate, plan
from research_app.source_shift import monitor

from .worlds import GRAPHS, LAWS, SOURCES, make


def avg(seq):
    xs = [x for x in seq if x is not None]
    return round(fmean(xs), 7) if xs else None


def reveal(x, h, k):
    if type(k) != int or not 1 <= k <= len(x["menu"]):
        raise ValueError("invalid action")
    a, b, noise = x["menu"][k - 1]
    return [a, b, h["responses"][k - 1], noise]


def acquired(x, h, actions):
    if len(actions) > 2 or len(set(actions)) != len(actions):
        raise ValueError("at most two distinct actions")
    return x["seen"] + [reveal(x, h, i) for i in actions]


def certificates(result, truth):
    signs = finite = 0
    for item, y in zip(result, truth, strict=True):
        if item["interval"] is None:
            continue
        lo, hi = item["interval"]
        if not lo <= y <= hi:
            raise ValueError("interval excludes the realized effect")
        finite += 1
        if item["sign"] is not None:
            if item["sign"] != int(y > 0):
                raise ValueError("false sign")
            signs += 1
    return {"rate": signs / 2, "finite": finite / 2, "both": int(signs == 2)}


def machine(x, h):
    watch = monitor(x["closed"], x["reports"])
    p = watch["probability"]
    initial = x["seen"]
    menu = x["menu"]

    def select(actions, budget, probability):
        return plan(
            acquired(x, h, actions),
            menu,
            x["deploy"],
            used=actions,
            budget=budget,
            p_high=probability,
        )

    start = select([], 2, p)
    a, b = start["plan"]
    c = select([a], 1, p)["pick"]
    greedy = select([], 1, p)["pick"]
    choices = {
        "fixed": [1, 2],
        "greedy": [greedy, select([greedy], 1, p)["pick"]],
        "commit": [a, b],
        "adaptive": [a, c],
    }
    all_pairs = {}
    for pair in combinations(range(1, len(menu) + 1), 2):
        result = evaluate(acquired(x, h, list(pair)), x["deploy"])
        all_pairs[pair] = certificates(result, h["truth"])
    policies = {name: all_pairs[tuple(sorted(pair))] for name, pair in choices.items()}
    policies["initial"] = certificates(evaluate(initial, x["deploy"]), h["truth"])
    policies["random"] = {
        metric: fmean(row[metric] for row in all_pairs.values())
        for metric in ("rate", "finite", "both")
    }
    best = max(all_pairs, key=lambda k: (all_pairs[k]["rate"], all_pairs[k]["finite"]))
    policies["hindsight"] = all_pairs[best]
    policies["one"] = certificates(
        evaluate(acquired(x, h, [a]), x["deploy"]), h["truth"]
    )
    market = {
        "alert": int(watch["alert"]),
        "suspended": int(watch["mode"] == "defer"),
        "historical": (watch["historical"] - h["context"]) ** 2,
        "monitored": (p - h["context"]) ** 2,
        "vote": (fmean(int(t[-1]) for t in x["reports"].values()) - h["context"]) ** 2,
    }
    return {
        "choices": choices,
        "policies": policies,
        "watch": watch,
        "market": market,
        "changed": int(b != c),
        "law": h["kind"],
        "graph": h["graph"],
        "regime": h["market"],
        "best_pair": list(best),
        "initial_plan": start,
        "after_first": select([a], 1, p),
        "final": evaluate(acquired(x, h, [a, c]), x["deploy"]),
    }


def aggregate(rows):
    def summarize(items):
        return {
            name: {
                m: avg(x["policies"][name][m] for x in items)
                for m in ("rate", "finite", "both")
            }
            for name in items[0]["policies"]
        }

    def traffic(items):
        return {m: avg(x["market"][m] for x in items) for m in items[0]["market"]}

    return {
        "n": len(rows),
        "changed": sum(x["changed"] for x in rows),
        "effects_of_replanning": dict(
            Counter(
                "improved" if d > 0 else "worse" if d < 0 else "same"
                for d in (
                    x["policies"]["adaptive"]["rate"] - x["policies"]["commit"]["rate"]
                    for x in rows
                )
            )
        ),
        "policies": summarize(rows),
        "market": traffic(rows),
        "by_law": {k: summarize([x for x in rows if x["law"] == k]) for k in LAWS},
        "by_graph": {
            k: summarize([x for x in rows if x["graph"] == k]) for k in GRAPHS
        },
        "by_source": {
            k: traffic([x for x in rows if x["regime"] == k]) for k in SOURCES
        },
    }


def repeat(seeds=range(13000, 13030)):
    rows = []
    for seed in seeds:
        public, hidden = make(seed)
        rows.extend(machine(x, hidden[k]) for k, x in public.items())
    return aggregate(rows)
