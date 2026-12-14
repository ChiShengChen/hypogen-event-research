"""Independent integer minimax search. No analytic bounds used for solving."""

from functools import lru_cache
from itertools import product, permutations
from pathlib import Path
import csv


def signed(n, K):
    w = set()
    for v in range(1, K + 1):
        for i, j in permutations(range(n), 2):
            for s in (-1, 1):
                x = [0] * n
                x[i], x[j] = s * v, s * (1 - v)
                w.add(tuple(x))
    return sorted(w)


def exact(worlds):
    n = len(worlds[0])
    allmask = (1 << len(worlds)) - 1
    labels = [0] * n
    for k, x in enumerate(worlds):
        a = list(map(abs, x))
        labels[a.index(max(a))] |= 1 << k
    cuts = set()
    for f in (abs, int):
        for j in range(n):
            col = [f(x[j]) for x in worlds]
            for v in sorted(set(col))[1:]:
                y = sum(1 << k for k, z in enumerate(col) if z >= v)
                cuts.add(min(y, allmask ^ y))

    # All nonconstant signed and magnitude partitions participate in the search.
    @lru_cache(None)
    def fits(mask, d):
        active = sum(bool(mask & y) for y in labels)
        if active <= 1:
            return True
        if active > 1 << d:
            return False
        child = {min(z, mask ^ z) for cut in cuts if (z := mask & cut) and z != mask}
        for a in sorted(child, key=lambda z: abs(2 * z.bit_count() - mask.bit_count())):
            t = mask ^ a
            if t.bit_count() > a.bit_count():
                a, t = t, a
            if fits(a, d - 1) and fits(t, d - 1):
                return True
        return False

    d = 0
    while not fits(allmask, d):
        d += 1
    fits.cache_clear()
    return d


def audit():
    from policy import depth

    rows = []
    for n, ks in [
        (3, range(1, 12)),
        (4, range(1, 7)),
        (5, range(1, 4)),
        (6, range(1, 3)),
        (7, [1]),
    ]:
        for K in ks:
            w = signed(n, K)
            if (2 * K + 1) ** n <= 200000:
                check = [
                    x
                    for x in product(range(-K, K + 1), repeat=n)
                    if abs(sum(x)) <= 1
                    and 0 in x
                    and sum(t != 0 for t in x) <= 2
                    and sum(abs(t) == max(map(abs, x)) for t in x) == 1
                ]
                assert w == check
            d = exact(w)
            print(n, K, len(w), d, depth(n, K), flush=True)
            assert d == depth(n, K)
            rows.append([n, K, len(w), d, depth(n, K)])
    with Path("results/minimax.csv").open("w") as f:
        csv.writer(f).writerows([["n", "K", "worlds", "search", "formula"]] + rows)


if __name__ == "__main__":
    audit()
