"""Exploratory cost and alternative router checks. CPU is process time."""

from study import read, SEEDS, scan, joint, backup, features
from sklearn.tree import DecisionTreeRegressor
from sklearn.ensemble import ExtraTreesRegressor
import numpy as np, csv, time, platform
from pathlib import Path

train, k = read("train")
a, _ = read("test")
g = a[:, -1]
price = 0.01
n = a[:, 0]
with np.load("test.npz") as f:
    banks = dict(f)


def sample(row):
    n, i, h = map(int, row[:3])
    x, A, y = [banks[key + str(n)][i].astype(int) for key in ("x", "A", "centers")]
    x = x[(abs(x @ A.T - y[h]) <= 3).all(1)]
    return scan(x, row[6]), row[5], row[6], row[7]


o = [sample(r) for r in a]


def timed(fn, it=3):
    t = []
    for _ in range(it):
        start = time.process_time()
        fn()
        t.append(time.process_time() - start)
    return np.median(t)


def deep():
    for z, c, e, r in o:
        backup(*z[:2], joint(z, e, r), c)


def extract():
    for z, c, e, r in o:
        features(*z[:2], c, e, r)


def cheap(t, b, c, e, rho):
    p = t[:-2]
    one = b[:, :, :-1].max(2).sum(0) - c
    return [
        p.max(),
        c,
        e,
        rho,
        one.max() - max(0.6, p.max()),
        one.max() - np.partition(one, -2)[-2],
    ]


def cheap_all():
    for z, c, e, r in o:
        cheap(*z[:2], c, e, r)


us = 1e6 / len(a)
D = timed(deep) * us
F = timed(extract) * us
C = timed(cheap_all) * us
print("full/features/compact us", D, F, C, flush=True)
with open("costs.csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(
        "model seed fit_s feature_us batch_us single_us full_us rate gain_before_fee gain_locked gain_batch_cpu gain_single_cpu".split()
    )
    for kind, idx, over in [
        ("confidence", list(range(4)), 0),
        ("channel", [1, 2, 3], 0),
        ("proposed", list(range(len(k))), F),
        ("compact", [0, 1, 2, 3, 7, 8], C),
        ("tree", [0, 1, 2, 3, 7, 8], C),
    ]:
        ids = np.array(idx) + 4
        X = train[:, ids]
        Z = a[:, ids]
        for seed in SEEDS:
            m = (
                DecisionTreeRegressor(
                    max_depth=5, min_samples_leaf=40, random_state=seed
                )
                if kind == "tree"
                else ExtraTreesRegressor(
                    n_estimators=96, min_samples_leaf=12, n_jobs=1, random_state=seed
                )
            )
            start = time.process_time()
            m.fit(X, train[:, -1])
            fit_s = time.process_time() - start
            p = m.predict(Z)
            if kind == "proposed":
                assert np.allclose(
                    p,
                    np.loadtxt("predictions.csv", delimiter=",", skiprows=1)[
                        :, SEEDS.index(seed) * 2 + 1
                    ],
                )
            gate = p > price
            batch = timed(lambda: m.predict(Z), 5) * us
            single = (
                timed(lambda: [m.predict(v[None, :]) for v in Z[::45]])
                * 1e6
                / len(Z[::45])
            )
            gain = (gate * (g - price)).mean()
            w.writerow(
                [
                    kind,
                    seed,
                    fit_s,
                    over,
                    batch,
                    single,
                    D,
                    gate.mean(),
                    gain,
                    gain - 0.001,
                    gain - price * (over + batch) / D,
                    gain - price * (over + single) / D,
                ]
            )
            f.flush()
print(platform.platform(), platform.python_version())
