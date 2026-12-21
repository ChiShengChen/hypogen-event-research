"""Policy baselines for the same two-test menu. Hindsight is an upper bound."""

from itertools import combinations
from statistics import fmean

from research_app.active_contrasts import _add, _edge, constraints, evaluate
from research_app.experiment_partner import evidence, negotiate
from research_app.verified_contrasts import interaction, statuses

from .worlds import LAWS, SHAPES, make


def outcome(x, h, actions):
    readings = [[j, h["responses"][j - 1]] for j in actions]
    rows, _ = evidence(x, readings)
    bounds = [v["interval"] for v in evaluate(rows, x["deploy"])]
    bounds.append(interaction(*bounds))
    for b, y in zip(bounds, h["effects"], strict=True):
        if b is not None and not b[0] <= y <= b[1]:
            raise ValueError("effect excluded")
    labels = statuses(bounds, x["cuts"])
    return {
        "identified": sum(s in ("P", "N") for s in labels) / 3,
        "finite": sum(s != "U" for s in labels) / 3,
    }


def greedy(x):
    d = constraints(x["seen"])
    radius = (d + d.transpose(0, 2, 1)) / 2
    u, v = (int(t, 2) for t in x["deploy"])
    before = [q["interval"] for q in evaluate(x["seen"], x["deploy"])]
    labels = statuses([*before, interaction(*before)], x["cuts"])

    def key(i):
        a, b, e = x["menu"][i - 1]
        low, high = _add(radius, (*_edge(a, b), e))[:, u, v]
        w = [low, high, low + high]
        return (
            sum(t < float("inf") for t in w),
            sum(1 / (1 + t) for s, t in zip(labels, w, strict=True) if s in ("U", "?")),
            sum(1 / (1 + t) for t in w),
        )

    return max(range(1, len(x["menu"]) + 1), key=key)


def simulate(x, h):
    def follow(i):
        return negotiate(x, [[i, h["responses"][i - 1]]])["pick"]

    a, b = negotiate(x, [])["plan"]
    g = greedy(x)
    choices = {
        "fixed": [1, 2],
        "greedy": [g, follow(g)],
        "committed": [a, b],
        "automatic": [a, follow(a)],
    }
    pairs = {p: outcome(x, h, p) for p in combinations(range(1, len(x["menu"]) + 1), 2)}
    choices["hindsight"] = list(
        max(pairs, key=lambda p: (pairs[p]["identified"], pairs[p]["finite"]))
    )
    scores = {k: pairs[tuple(sorted(v))] for k, v in choices.items()}
    scores["random"] = {
        m: fmean(r[m] for r in pairs.values()) for m in ("identified", "finite")
    }
    scores["initial"] = outcome(x, h, [])
    return {"choices": choices, "scores": scores, "shape": h["shape"], "law": h["law"]}


def aggregate(rows):
    def mean(items):
        return {
            a: {
                k: round(fmean(x["scores"][a][k] for x in items), 8)
                for k in ("identified", "finite")
            }
            for a in items[0]["scores"]
        }

    return {
        "n": len(rows),
        "overall": mean(rows),
        "by_shape": {g: mean([v for v in rows if v["shape"] == g]) for g in SHAPES},
        "by_law": {l: mean([v for v in rows if v["law"] == l]) for l in LAWS},
        "replanned": sum(
            r["choices"]["automatic"] != r["choices"]["committed"] for r in rows
        ),
    }


def repeat():
    rows = []
    for seed in range(41000, 41030):
        obs, hidden = make(seed)
        rows.extend(simulate(x, hidden[k]) for k, x in obs.items())
    return aggregate(rows)
