"""Frozen external transfer with actual test labels. Run from this directory."""

from study import SEEDS, SPLITS, joint, backup, features, read, best, fit
from sklearn.datasets import load_digits, load_breast_cancer
from sklearn.model_selection import train_test_split
from sklearn.ensemble import ExtraTreesRegressor
from itertools import product
import numpy as np, csv, gzip, io, time


def fit_all():
    a, k = read("train")
    return [
        [
            fit(a, 4, s),
            fit(a, len(k), s),
            ExtraTreesRegressor(
                n_estimators=96, min_samples_leaf=12, random_state=s, n_jobs=1
            ).fit(a[:, 5:8], a[:, -1]),
        ]
        for s in SEEDS
    ]


def predict(models, x):
    return np.array(
        [
            [
                m.predict(x[:, 1:4] if j == 2 else x[:, : m.n_features_in_])
                for j, m in enumerate(group)
            ]
            for group in models
        ]
    )


def records(ds):
    if ds == "digits":
        z = load_digits()
        x = z.images.reshape(-1, 4, 2, 4, 2).mean((2, 4)).reshape(-1, 16)
        free = [5, 6, 9, 10]
        paid = [j for j in range(16) if j not in free]
    else:
        z = load_breast_cancer()
        x = z.data
        free = [0, 1]
        paid = list(range(2, 14))
    y = z.target
    tr, te = train_test_split(
        np.arange(len(x)), test_size=0.4, random_state=244, stratify=y
    )
    f = x[:, free]
    f = (f - f[tr].mean(0)) / f[tr].std(0)
    thresholds = np.quantile(x[tr][:, paid], [0.2, 0.4, 0.6, 0.8], axis=0).T
    q = (x[:, paid, None] >= thresholds).reshape(len(x), -1).astype(float)
    w = np.eye(len(set(y)))[y]
    for i in te:
        idx = tr[np.argsort(((f[tr] - f[i]) ** 2).sum(1), kind="stable")[:48]]
        yield i, q[idx], np.column_stack(
            [w[idx], np.full(48, 0.6), np.ones(48)]
        ) / 48, q[i], y[i]


def realized(q, r, truth, y, t, b, j, e, rho, c):
    if q < 0:
        paths = [(1.0, t, 0)]
    else:
        paths = []
        for a, d in product([0, 1], repeat=2):
            prob = (1 - rho) * [1 - e, e][a] * [1 - e, e][d] + rho * (a == d) * [
                1 - e,
                e,
            ][a]
            u = int(truth[q]) ^ a
            l = r[u]
            paths.append(
                (
                    prob,
                    b[u, q] if l < 0 else j[u, int(truth[l]) ^ d, q, l],
                    1 + int(l >= 0),
                )
            )
    ret = np.zeros(4)
    for p, v, num in paths:
        pick = best(v[:-1])
        abstain = pick == len(v) - 2
        hit = float(pick == y)
        ret += p * np.array([hit + 0.6 * abstain - c * num, hit, 1.0 - abstain, num])
    return ret


def collect(ds):
    rows = []
    for i, Q, Y, x, y in records(ds):
        for e, rho in SPLITS[1][-1]:
            L = e + (1 - 2 * e) * Q
            t = Y.sum(0)
            yes = L.T @ Y
            b = np.stack([t - yes, yes])
            j = joint((t, b, Q, L, Y), e, rho)
            for c in SPLITS[1][-2]:
                f = features(t, b, c, e, rho)
                r = backup(t, b, j, c)
                v = realized(r[0], r[4:6], x, y, t, b, j, e, rho, c)
                u = realized(r[1], r[7:9], x, y, t, b, j, e, rho, c)
                rows.append([i, y, *f.values(), *r, *v, *u])
    labels = [
        "id",
        "y",
        *f.keys(),
        "my_q",
        "deep_q",
        "my_expect",
        "deep_expect",
        "my_no",
        "my_yes",
        "my_asks_prior",
        "deep_no",
        "deep_yes",
        "deep_asks_prior",
        "my_net",
        "my_hit",
        "my_cover",
        "my_asks",
        "deep_net",
        "deep_hit",
        "deep_cover",
        "deep_asks",
    ]
    return np.array(rows), labels


def evaluate(ds, models):
    a, labels = collect(ds)
    p = predict(models, a[:, 2:-18])
    with gzip.GzipFile(ds + ".csv.gz", "wb", mtime=0) as gz, io.TextIOWrapper(
        gz
    ) as out:
        tab = csv.writer(out, lineterminator="\n")
        tab.writerow(
            labels
            + [f"{m}_{s}" for s in SEEDS for m in ("confidence", "proposed", "channel")]
        )
        tab.writerows(np.column_stack([a, p.reshape(9, -1).T]))
    gates = np.vstack(
        [np.zeros(len(a)), np.ones(len(a)), a[:, 2] < 0.8, (p > 0.01).mean(0)]
    )
    raw = a[:, -8:-4] + gates[:, :, None] * (a[:, -4:] - a[:, -8:-4])
    raw[:, :, 0] -= 0.01 * gates + 0.001 * (np.arange(6)[:, None] >= 3)
    expected = (
        a[:, -16]
        + gates * (a[:, -15] - a[:, -16] - 0.01)
        - 0.001 * (np.arange(6)[:, None] >= 3)
    )
    delta = (raw[[4], :, 0] - raw[:, :, 0]).reshape(6, -1, 6).mean(2)
    N = delta.shape[1]
    rng = np.random.default_rng(344)
    vals = np.vstack(
        [delta[:, rng.integers(0, N, (100, N))].mean(2).T for _ in range(100)]
    )
    for k, name in enumerate(
        ["myopic", "deep", "v1", "confidence", "proposed", "channel"]
    ):
        yield [
            ds,
            N,
            name,
            *raw[k].mean(0),
            gates[k].mean(),
            expected[k].mean(),
            delta[k].mean(),
            *np.quantile(vals[:, k], [0.025, 0.975]),
        ]


if __name__ == "__main__":
    models = fit_all()
    with open("external.csv", "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "domain cases method net hit coverage asks think predicted_net delta lo hi".split()
        )
        for ds in ("digits", "wdbc"):
            w.writerows(evaluate(ds, models))
            f.flush()
