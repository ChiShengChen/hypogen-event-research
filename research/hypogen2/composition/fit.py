"""Fit a small pairwise preference model. Only historical question sets enter fit."""

from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from functools import cache
from pathlib import Path
from random import Random

from research.hypogen2.anticipate import trial as a
from research.hypogen2.rebuild import score as hidden
from research.hypogen2.rival import trial as rival
from research.hypogen2.synthesis import trial as s
from research.hypogen2.synthesis.trial import d, old, probe, setup
from research_app import receipt_composition as engine

HERE = Path(__file__).parent


def batches():
    return {
        "rebuild": [(q, t.c) for q, t in d.trials().items()],
        "probe": [(q, t.c) for q, t in old.trials().items()],
        "synthesis": s.inputs(),
        "anticipate": a.inputs(),
        "rival": rival.inputs(),
    }


def proposals(report, game, trace):
    known = [(d.repair.old._values(x["rows"]), Fraction(x["amount"])) for x in trace]
    _, local = d.repair.propose(report, game, known)
    return engine.expand(
        game.p.fields, known, references=list(game.trees.values()), incumbents=local
    )


def fixed_ledgers(t, q):
    """Two new bills drawn without the clauses, constant across the four worlds."""
    rng = Random(19283 + int(q[1:]))
    names = tuple(t.c["fields"])
    return [
        [{k: str(rng.randint(1, 6)) for k in names} for _ in range(n)] for n in (2, 3)
    ]


def from_fields(t, q, k):
    trace = []
    for rows in fixed_ledgers(t, q):
        trace.append({"rows": rows, "amount": d.answer(t.trees[k], {"rows": rows})})
    known = [(d.repair.old._values(x["rows"]), Fraction(x["amount"])) for x in trace]
    return trace, engine.expand(t.p.fields, known)


def training(job):
    name, q, c = job
    t = d.original.Trial(c, q)
    grid = hidden.bills(q, t)
    examples = []

    def collect(task, w, trace, pool):
        test = cache(hidden.compare(t, w, trace, grid))
        examples.append(
            {
                "task": task,
                "batch": name,
                "notice": q,
                "prior": [test(f)["hit"] for f in pool.prior.selected],
                "previous": pool.previous,
                "targets": [test(x["formula"])["hit"] for x in pool.rows],
                "x": [x["features"] for x in pool.rows],
            }
        )

    for w, k in enumerate(t.ids):
        report, req = setup(t, w)
        game = probe.Planner(report, req)
        row, trace = old.play(game, report, req, t, w, [i for i in t.all if i != w])
        if row["state"] == "conflict":
            collect("recovery", w, trace, proposals(report, game, trace))
        collect("fields", w, *from_fields(t, q, k))
    return examples


def dataset(workers=6):
    jobs = [(b, q, c) for b, group in batches().items() for q, c in group]
    with ProcessPoolExecutor(max_workers=workers) as p:
        return [r for records in p.map(training, jobs) for r in records]


def train(data, penalty=1.0):
    # No scientific Python dependency at inference. Only refitting uses these.
    import numpy as np
    from scipy.optimize import minimize

    names = sorted(next(r for r in data if r["x"])["x"][0])
    diffs = []
    weights = []
    for row in data:
        targets = row["targets"]
        if not any(targets) or all(targets):
            continue
        x = np.array([[v[k] for k in names] for v in row["x"]], dtype=float)
        pos = x[targets]
        neg = x[np.logical_not(targets)]
        block = (pos[:, None] - neg).reshape(-1, len(names))
        diffs.extend(block)
        weights.extend([1 / len(block)] * len(block))
    delta = np.asarray(diffs)
    weights = np.asarray(weights)
    # Normalize differences, give each informative omission one unit of weight.
    scale = np.maximum(0.25, np.sqrt(np.average(delta**2, axis=0, weights=weights)))
    z = delta / scale

    def objective(coefs):
        margins = z @ coefs
        loss = weights @ np.logaddexp(0, -margins) + 0.5 * penalty * (coefs @ coefs)
        grad = penalty * coefs - z.T @ (weights * np.exp(-np.logaddexp(0, margins)))
        return loss, grad

    solution = minimize(
        objective,
        np.zeros(len(names)),
        jac=True,
        method="L-BFGS-B",
        options={"ftol": 1e-13, "maxiter": 500},
    )
    d.require(solution.success, "training failed")
    return {
        k: round(float(v) * 10000)
        for k, v in zip(names, solution.x / scale, strict=True)
    }


def check(data, coefs):
    result = {
        "triggered": len(data),
        "base_first": 0,
        "base_two": 0,
        "pool_before": 0,
        "pool_after": 0,
        "rank_first": 0,
        "rank_two": 0,
        "full_first": 0,
        "full_two": 0,
        "novel_first": 0,
        "lost_first": 0,
        "gained_first": 0,
    }
    for row in data:
        y = row["targets"]
        old = row["previous"]
        base = any(row["prior"][:1])
        result["base_first"] += base
        result["base_two"] += any(row["prior"])
        result["pool_before"] += any(y[:old])
        result["pool_after"] += any(y)
        for arm, n in (("rank", old), ("full", len(y))):
            order = engine.order(row["x"][:n], coefs)
            first = any(y[i] for i in order[:1])
            result[arm + "_first"] += first
            result[arm + "_two"] += any(y[i] for i in order[:2])
        result["novel_first"] += first and not any(y[:old])
        result["lost_first"] += base and not first
        result["gained_first"] += first and not base
    return result


def crosscheck(data, penalty=1.0):
    result = {}
    for b in sorted({r["batch"] for r in data}):
        coefs = train([r for r in data if r["batch"] != b], penalty)
        result[b] = check([r for r in data if r["batch"] == b], coefs)
    return result


def compute(data):
    models = {}
    audit = {}
    for task in ("recovery", "fields"):
        group = [r for r in data if r["task"] == task]
        models[task] = train(group)
        audit[task] = {
            "validation": crosscheck(group),
            "informative": sum(
                any(x["targets"]) and not all(x["targets"]) for x in group
            ),
        }
    return models, audit


if __name__ == "__main__":
    import sys

    result, stats = compute(dataset())
    if "--record" in sys.argv:
        d.write(engine.WEIGHTS, result)
        d.write(HERE / "development.json", stats)
    else:
        d.require(
            result == engine.parameters()
            and stats == d.read(HERE / "development.json"),
            "fit drift",
        )
    print({k: v["informative"] for k, v in stats.items()})
