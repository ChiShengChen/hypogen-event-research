"""B0–B3. Run at the repository root with python -m research.joint_sets.robust.simulate."""

import csv
from pathlib import Path
from random import Random
import numpy as np
from research_app.joint import Influence, Instrument, Plan, Optimizer, moments
from .core import Check, Problem, family, intercept, beliefs, FLIPS, METRICS

HERE = Path(__file__).resolve().parent
METHODS = ("random", "quota", "I", "N", "S", "R")
SEED = 140015
N = 1000


def write(filename, rows):
    with (HERE / filename).open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def draw(rng):
    cards = [
        dict(
            id=str(j),
            quality=rng.choice([0.6, 0.8, 1.0]),
            stance=stance,
            evidence_ids=[str(rng.randrange(3))],
        )
        for j, stance in enumerate(["bull", "base", "bear", "bull"])
    ]
    parents = [rng.randrange(j) for j in range(1, 4)]
    odds = [rng.choice([0.1, 0.25, 4.0, 10.0]) for _ in parents]
    p = [rng.choice([0.12, 0.25, 0.5, 0.7, 0.85]) for _ in cards]
    checks = [
        Check(
            j,
            rng.choice([0.65, 0.8, 0.95]),
            rng.choice([0.7, 0.9, 1.0]),
            rng.choice([0.03, 0.08, 0.14]),
        )
        for j in range(4)
    ]
    return cards, parents, odds, p, checks


def original(cards, parents, odds, p, checks):
    """Use the unmodified application to cross-check the nominal controller."""
    base = [p[0]] + [
        intercept(p[parent], p[j], odds[j - 1]) for j, parent in enumerate(parents, 1)
    ]
    qs = [
        Instrument(
            id=str(q.node),
            prior=base[q.node],
            reliability=q.reliability,
            availability=q.availability,
            cost=q.price,
        )
        for q in checks
    ]
    edges = [
        Influence(parent=str(parent), child=str(j), odds_ratio=odds[j - 1])
        for j, parent in enumerate(parents, 1)
    ]
    model = Optimizer(
        Plan(instruments=qs, edges=edges, size=3, budget=0.28, depth=2), cards
    )
    return (
        model.prior,
        model.policy(moments(model.prior), tuple(range(4)), 0.28)["value"],
    )


def fixed(problem, cards, quota):
    pick = [
        j
        for j, g in enumerate(problem.groups)
        if len(g) == 3 and (not quota or len({cards[i]["stance"] for i in g}) == 3)
    ]
    return problem.scores[pick].mean(axis=0)


def trial(rng):
    args = draw(rng)
    cards, parents, odds, p, checks = args
    graphs, independent = family(p, parents, odds)
    task = Problem(cards, checks)
    policies = {k: task.solve(b) for k, b in beliefs(graphs, independent).items()}
    prior, baseline = original(*args)
    assert abs(prior - graphs[0]).max() < 1e-10
    tables = [fixed(task, cards, False), fixed(task, cards, True)] + [
        policies[k].by_world for k in METHODS[2:]
    ]
    # J[method, true mask, metric] sums the realized scores over 16 latent worlds.
    values = graphs @ np.stack(tables)
    nominal = values[METHODS.index("N"), :, 0]
    assert abs(baseline - nominal[0]) < 1e-9
    assert abs(baseline - policies["N"].value) < 1e-9
    # Independent oracle re-plans with each true prior for the regret check only.
    oracle = np.array([task.solve(g).value for g in graphs])
    assert np.min(oracle - values[:, :, 0]) >= -1e-9
    tv = np.sum(abs(graphs - graphs[0]), axis=1) / 2
    width = np.ptp(task.scores[:, :, 0]) + task.budget
    diff = abs(nominal - nominal[0])
    regret = oracle - nominal
    assert (diff <= width * tv + 1e-9).all()
    assert (regret <= 2 * width * tv + 1e-9).all()
    return values, dict(
        nominal_error=abs(baseline - nominal[0]),
        max_tv=max(tv),
        max_regret=max(regret),
        max_bound_fraction=max(regret[1:] / (2 * width * tv[1:])),
        robust_floor=policies["R"].value,
    )


def simulate(n=N):
    rng = Random(SEED)
    audit = []
    results = []
    for i in range(n):
        values, checks = trial(rng)
        results.append(values)
        audit.append(
            dict(tree=i, **{k: round(float(v), 12) for k, v in checks.items()})
        )
    return np.stack(results), audit


def save(data, audit):
    write("audit.csv", audit)
    # Save the eight net outcomes per tree separately to keep files reviewable.
    for j, method in enumerate(METHODS):
        rows = [
            dict(
                tree=i,
                **{
                    f"m{m:03b}": round(float(x), 10)
                    for m, x in enumerate(tree[j, :, 0])
                },
            )
            for i, tree in enumerate(data)
        ]
        write(f"trees_{method}.csv", rows)
    rows = []
    for e in np.linspace(0, 1, 11):
        weights = np.where(FLIPS, e, 1 - e).prod(axis=1)
        assert abs(weights.sum() - 1) < 1e-12
        expected = np.einsum("imk,k->im", data[:, :, :, 0], weights)
        avg = np.einsum("mkj,k->mj", data.mean(axis=0), weights)
        for j, method in enumerate(METHODS):
            delta = expected[:, j] - expected[:, METHODS.index("I")]
            rows.append(
                dict(
                    rate=round(e, 1),
                    policy=method,
                    **{k: round(float(v), 10) for k, v in zip(METRICS, avg[j])},
                    gain_vs_I=round(float(delta.mean()), 10),
                    wins_I=int(sum(delta > 1e-9)),
                    ties_I=int(sum(abs(delta) <= 1e-9)),
                    losses_I=int(sum(delta < -1e-9)),
                )
            )
    write("curve.csv", rows)


if __name__ == "__main__":
    data, audit = simulate()
    save(data, audit)
    print(
        f"{len(data)} trials verified against Hypogen, {len(data)*8} oracle bounds checked."
    )
