"""V2. All feature code runs before the two-step backup."""

import itertools, time, csv, json, gzip, io
from pathlib import Path
import numpy as np
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.metrics import mean_absolute_error

SEEDS = [11, 29, 47]
SPLITS = [
    (
        [3, 4, 5, 6],
        100,
        [0.01, 0.04, 0.08, 0.12],
        [(0.05, 0), (0.15, 0), (0.15, 0.6), (0.25, 0.6)],
    ),
    ([7, 8, 10], 80, [0.02, 0.06, 0.10], [(0.10, 0.3), (0.20, 0.8)]),
]


def generate(split, n, i):
    rng = np.random.default_rng([20261215, split, n, i])
    x = rng.integers(-4, 5, (512, n))
    while True:
        A = rng.choice([-1, 0, 1] if split else [-1, 1], (2, n))
        if np.linalg.matrix_rank(A) == 2:
            break
    z = x @ A.T
    centers = np.array(
        [z[rng.integers(512)] + rng.integers(-3, 4, 2) for j in range(2)]
    )
    return x, A, centers


def scan(x, e):
    z = abs(x)
    W = z == z.max(1, keepdims=True)
    # columns are expected utilities of each index, abstain and constant mass
    Y = np.column_stack([W, np.full(len(x), 0.6), np.ones(len(x))]) / len(x)
    Q = (z[:, :, None] >= np.arange(1, 5)).reshape(len(x), -1).astype(float)
    L = e + (1 - 2 * e) * Q
    t = Y.sum(0)
    yes = L.T @ Y
    b = np.stack([t - yes, yes])
    return t, b, Q, L, Y


def bound(b, e, rho):
    # Conditional on first reply and world, second has both bit probabilities >= floor.
    f = (1 - rho) * e
    vals = np.partition(b[:, :, :-1], -2, axis=2)
    total = vals[:, :, -2:].sum(2)
    return np.maximum(
        vals[:, :, -1], f * total + (1 - 2 * f) * np.minimum(b[:, :, -1], total)
    )


def features(t, b, c, e, rho):
    p = t[:-2]
    stop = t[:-1].max()
    branch = b[:, :, :-1].max(2)
    one = branch.sum(0) - c
    mass = b[:, :, -1]
    upper = np.maximum(branch, bound(b, e, rho) - c * mass).sum(0) - c
    f = dict(hit=p.max(), price=c, flip=e, rho=rho)
    f.update(
        runner=np.partition(p, -2)[-2],
        disp=p.std(),
        sumhit=p.sum(),
        upside=one.max() - stop,
        lead=one.max() - np.partition(one, -2)[-2],
        spacing=one.std(),
        paid=(one > stop + 1e-12).mean(),
        boundgap=max(0.0, upper.max() - max(stop, one.max())),
        flips=(b[0, :, :-1].argmax(1) != b[1, :, :-1].argmax(1)).mean(),
    )
    for lab, v in [
        ("branch", branch / mass),
        ("balance", mass.min(0)),
        ("net", one - stop),
        ("upper", upper - stop),
        (
            "margin",
            (
                np.sort(b[:, :, :-1], axis=2)[:, :, -1]
                - np.sort(b[:, :, :-1], axis=2)[:, :, -2]
            )
            / mass,
        ),
    ]:
        f.update(
            {
                lab + "_" + k: fn(v)
                for k, fn in [
                    ("low", np.min),
                    ("mean", np.mean),
                    ("high", np.max),
                    ("std", np.std),
                ]
            }
        )
    return f


def joint(scan_result, e, rho):
    t, b, Q, L, Y = scan_result
    # Independent and common-flip mixture. Last output is branch probability.
    sign = 2 * Q - 1

    def cross(D):
        return ((D.T[:, None, :] * Y.T[None, :, :]) @ D).transpose(0, 2, 1)

    yy = cross(L) + rho * e * (1 - e) * cross(sign)
    return np.array(
        [
            [t - b[1, :, None] - b[1, None, :] + yy, b[1, None, :] - yy],
            [b[1, :, None] - yy, yy],
        ]
    )


