"""Run from extension. These checks use no network or test labels during training."""

import csv
import itertools
from math import log2
from pathlib import Path

import unittest
from guarded import Guard, children, fallback, limit, query_cost
from exact import signed
from policy import Policy, depth, capacity, factor, evaluate


def test_all_small_signed_worlds():
    for n, K in itertools.product(range(3, 8), range(1, 10)):
        h = depth(n, K)
        for b in [h, h + 1, h + 3]:
            weights = [
                [1] * K,
                [1] + [0] * (K - 1),
                [0] * (K - 1) + [1],
                list(range(K, 0, -1)),
            ]
            for w in weights:
                s = 2**b - factor(n) * K
                model = Policy(n, K, b, w)
                for row in signed(n, K):
                    v = max(map(abs, row))
                    q = w[v - 1] / sum(w)
                    T = evaluate(model, tuple(map(abs, row)))
                    assert T <= b - log2(1 + s * q) + 2 + log2(3 * factor(n) + 1) + 1e-9


def test_unclipped_outer_domain():
    # No cancellation restriction here. All two-live configurations including
    # same-sign inputs and nonadjacent magnitudes have to route correctly.
    for n in range(3, 7):
        K = 13
        for b in range(depth(n, K), depth(n, K) + 3):
            models = [Policy(n, K, b), Policy(n, K, b, [9, 1] + [0] * 11)]
            for v in range(1, K + 1):
                for t in range(v):
                    for i, j in itertools.permutations(range(n), 2):
                        bins = [0] * n
                        bins[i], bins[j] = v, t
                        for model in models:
                            evaluate(model, bins)


