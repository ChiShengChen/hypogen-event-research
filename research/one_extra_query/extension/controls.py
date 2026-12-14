"""Ordered-search optimum for the pilot routes, and a continuous input lift."""
from fractions import Fraction
from itertools import product

import numpy as np

from experiments import write, laws, support, code_depth
from exact import signed
from policy import Policy, evaluate


def ordered(w, height):
    """Minimum weighted external path length for a fixed leaf order, including zeros.

    An interval is split after a prefix. Both child intervals have at most
    2**(d-1) symbols. Vectorize across intervals of the same size.
    """
    n = len(w)
    if not 1 <= n <= 2**height or any(x < 0 or int(x) != x for x in w):
        raise ValueError("infeasible or invalid weights")
    inf = 1 << 60
    if height * sum(map(int, w)) >= inf:
        raise OverflowError
    prefix = np.r_[0, np.cumsum(w, dtype=np.int64)]
    prev = np.full((n + 1, n + 1), inf, np.int64)
    np.fill_diagonal(prev[:, 1:], 0)
    cuts = []
    for d in range(1, height + 1):
        a = 1 << (d - 1)
        curr = prev.copy()
        split = np.zeros_like(prev)
        for length in range(2, min(n, 2 * a) + 1):
            i = np.arange(n + 1 - length)
            j = i + length
            t = i[:, None] + np.arange(max(1, length - a), min(length - 1, a) + 1)
            score = prev[i[:, None], t] + prev[t, j[:, None]]
            best = np.argmin(score, axis=1)
            split[i, j] = t[i, best]
            curr[i, j] = prefix[j] - prefix[i] + score[i, best]
        cuts.append(split)
        prev = curr

    lengths = np.zeros(n, dtype=int)
    todo = [(0, n, height)]
    while todo:
        i, j, d = todo.pop()
        if j == i + 1:
            lengths[i] = height - d
        else:
            t = int(cuts[d - 1][i, j])
            assert i < t < j
            todo.extend([(i, t, d - 1), (t, j, d - 1)])
    assert w @ lengths == prev[0, n]
    return lengths


def comparison():
    for h in (4, 6, 8, 10, 12):
        K, v, route, pair, n, overhead, x, _ = support(h)
        base = Policy(3, K, h)
        tight = np.array([evaluate(base, z) for z in x])
        for law, p in laws(K).items():
            w = np.maximum(1, np.rint(10**10 * p).astype(np.int64))
            mass = np.zeros((3, n), np.int64)
            np.add.at(mass, (route, pair), w[v - 1])
            assert np.all(mass > 0)
            dp = np.stack([ordered(a, h - 2) for a in mass])[route, pair] + overhead
            slot = np.stack([code_depth(a, 2 ** (h - 2)) for a in mass])[route, pair] + overhead
            policy = Policy(3, K, h + 1, w)
            general = np.array([evaluate(policy, z) for z in x])
            assert max(dp.max(), slot.max()) <= h + 1
            m = w[v - 1]
            assert m @ dp <= m @ slot
            yield dict(
                h=h, K=K, law=law, symbols=n, tight=m @ tight / m.sum(),
                weighted=m @ general / m.sum(), pilot=m @ slot / m.sum(),
                ordered=m @ dp / m.sum(), peak=int(dp.max())
            )


def lift(t, z, n):
    """Independent z in (0, 1) per coordinate. Fraction inputs stay exact."""
    a = abs(t) + z
    u = abs(t) + a / ((1 + a) * (2 * n))
    return -u if t < 0 else u


def check_lift():
    for n, K in [(3, 11), (4, 6), (5, 4), (6, 3)]:
        zs = [Fraction(1, 100), Fraction(1, 2), Fraction(99, 100)]
        vals = {t: [lift(t, z, n) for z in zs] for t in range(-K, K + 1)}
        assert all(max(vals[t]) < min(vals[t + 1]) for t in range(-K, K))
        assert all(max(vals[t]) + 1 < min(vals[t + 1]) for t in range(K))
        assert all(int(x) == t and x != 0 for t, box in vals.items() for x in box)
        rows = signed(n, K)
        count = 0
        for row in rows:
            i = max(range(n), key=lambda j: abs(row[j]))
            for pt in product(*(vals[t] for t in row)):
                assert abs(sum(pt)) < Fraction(3, 2)
                assert 1 < abs(pt[i]) - max(abs(pt[j]) for j in range(n) if j != i)
                count += 1
        yield dict(n=n, K=K, boxes=len(rows), mesh_points=count)


if __name__ == "__main__":
    write("ordered", comparison())
    write("lift", check_lift())
