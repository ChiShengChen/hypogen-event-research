"""Test average cost at worst-case depth h+1 in the sparse signed triple problem.

Python 3.12 and NumPy. Run with python pilot.py. No network, fitting service or GPU.
Every conditional test distribution is integrated exactly over its finite support.
"""

import numpy as np
import itertools
import csv


def support(h):
    assert h % 2 == 0 and h >= 4
    K = (2**h - 1) // 3
    v = np.repeat(np.arange(1, K + 1), 6)
    perms = np.asarray(list(itertools.permutations((0, 1, 2)))).T
    w, l, z = np.tile(perms, (1, K))
    x = np.zeros((len(v), 3), np.int64)
    idx = np.arange(len(v))
    x[idx, w] = v
    x[idx, l] = 1 - v
    # Multiplying each row by -1 gives all other signs. The policy reads
    # only magnitudes. At v=1 the two possible loser orders give identical x.
    assert len(np.unique(x, axis=0)) * 2 == 12 * K - 6
    x = np.abs(x)
    a, b, c = x.T
    # Route 0 tests a=0. Routes 1 and 2 test a>0 and then whether b>0.
    route = np.where(a == 0, 0, np.where(b > 0, 1, 2))
    pivot = np.where(a == 0, 1, 0)
    rival = np.where(route == 1, 1, 2)
    offset = (a > 0).astype(int)
    j = (x[idx, pivot] - offset) // 2
    n = (K + 1) // 2
    # The final comparison is against the second level in this pair.
    cut = offset + 2 * j + 1
    pred = np.where(x[idx, rival] >= cut, rival, pivot)
    assert np.array_equal(w, pred)
    overhead = 1 + offset + (cut <= K)
    return K, v, route, j, n, overhead, x, w


def code_depth(weights, M):
    """Slots in a complete binary tree. Compress paths with one occupied child."""
    n = len(weights)
    assert n <= 3 * M // 4
    q = weights.astype(float) / weights.sum() if weights.sum() > 0 else np.ones(n) / n
    mid = np.cumsum(q) - q / 2
    slots = np.arange(n) + np.floor((M - n) * np.clip(mid, 0, 1)).astype(int)
    assert slots[0] >= 0 and slots[-1] < M and np.all(np.diff(slots) > 0)
    # At each binary split occupied children have consecutive pair indices.
    # Its bit can therefore be read with one threshold on the pivot coordinate.
    lengths = np.zeros(n, dtype=int)
    for k in reversed(range(M.bit_length() - 1)):
        bucket = slots >> (k + 1)
        split = np.where(bucket[:-1] == bucket[1:])[0]
        both = np.unique(bucket[split[(slots[split] >> k) != (slots[split + 1] >> k)]])
        lengths += np.isin(bucket, both)
    assert max(lengths) <= M.bit_length() - 1
    return lengths


def baseline(h, x, correct):
    """Depth-optimal sparse construction in the paper. Exact per-event cost."""

    def one(row):
        a, b, c = map(int, row)
        d = h
        while d >= 4:
            t = 1 + 2 ** (d - 2) // 3
            if a >= t or b >= t:
                if a >= t:
                    pivot = 0
                    rival = 1 if b >= 1 else 2
                else:
                    pivot, rival = 1, 2
                # Exactly 2**(d-2) consecutive candidate pivot values.
                # d-3 cuts locate the pair and one tests the rival.
                pair = (row[pivot] - t) // 2
                j = rival if row[rival] >= t + 2 * pair + 1 else pivot
                return j, h
            d -= 2
        if c >= 1:
            return 2, h - 1
        return (0 if a >= 1 else 1), h

    y, cost = np.array([one(row) for row in x]).T
    assert np.array_equal(y, correct)
    return cost


def evaluate(h, regime, trials=30, train=1024):
    K, v, r, j, n, overhead, x, correct = support(h)
    center = {"small": 1, "middle": (K + 1) // 2, "flat": 1}[regime]
    power = 0 if regime == "flat" else 2
    prob = (1.0 + np.abs(v - center)) ** (-power)
    prob /= prob.sum()
    rem = 2 * np.ceil(np.log2(3 * v) / 2).astype(int)
    assert np.all((4 ** (rem // 2) - 1) // 3 >= v)
    assert np.all((4 ** (rem // 2 - 1) - 1) // 3 < v)
    lower = float(prob @ (h - rem + 5 / 3))
    old = float(prob @ baseline(h, x, correct))
    assert old >= lower - 1e-10
    M = 2 ** (h - 2)
    mass = np.bincount(n * r + j, weights=prob, minlength=3 * n).reshape(3, n)

    def cost(weights):
        depths = np.stack([code_depth(row, M) for row in weights])
        visits = depths[r, j] + overhead
        assert visits.max() <= h + 1
        return float(prob @ visits), int(visits.max())

    oracle = cost(mass)
    # No examples. Give extra room to low-index pairs, regardless of the test law.
    index = np.arange(n, dtype=float)
    preset = cost(np.tile(1 / ((index + 1) * (index + 2)), (3, 1)))
    uniform = cost(np.ones((3, n)))
    rng = np.random.default_rng(20261215)
    # Training samples from the (route,pair) marginal, sufficient for fitting.
    empirical = [
        cost(rng.multinomial(train, mass.ravel()).reshape(3, n)) for _ in range(trials)
    ]
    means, peaks = map(np.array, zip(*empirical))
    key = dict(h=h, K=K, regime=regime, worlds=12 * K - 6)
    trials_table = [
        dict(**key, trial=i, mean=mean, peak=peak)
        for i, (mean, peak) in enumerate(empirical)
    ]
    return (
        dict(
            **key,
            lower_h=lower,
            baseline_h=old,
            balanced_plus1=uniform[0],
            preset_plus1=preset[0],
            true_weights_plus1=oracle[0],
            fitted_plus1=means.mean(),
            fitted_sd=means.std(ddof=1),
            worst_fitted=max(peaks)
        ),
        trials_table,
    )


def save(name, rows):
    with open(name, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    results = []
    repeats = []
    for h in [8, 12, 16]:
        for regime in ["small", "middle", "flat"]:
            row, trials = evaluate(h, regime)
            results.append(row)
            repeats.extend(trials)
    save("results.csv", results)
    save("repeats.csv", repeats)
