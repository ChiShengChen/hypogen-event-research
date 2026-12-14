"""Fit only on 0:6000, pick a global coefficient on 6000:8000, then score unseen trees."""

import csv, json, time
from pathlib import Path
from itertools import product
import numpy as np
from numpy.polynomial import Polynomial
from . import design as d, learn as l, policy as pol
from ...robust.core import FLIPS

OUT = Path(__file__).parent / "results"


def write(name, rows):
    OUT.mkdir(exist_ok=True)
    with (OUT / (name + ".csv")).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        for row in rows:
            w.writerow(
                {
                    k: round(float(v), 10) if isinstance(v, (float, np.floating)) else v
                    for k, v in row.items()
                }
            )


def summary(method, values, **tags):
    return dict(
        **tags, method=method, n=len(values), **dict(zip(pol.KEYS, values.mean(axis=0)))
    )


def train():
    history, truth, worlds = l.sample()
    learner = l.Learner().fit(history.subset(d.TRAIN), truth[d.TRAIN])
    dev = history.subset(d.DEV)
    w = l.raw_odds(dev.tables)
    scores = np.column_stack(
        [
            pol.score(l.joint(dev, a * w), worlds[d.DEV, 0], d.PRICE)[:, 0]
            for a in d.GRID
        ]
    )
    k = d.choose(scores)
    write(
        "validation",
        [
            dict(multiplier=a, net=scores[:, j].mean(), chosen=int(j == k))
            for j, a in enumerate(d.GRID)
        ],
    )
    return learner, d.GRID[k], history.subset(d.TEST), truth[d.TEST], worlds[d.TEST]


def calibration(e, truth, alpha, confidence):
    observed = l.raw_odds(e.tables)
    label = (l.sign(observed) == l.sign(truth)).astype(float)
    raw = l.confidence(e)
    shuffled = (
        np.random.default_rng(d.SEED + 4)
        .permutation(confidence.ravel())
        .reshape(confidence.shape)
    )
    rows = []
    bins = []
    counts = e.tables.sum(axis=2)
    for k, v in dict(
        normal=raw, logistic=confidence, permuted=shuffled, coin=raw * 0 + 0.5
    ).items():
        for n, r in [(0, 0), *product((8, 32, 128, 512), (1, 4))]:
            take = (
                (counts == n) & (e.copies == r)
                if n
                else np.ones_like(label, dtype=bool)
            )
            rows.append(
                dict(
                    method=k,
                    records=n,
                    copies=r,
                    edges=int(take.sum()),
                    sign_accuracy=label[take].mean(),
                    confidence=v[take].mean(),
                    brier=np.mean((v[take] - label[take]) ** 2),
                    mean_alpha=alpha[take].mean(),
                )
            )
        for b in range(10):
            take = np.minimum((10 * v).astype(int), 9) == b
            if take.any():
                bins.append(
                    dict(
                        method=k,
                        bin=b,
                        edges=int(take.sum()),
                        estimated=v[take].mean(),
                        observed=label[take].mean(),
                    )
                )
    write("calibration", rows)
    write("bins", bins)
    # Averaging over independent sign flips of probability 1/2 makes each sign a coin.
    write(
        "negative_control",
        [
            dict(method=k, brier=np.mean(0.5 * v**2 + 0.5 * (1 - v) ** 2), accuracy=0.5)
            for k, v in dict(
                normal=raw, logistic=confidence, permuted=shuffled, coin=raw * 0 + 0.5
            ).items()
        ],
    )


