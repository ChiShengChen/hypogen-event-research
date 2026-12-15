"""Independent search over all threshold queries at K=5 and explicit bit paths."""

from itertools import product
from functools import lru_cache
import numpy as np
from pilot import code_depth


def small():
    K = 5
    worlds = []
    for x in product(range(-K, K + 1), repeat=3):
        a, b, c = sorted(map(abs, x), reverse=True)
        if c == 0 and a > b and abs(sum(x)) <= 1:
            worlds.append(x)
    n = len(worlds)
    assert n == 54
    labels = [
        sum(1 << i for i, x in enumerate(worlds) if abs(x[j]) == max(map(abs, x)))
        for j in range(3)
    ]
    full = (1 << n) - 1
    core = sum(1 << i for i, x in enumerate(worlds) if max(map(abs, x)) == 1)
    cuts = set()
    for f in (abs, int):
        for j in range(3):
            for t in range(-K + 1, K + 1):
                cut = sum(1 << i for i, x in enumerate(worlds) if f(x[j]) >= t)
                if cut and cut != full:
                    cuts.add(min(cut, full ^ cut))

    @lru_cache(None)
    def best(mask, d):
        if any(mask & y == mask for y in labels):
            return 0
        if d == 0:
            return float("inf")
        opt = float("inf")
        weight = (mask & core).bit_count()
        for cut in cuts:
            u = mask & cut
            if not u or u == mask:
                continue
            a = best(u, d - 1)
            if a + weight >= opt:
                continue
            opt = min(opt, a + weight + best(mask ^ u, d - 1))
        return opt

    assert best(full, 3) == float("inf")
    assert best(full, 4) == 22
    print("K=5 exhaustive, 54 signed inputs, cap three infeasible.")
    print(
        "Minimum sum on six unit worlds at caps four and five:",
        best(full, 4),
        best(full, 5),
    )


def check_slot_depth():
    rng = np.random.default_rng(80)
    for d in (4, 6, 8, 10, 12, 16):
        M = 2 ** (d - 2)
        n = (M * 2 + 1) // 3
        test = [np.arange(n) == 0, np.zeros(n), np.ones(n)]
        test.extend(rng.multinomial(500, np.ones(n) / n) for _ in range(8))
        for w in test:
            w = w.astype(float)
            q = w / w.sum() if w.sum() else np.ones(n) / n
            slots = np.arange(n) + np.floor(
                (M - n) * np.clip(np.cumsum(q) - q / 2, 0, 1)
            ).astype(int)
            depth = code_depth(w, M)

            # At an occupied split the branch answer is exactly j>=mid,
            # implementable as a single measurement of the pivot magnitude.
            def check(lo, hi, left, right, c):
                if hi - lo == 1:
                    assert depth[lo] == c
                    return
                assert right - left > 1
                split = (left + right) // 2
                mid = int(np.searchsorted(slots, split))
                if lo < mid < hi:
                    check(lo, mid, left, split, c + 1)
                    check(mid, hi, split, right, c + 1)
                elif mid == lo:
                    check(lo, hi, split, right, c)
                else:
                    assert mid == hi
                    check(lo, hi, left, split, c)

            check(0, n, 0, M, 0)
    print("Verified 66 ordered trees with independent recursive interval traversal.")


if __name__ == "__main__":
    small()
    check_slot_depth()