def best(v):
    return np.argmax(np.round(v, 12), axis=-1)


def backup(t, b, j, c):
    stop = t[:-1].max()
    term = b[:, :, :-1].max(2)
    now = best(np.r_[stop, term.sum(0) - c]) - 1
    after = j[:, :, :, :, :-1].max(4).sum(1) - c * b[:, :, -1, None]
    cand = np.concatenate([term[:, :, None], after], axis=2)
    second = best(cand) - 1
    deep = np.r_[stop, cand.max(2).sum(0) - c]
    opt = best(deep) - 1

    def path(q):
        if q < 0:
            return [-1, -1, 0.0]
        return [*second[:, q], 1.0 + b[:, q, -1] @ (second[:, q] >= 0)]

    return [now, opt, deep[now + 1], deep[opt + 1], *path(now), *path(opt)]


def enumerate_split(split):
    dims, count, prices, noise = SPLITS[split]
    rows = []
    raw = {}
    for n in dims:
        arrays = [generate(split, n, i) for i in range(count)]
        for lab, v in zip(["x", "A", "centers"], zip(*arrays)):
            raw[lab + str(n)] = np.array(v, dtype=np.int8)
        for i, (x, A, centers) in enumerate(arrays):
            for h, y in enumerate(centers):
                s = x[(abs(x @ A.T - y) <= 3).all(1)]
                for e, rho in noise:
                    o = scan(s, e)
                    feats = [features(*o[:2], c, e, rho) for c in prices]
                    j = joint(o, e, rho)
                    for c, f in zip(prices, feats):
                        r = backup(*o[:2], j, c)
                        g = max(0.0, r[3] - r[2])
                        assert g <= f["boundgap"] + 1e-10
                        rows.append([n, i, h, len(s), *f.values(), *r, g])
    np.savez_compressed(["train", "test"][split] + ".npz", **raw)
    keys = [
        "n",
        "matrix",
        "obs",
        "support",
        *f.keys(),
        "myopic_q",
        "deep_q",
        "myopic",
        "deep",
        "my_no",
        "my_yes",
        "my_asks",
        "dp_no",
        "dp_yes",
        "dp_asks",
        "gain",
    ]
    with gzip.GzipFile(
        ["train", "test"][split] + ".csv.gz", "wb", mtime=0
    ) as gz, io.TextIOWrapper(gz) as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(keys)
        w.writerows(rows)
    return np.array(rows), list(f.keys())


def read(split):
    with gzip.open(split + ".csv.gz", "rt") as f:
        keys = f.readline().strip().split(",")
        a = np.loadtxt(f, delimiter=",")
    return a, keys[4:-11]


def fit(train, k, seed):
    return ExtraTreesRegressor(
        n_estimators=96, min_samples_leaf=12, random_state=seed, n_jobs=1
    ).fit(train[:, 4 : 4 + k], train[:, -1])


def main():
    train, keys = enumerate_split(0)
    models = []
    for seed in SEEDS:
        models.append([fit(train, k, seed) for k in (4, len(keys))])
    test, keys2 = enumerate_split(1)
    assert keys == keys2
    preds = np.column_stack(
        [m.predict(test[:, 4 : 4 + m.n_features_in_]) for pair in models for m in pair]
    )
    np.savetxt(
        "predictions.csv",
        preds,
        delimiter=",",
        header=",".join(f"{k}_{s}" for s in SEEDS for k in ["confidence", "proposed"]),
        comments="",
        fmt="%.16g",
    )
    print(
        "train/test",
        train.shape,
        test.shape,
        "gross",
        test[:, -1].mean(),
        "headroom",
        np.maximum(test[:, -1] - 0.01, 0).mean(),
        flush=True,
    )


if __name__ == "__main__":
    main()