def test_nonzero_subthreshold_coordinates():
    # Half-unit mesh in physical units with gap 2 and radius 3.
    for n, B in [(3, 10), (4, 7), (5, 5)]:
        K = B // 2
        w = [2**i for i in range(K)]
        b = depth(n, K) + 1
        s = 2**b - factor(n) * K
        model = Policy(n, K, b, w, spread=n)
        tested = 0
        for x in itertools.product(range(-B, B + 1), repeat=n):
            if 0 in x or abs(sum(x)) > 3:
                continue
            a = sorted(map(abs, x), reverse=True)
            if a[0] - a[1] < 2 or a[2] >= 2:
                continue
            bins = [abs(t) // 2 for t in x]
            T = evaluate(model, bins)
            q = w[max(bins) - 1] / sum(w)
            assert T <= b - log2(1 + s * q) + 2 + log2((n + 2) * factor(n) + 1) + 1e-9
            tested += 1
        assert tested > 0


def test_guard_all_subboxes():
    for n, K in [(3, 4), (4, 3)]:
        intervals = [(l, r) for r in range(K + 1) for l in range(r + 1)]
        for intervals_now in itertools.product(intervals, repeat=n):
            lo, hi = zip(*intervals_now)
            u = limit(lo, hi)
            if u:
                kids = children(lo, hi, *fallback(lo, hi))
                assert max(limit(*k) for k in kids) < u


def test_guard_no_assumption():
    for n, K in [(3, 9), (4, 5), (5, 4)]:
        data = list(itertools.product(range(K + 1), repeat=n))
        for train in ([], data[:4], data[::7]):
            for extra in (0, 1):
                model = Guard(n, K, train, extra)
                for x in data:
                    assert query_cost(model, x) <= model.cap


def test_reject_false_promises():
    with unittest.TestCase().assertRaises(ValueError):
        Policy(2, 1, 3)
    with unittest.TestCase().assertRaises(ValueError):
        Policy(4, 10, 4)
    with unittest.TestCase().assertRaises(ValueError):
        Policy(3, 3, 5, [1, -1, 1])
    with unittest.TestCase().assertRaises(ValueError):
        Policy(3, 3, 5, [0, 0, 0])
    # Counterexample outside the promise. Callers must guard admission.
    failure = False
    for x in itertools.product(range(5), repeat=3):
        if 0 not in x and x.count(max(x)) == 1:
            y = Policy(3, 4, 4).predict(lambda i, k: x[i] >= k)
            if x[y] != max(x):
                failure = True
    assert failure


def test_logs():
    def rows(name):
        with Path("results", name + ".csv").open() as f:
            return list(csv.DictReader(f))

    assert len(rows("minimax")) == 23
    assert all(row["search"] == row["formula"] for row in rows("minimax"))
    assert len(rows("expected")) == 45
    assert len(rows("budgets")) == 96
    assert len(rows("trials")) == 480
    assert len(rows("replay_costs")) == 746
    for row in rows("replay_summary"):
        assert int(row["peak"]) <= int(row["cap"])
    for n in range(3, 23):
        for b in range(n - 1, 100):
            c = capacity(n, b)
            assert c == capacity(n, b - n + 1) + 2 ** (b - n + 1)
            assert depth(n, c) == b < depth(n, c + 1)


def test_leaf_levels_and_failed_count():
    # Leaves can have three cyclic representatives at two adjacent levels.
    # They cannot mix levels separated by two or more.
    for K in (2, 5, 9):
        all_rows = signed(3, K)

        def axes(x):
            return tuple(map(abs, x)) + x

        def winner(x):
            return max(range(3), key=lambda i: abs(x[i]))

        def incompatible(pts):
            j = winner(pts[0])
            if any(winner(x) != j for x in pts):
                return True
            ivs = [(min(v), max(v)) for v in zip(*(axes(x) for x in pts))]
            return any(
                winner(x) != j and all(a <= u <= b for u, (a, b) in zip(axes(x), ivs))
                for x in all_rows
            )

        for x, y in itertools.combinations(all_rows, 2):
            if abs(max(map(abs, x)) - max(map(abs, y))) >= 2:
                assert incompatible([x, y])
        assert not incompatible([(1, 0, 0), (2, -1, 0), (-1, 0, 0)])


def test_short_leaf():
    # Every internal node is [coordinate, absolute cut, high, low].
    # K=5 has 3K=15, h=4. The tempting universal T>=h-1 fails.
    tree = [
        0,
        3,
        [0, 5, 0, [1, 1, [1, 4, 1, 0], [2, 4, 2, 0]]],
        [1, 2, [1, 4, [2, 5, 2, 1], [2, 3, 2, 1]], [0, 1, [2, 2, 2, 0], [2, 1, 2, 1]]],
    ]
    depths = {}
    for row in signed(3, 5):
        t = tree
        d = 0
        while isinstance(t, list):
            i, k, yes, no = t
            t = yes if abs(row[i]) >= k else no
            d += 1
        assert abs(row[t]) == max(map(abs, row))
        depths[row] = d
    assert max(depths.values()) == 4 and depths[-5, 0, 4] == 2


def test_profiles():
    from bounds import profile
    from random import Random

    rng = Random(15)
    for n in [3, 4, 7]:
        for K in [2, 5, 8, 21, 42, 85]:
            for b in [depth(n, K), depth(n, K) + 1, depth(n, K) + 3]:
                for w in [
                    [rng.randint(1, 80) for _ in range(K)],
                    list(range(K, 0, -1)),
                    [1] + [0] * (K - 1),
                ]:
                    cert = profile(n, b, w)
                    assert cert["lower"] <= cert["upper"] + 1e-8
                    model = Policy(n, K, b, w)
                    total = sum(w)
                    # A deliberately fixed orientation, no permutation averaging.
                    avg = (
                        sum(
                            z * evaluate(model, (v, v - 1) + (0,) * (n - 2))
                            for v, z in enumerate(w, 1)
                        )
                        / total
                    )
                    assert cert["lower"] - 1e-8 <= avg <= cert["upper"] + 1e-8


def test_learning_protocol():
    with Path("results/learning_trials.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 2400
    assert all(0 < float(row["mean"]) <= 9 for row in rows)
    assert all(float(row["kl"]) >= -1e-9 for row in rows)


def test_ordered_optimum():
    from controls import ordered
    import numpy as np

    def all_shapes(w, h):
        if len(w) == 1:
            return 0
        if len(w) > 2**h:
            return float("inf")
        return sum(w) + min(
            all_shapes(w[:t], h - 1) + all_shapes(w[t:], h - 1)
            for t in range(1, len(w))
        )

    for n in range(1, 8):
        for h in range((n - 1).bit_length(), 5):
            for w in [tuple(range(n)), (1,) * n, (0,) * (n - 1) + (5,)]:
                assert np.dot(w, ordered(w, h)) == all_shapes(w, h)
    with Path("results/ordered.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 20
    assert all(float(r["ordered"]) <= float(r["pilot"]) for r in rows)


def test_lift_roundtrip():
    from fractions import Fraction
    from controls import lift

    for n in (3, 7, 16):
        for z in (Fraction(1, 1000), Fraction(999, 1000)):
            a = [lift(i, z, n) for i in range(-85, 86)]
            assert sorted(a) == a
            assert [int(x) for x in a] == list(range(-85, 86))
            assert all(abs(x) > 0 for x in a)
    with Path("results/lift.csv").open() as f:
        assert all(int(r["mesh_points"]) == 3**int(r["n"]) * int(r["boxes"])
                   for r in csv.DictReader(f))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run checks with assertions enabled")
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("passed", name)