def sensitivity(actions, worlds):
    x = Polynomial([0.0, 1.0])
    basis = [x ** int(k) * (1 - x) ** (3 - int(k)) for k in FLIPS.sum(axis=1)]
    values = {
        name: np.einsum("nmw,nw->nm", worlds, out[:, :, 0])
        for name, out in actions.items()
    }
    points = []
    crosses = []
    for name, v in values.items():
        avg = v.mean(axis=0)
        poly = sum(
            f * y for f, y in zip(basis, (v - values["independent"]).mean(axis=0))
        )
        roots = [z.real for z in poly.roots() if abs(z.imag) < 1e-8 and 0 < z.real < 1]
        crosses.append(
            dict(
                method=name,
                initial=poly(0),
                end=poly(1),
                roots=" ".join(f"{z:.8f}" for z in sorted(roots)),
            )
        )
        for rate in d.GRID:
            points.append(
                dict(
                    method=name,
                    error=rate,
                    net=sum(f(rate) * y for f, y in zip(basis, avg)),
                    gain=poly(rate),
                )
            )
    write("sensitivity", points)
    write("crossings", crosses)


def main():
    start = time.perf_counter()
    learner, global_alpha, e, truth, worlds = train()
    alpha, probability = learner.predict(e)
    calibration(e, truth, alpha, probability)
    print(
        "Validation choice",
        global_alpha,
        "after",
        time.perf_counter() - start,
        flush=True,
    )
    target = worlds[:, 0]
    assert np.max(abs(l.joint(e, truth) - target)) < 1e-10
    methods = l.distributions(e, alpha, global_alpha)
    perm = (
        np.random.default_rng(d.SEED + 5)
        .permutation(alpha.ravel())
        .reshape(alpha.shape)
    )
    methods["permuted"] = l.joint(e, l.raw_odds(e.tables) * perm)
    methods["commit"] = l.scenarios(e)
    actions = {}
    timings = {}
    for name, p in methods.items():
        clock = time.perf_counter()
        actions[name] = pol.outcome(pol.choose(p, d.PRICE), d.PRICE)
        timings[name] = time.perf_counter() - clock
    clock = time.perf_counter()
    actions["rectangular"] = pol.rectangle(methods["commit"], d.PRICE)
    timings["rectangular"] = time.perf_counter() - clock
    sensitivity(actions, worlds)
    actions["oracle"] = pol.outcome(pol.choose(target, d.PRICE), d.PRICE)
    scores = {k: pol.value(m, target) for k, m in actions.items()}
    assert all(
        (scores["oracle"][:, 0] >= v[:, 0] - 1e-9).all() for v in scores.values()
    )
    primary = d.compare({k: v[:, 0] for k, v in scores.items()})
    report = dict(
        multiplier=global_alpha,
        primary=primary,
        passed=all(r["lo"] > 0 for r in primary.values()),
    )
    print(report, flush=True)
    (OUT / "primary.json").write_text(json.dumps(report, indent=2) + "\n")
    write("summary", [summary(k, v) for k, v in scores.items()])
    write(
        "trees",
        [
            dict(tree=i + 8000, **{k: v[i, 0] for k, v in scores.items()})
            for i in range(len(e.p))
        ],
    )
    failures = []
    for idx in np.argsort(scores["adaptive"][:, 0] - scores["global"][:, 0])[:15]:
        failures.append(
            dict(
                tree=idx + 8000,
                adaptive=scores["adaptive"][idx, 0],
                global_net=scores["global"][idx, 0],
                true_w=" ".join(f"{x:.5f}" for x in truth[idx]),
                raw_w=" ".join(f"{x:.5f}" for x in l.raw_odds(e.tables[idx])),
                alpha=" ".join(f"{x:.5f}" for x in alpha[idx]),
            )
        )
    write("failure_cases", failures)
    fees = []
    for fee in d.FEES:
        current = {
            k: pol.score(p, target, fee) for k, p in methods.items() if k != "permuted"
        }
        current["rectangular"] = pol.rectangle(methods["commit"], fee)
        current["rectangular"] = pol.value(current["rectangular"], target)
        matched = pol.fixed_match(
            methods["adaptive"], target, fee, current["adaptive"][:, 1].mean()
        )
        assert abs(matched[:, 1].mean() - current["adaptive"][:, 1].mean()) < 1e-11
        current["fixed_match"] = matched
        fees.extend(summary(k, v, fee=fee) for k, v in current.items())
    write("fees", fees)
    timings["total"] = time.perf_counter() - start
    print("timing", timings, flush=True)


if __name__ == "__main__":
    main()
