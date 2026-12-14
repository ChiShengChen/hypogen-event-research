"""Independent integer dynamic program, explicit noise patterns instead of covariance."""

import numpy as np
from study import read
from itertools import product


def solve(x, error, rho, c):
    # probability denominator 10^6
    e, r, p = [int(round(100 * a)) for a in (error, rho, c)]
    q = np.stack(
        [abs(x[:, i]) >= t for i in range(x.shape[1]) for t in range(1, 5)]
    ).astype("int64")
    W = np.column_stack(
        [
            100 * (abs(x) == abs(x).max(1)[:, None]),
            np.full(len(x), 60),
            np.ones(len(x), dtype=int),
        ]
    )
    weights = [100 - e, e]

    def mass(a, b):
        return (100 - r) * weights[a] * weights[b] + 100 * r * (a == b) * weights[a]

    masks = [1 - q, q]
    # partition tables by the two truthful outcomes
    base = np.array(
        [[(u[:, None, :] * W.T[None, :, :]) @ v.T for v in masks] for u in masks]
    )
    deep = np.zeros(len(q), dtype=int)
    greedy = np.zeros_like(deep)
    second = []
    for a in range(2):
        v = [
            sum(base[a ^ i, b ^ j] * mass(i, j) for i, j in product(range(2), repeat=2))
            for b in range(2)
        ]
        leaf = (v[0] + v[1])[:, :, 0]
        now = leaf[:, :-1].max(1)
        after = sum(t[:, :-1].max(1) for t in v) - p * leaf[:, [-1]]
        cand = np.column_stack([now, after])
        second.append(cand.argmax(1) - 1)
        deep += cand.max(1)
        greedy += now
    denom = 10**6 * len(x)
    stop = W.sum(0).max() * 10**6
    d = np.r_[stop, deep - p * denom]
    m = np.r_[stop, greedy - p * denom]
    a, b = m.argmax(), d.argmax()
    return (
        a - 1,
        b - 1,
        d[a] / (100 * denom),
        d[b] / (100 * denom),
        *[s[k - 1] if k else -1 for k in [a, b] for s in second],
    )


if __name__ == "__main__":
    for name in ("test", "train"):
        data, keys = read(name)
        with np.load(name + ".npz") as f:
            banks = dict(f)
        for row in data:
            n, i, h, k = map(int, row[:4])
            x, A, z = [
                banks[key + str(n)][i].astype(int) for key in ("x", "A", "centers")
            ]
            x = x[(abs(x @ A.T - z[h]) <= 3).all(1)]
            assert len(x) == k
            a = solve(x, row[6], row[7], row[5])
            assert (
                np.max(abs(np.array(a) - row[[-11, -10, -9, -8, -7, -6, -4, -3]]))
                < 1e-10
            ), (row, a)
        print(name, len(data), "validated", flush=True)
