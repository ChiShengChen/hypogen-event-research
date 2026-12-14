"""Train/test shift, capacity slack and dimensionality experiments on a CPU."""

import csv
from itertools import permutations
from pathlib import Path
import sys

import numpy as np

from policy import Policy, capacity, depth, evaluate
from bounds import profile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pilot import code_depth, support


def write(name, rows):
    rows = list(rows)
    with Path("results", name + ".csv").open("w") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    k: round(float(v), 9) if isinstance(v, (float, np.floating)) else v
                    for k, v in row.items()
                }
            )


def kernel(K, m):
    # Integer proxy for a decreasing power law around m, with scale fixed to 1.
    return 10**12 // (1 + np.abs(np.arange(1, K + 1) - m)) ** 2


def laws(K):
    v = np.arange(1, K + 1)

    def bell(m):
        w = 1.0 / (1 + np.abs(v - m)) ** 2
        return w / w.sum()

    return dict(
        small=bell(1),
        middle=bell((K + 1) // 2),
        mixture=(bell(K // 4) + bell(3 * K // 4)) / 2,
        flat=np.ones(K) / K,
    )


def lengths(policy, x):
    return np.fromiter((evaluate(policy, t) for t in x), int, len(x))


def shift(repeats=30):
    h = 12
    K, v, r, j, n, overhead, x, _ = support(h)
    x = x.tolist()
    # i.i.d. level followed by uniform winner/loser order. Global sign is immaterial.
    distributions = {k: np.repeat(p / 6, 6) for k, p in laws(K).items()}
    prior = kernel(K, 1)
    base = lengths(Policy(3, K, h), x)
    fixed = lengths(Policy(3, K, h + 1, prior), x)
    for idx, (src, p) in enumerate(distributions.items()):
        rng = np.random.default_rng(10427 + idx)
        for rep in range(repeats):
            events = rng.choice(len(v), size=1024, p=p)
            train, val = events[:768], events[768:]
            hist = np.bincount(v[train] - 1, minlength=K)
            center = int(np.median(v[train]))
            fitted = kernel(K, center)
            joint = np.bincount(n * r[train] + j[train], minlength=3 * n).reshape(3, n)
            oldslot = (
                np.stack([code_depth(a, 2 ** (h - 2)) for a in joint])[r, j] + overhead
            )
            # All candidates are fitted without any validation or target observations.
            pool = dict(
                base=base,
                preset=fixed,
                median=lengths(Policy(3, K, h + 1, fitted), x),
                counts=lengths(Policy(3, K, h + 1, hist), x),
                add_one=lengths(Policy(3, K, h + 1, hist + 1), x),
                pilot=oldslot,
            )
            selected = min(pool, key=lambda k: pool[k][val].mean())
            pool["validation"] = pool[selected]
            if max(c.max() for c in pool.values()) > h + 1:
                raise ValueError("budget violation")
            for tgt, q in distributions.items():
                means = {k: float(q @ y) for k, y in pool.items()}
                yield dict(
                    train=src,
                    test=tgt,
                    trial=rep,
                    selected=selected,
                    peak=int(pool[selected].max()),
                    **means
                )


def aggregate(rows):
    for train in laws(1365):
        for test in laws(1365):
            matches = [r for r in rows if r["train"] == train and r["test"] == test]
            means = {k: np.mean([r[k] for r in matches]) for k in list(matches[0])[5:]}
            yield dict(
                train=train,
                test=test,
                **means,
                val_sd=np.std([r["validation"] for r in matches], ddof=1),
                max_peak=max(r["peak"] for r in matches)
            )


def grid(n, K):
    return [
        [v if i == w else v - 1 if i == l else 0 for i in range(n)]
        for v in range(1, K + 1)
        for w, l in permutations(range(n), 2)
    ]


def budgets():
    # Change the number of spare levels before changing the depth.
    for K in [1365, 1364, 1362, 1350, 1302, 1110, 854, 683]:
        h = depth(3, K)
        x = grid(3, K)
        for b in (h, h + 1, h + 2):
            for name, p in laws(K).items():
                w = np.rint(10**12 * p).astype(np.int64)
                costs = lengths(Policy(3, K, b, w), x)
                S = 2**b - 3 * K
                L = b - p @ np.log2(1 + S * p)
                avg = np.repeat(p / 6, 6) @ costs
                cert = profile(3, b, p)
                assert cert["lower"] <= avg + 1e-7 and avg <= cert["upper"] + 1e-6
                yield dict(
                    K=K,
                    budget=b,
                    spare=S,
                    law=name,
                    lower=cert["lower"],
                    upper=cert["upper"],
                    L=L,
                    mean=avg,
                    peak=int(costs.max()),
                    shortest=int(costs.min()),
                )


def dimensions():
    for n in [3, 4, 5, 6, 8, 12, 16]:
        h = (n - 1) + 7
        K = capacity(n, h)
        x = grid(n, K)
        p = laws(K)["small"]
        a = lengths(Policy(n, K, h), x)
        b = lengths(Policy(n, K, h + 1, kernel(K, 1)), x)
        mass = np.repeat(p / (n * (n - 1)), n * (n - 1))
        steps = np.array(
            [
                next(
                    d
                    for d in range(h, (n - 1) - 1, -(n - 1))
                    if capacity(n, d - (n - 1)) < v
                )
                for v in range(1, K + 1)
            ]
        )
        floor = h - p @ steps + 1
        assert mass @ a >= floor - 1e-8
        yield dict(
            n=n,
            K=K,
            h=h,
            worlds=2 * n + 2 * n * (n - 1) * (K - 1),
            prefix_floor=floor,
            base=mass @ a,
            weighted=mass @ b,
            peak=int(b.max()),
        )


if __name__ == "__main__":
    write("dimensions", dimensions())
    write("budgets", budgets())
    trials = list(shift())
    write("trials", trials)
    write("shift", aggregate(trials))
