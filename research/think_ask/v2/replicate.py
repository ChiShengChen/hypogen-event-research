"""Independent fully crossed replication, no test-set retraining."""

import numpy as np, csv, gzip, io
from study import read, SEEDS, generate, scan, joint, backup, features
from external import fit_all, predict
from sklearn.tree import DecisionTreeRegressor
import matplotlib.pyplot as plt
from itertools import product


def main(split=2):
    prefix = "replication" if split == 2 else "challenge"
    models = fit_all()
    tr, keys = read("train")
    idx = [0, 1, 2, 3, 7, 8]
    trees = [
        DecisionTreeRegressor(max_depth=5, min_samples_leaf=40, random_state=s).fit(
            tr[:, np.array(idx) + 4], tr[:, -1]
        )
        for s in SEEDS
    ]
    rows = []
    banks = {}
    for n in (7, 8, 10):
        arrays = [generate(split, n, i) for i in range(60)]
        for key, vals in zip(["x", "A", "centers"], zip(*arrays)):
            banks[key + str(n)] = np.array(vals, dtype=np.int8)
        for i, (x, A, z) in enumerate(arrays):
            for h, y in enumerate(z):
                s = x[(abs(x @ A.T - y) <= 3).all(1)]
                for e, r in product([0.1, 0.2], [0, 0.3, 0.8]):
                    o = scan(s, e)
                    j = joint(o, e, r)
                    for c in [0.02, 0.06, 0.10]:
                        f = features(*o[:2], c, e, r)
                        v = backup(*o[:2], j, c)
                        rows.append([n, i, h, *f.values(), *v])
    np.savez_compressed(prefix + ".npz", **banks)
    a = np.array(rows)
    Z = a[:, 3:-10]
    assert list(f) == keys
    p = predict(models, Z)
    tp = np.array([tree.predict(Z[:, idx]) for tree in trees])
    with gzip.GzipFile(prefix + ".csv.gz", "wb", mtime=0) as gz, io.TextIOWrapper(
        gz
    ) as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            [
                "n",
                "matrix",
                "obs",
                *keys,
                *"my_q deep_q my deep my_no my_yes my_asks deep_no deep_yes deep_asks".split(),
                *[
                    f"{k}_{s}"
                    for s in SEEDS
                    for k in ("confidence", "proposed", "channel")
                ],
                *[f"tree_{s}" for s in SEEDS],
            ]
        )
        w.writerows(np.column_stack([a, p.reshape(9, -1).T, tp.T]))
    my = a[:, -8]
    g = a[:, -7] - my
    gates = np.column_stack(
        [
            np.zeros(len(a)),
            np.ones(len(a)),
            Z[:, 0] < 0.8,
            (p[:, 0] > 0.01).mean(0),
            (p[:, 2] > 0.01).mean(0),
            (tp > 0.01).mean(0),
            (p[:, 1] > 0.01).mean(0),
            g > 0.01,
        ]
    )
    scores = (
        my[:, None]
        + gates * (g[:, None] - 0.01)
        - np.array([0, 0, 0, 1, 1, 1, 1, 0]) * 0.001
    )
    names = "myopic deep v1 confidence channel tree proposed oracle".split()
    if split == 3:
        return Z, scores, names
    d = scores[:, [6]] - scores[:, :6]
    rng = np.random.default_rng(803)
    boot = sum(
        b[rng.integers(60, size=(10000, 60))].mean(1) / 3
        for b in d.reshape(3, 60, 36, 6).mean(2)
    )
    lo, hi = np.quantile(boot, [0.025 / 6, 1 - 0.025 / 6], axis=0)
    with open("replication_summary.csv", "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("policy net think delta lo hi".split())
        for k, name in enumerate(names):
            w.writerow(
                [
                    name,
                    scores[:, k].mean(),
                    gates[:, k].mean(),
                    *([d[:, k].mean(), lo[k], hi[k]] if k < 6 else [""] * 3),
                ]
            )
    with open("regimes.csv", "w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["e", "rho", "cost", *names])
        for e, r, c in product([0.1, 0.2], [0, 0.3, 0.8], [0.02, 0.06, 0.10]):
            mask = (Z[:, 2] == e) & (Z[:, 3] == r) & (Z[:, 1] == c)
            w.writerow([e, r, c, *scores[mask].mean(0)])


if __name__ == "__main__":
    main()
