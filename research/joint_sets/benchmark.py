"""Exact model-based expectations with two paid observations at most. No model calls."""

import csv
import itertools
import json
from pathlib import Path
from random import Random
from statistics import mean

from research_app.joint import Instrument, Influence, Plan, Optimizer, moments, EPS
from .demo import replay

HERE = Path(__file__).resolve().parent


def generate(seed=20261215):
    rng = Random(seed)
    for i in range(96):
        n = 4
        cards = [
            dict(
                id=str(j),
                quality=rng.choice([0.6, 0.8, 1.0]),
                stance=["bull", "base", "bear", "bull"][j],
                evidence_ids=[str(rng.randrange(3))],
            )
            for j in range(n)
        ]
        kind = ["independent", "linked", "uninformative", "expensive"][i % 4]
        edges = (
            []
            if kind == "independent"
            else [
                Influence(
                    parent=str(rng.randrange(j)),
                    child=str(j),
                    odds_ratio=rng.choice([0.1, 0.25, 4, 10]),
                )
                for j in range(1, n)
            ]
        )
        instruments = [
            Instrument(
                id=str(j),
                prior=rng.choice([0.12, 0.25, 0.5, 0.7, 0.85]),
                reliability=(
                    0.5 if kind == "uninformative" else rng.choice([0.65, 0.8, 0.95])
                ),
                availability=rng.choice([0.7, 0.9, 1.0]),
                cost=4 if kind == "expensive" else rng.choice([0.03, 0.08, 0.14]),
            )
            for j in range(n)
        ]
        plan = Plan(
            instruments=instruments,
            edges=edges,
            depth=2,
            budget=8 if kind == "expensive" else 0.28,
            size=2,
        )
        yield i, kind, Optimizer(plan, cards)


def evaluate(model):
    start = moments(model.prior)
    indices = tuple(range(len(model.q)))

    # A fixed policy pays for all planned observations, irrespective of outcomes.
    def fixed(m, qs):
        if not qs:
            return model.best(m)["utility"]
        i = qs[0]
        return (
            sum(p * fixed(n, qs[1:]) for _, p, n in model.branches(m, i))
            - model.q[i].cost
        )

    fixed_value, count = max(
        (fixed(start, qs), -len(qs))
        for k in range(3)
        for qs in itertools.combinations(indices, k)
        if sum(model.q[i].cost for i in qs) <= model.plan.budget + EPS
    )

    def adaptive(m, available, cash, remaining, depth):
        if not remaining:
            return model.best(m)["utility"], 0.0
        policy = model.policy(m, available, cash, min(depth, remaining))
        if policy["action"] == "stop":
            return policy["stop"]["utility"], 0.0
        i = model.ids.index(policy["next_id"])
        price = model.q[i].cost
        v, num = -price, 1.0
        for _, p, n in model.branches(m, i):
            x, c = adaptive(
                n,
                tuple(j for j in available if j != i),
                cash - price,
                remaining - 1,
                depth,
            )
            v += p * x
            num += p * c
        return v, num

    one, n1 = adaptive(start, indices, model.plan.budget, 2, 1)
    two, n2 = adaptive(start, indices, model.plan.budget, 2, 2)
    base = model.best(start)["utility"]
    assert abs(two - model.policy(start, indices, model.plan.budget)["value"]) < 1e-9
    assert two + 1e-9 >= max(fixed_value, one, base)
    return dict(
        stop=base,
        fixed=fixed_value,
        greedy=one,
        adaptive=two,
        fixed_questions=-count,
        greedy_questions=n1,
        adaptive_questions=n2,
    )


if __name__ == "__main__":
    replay()
    rows = []
    for i, kind, m in generate():
        values = evaluate(m)
        rows.append(
            dict(case=i, network=kind, **{k: round(v, 10) for k, v in values.items()})
        )
    with (HERE / "cases.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for kind in ["independent", "linked", "uninformative", "expensive", "all"]:
        group = [x for x in rows if kind == "all" or x["network"] == kind]
        summary[kind] = {k: round(mean(x[k] for x in group), 7) for k in values}
        summary[kind].update(
            n=len(group),
            beats_fixed=sum(x["adaptive"] > x["fixed"] + 1e-8 for x in group),
            beats_greedy=sum(x["adaptive"] > x["greedy"] + 1e-8 for x in group),
        )
    print(summary)
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
