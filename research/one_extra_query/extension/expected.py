"""Exact total cost with unit or integer prior weights over the full signed grid."""

from functools import lru_cache
from math import inf
from bounds import profile
from exact import signed
from experiments import write
from policy import depth, Policy, evaluate


def optimizer(K, w):
    rows = signed(3, K)
    full = (1 << len(rows)) - 1
    labels = [0] * 3
    levels = [0] * K
    for i, x in enumerate(rows):
        mags = list(map(abs, x))
        labels[mags.index(max(mags))] |= 1 << i
        levels[max(mags) - 1] |= 1 << i
    # Each V has 12 orientations, with multiplicity two for the six units.
    levels = tuple(levels)
    cuts = set()
    for j in range(3):
        for f in (int, abs):
            for t in range(-K + 1, K + 1):
                cut = sum(1 << i for i, x in enumerate(rows) if f(x[j]) >= t)
                if cut and cut != full:
                    cuts.add(min(cut, full ^ cut))

    @lru_cache(None)
    def mass(mask):
        return sum(
            (mask & a).bit_count() * m * (2 if v == 0 else 1)
            for v, (m, a) in enumerate(zip(w, levels))
        )

    @lru_cache(None)
    def best(mask, b):
        count = sum(bool(mask & y) for y in labels)
        if count == 1:
            return 0
        if count > 1 << b:
            return inf
        total = mass(mask)
        ans = inf
        splits = {min(t, mask ^ t) for c in cuts if (t := mask & c) and t != mask}
        for t in sorted(splits, key=lambda t: abs(total - 2 * mass(t))):
            a = best(t, b - 1)
            if total + a >= ans:
                continue
            ans = min(ans, total + a + best(mask ^ t, b - 1))
        return ans

    h = depth(3, K)
    assert best(full, h - 1) == inf
    assert mass(full) == 12 * sum(w)
    for b in range(h, h + 3):
        opt = best(full, b) / mass(full)
        policy = Policy(3, K, b, w)
        ours = sum(
            evaluate(policy, tuple(map(abs, x))) * mass(1 << i)
            for i, x in enumerate(rows)
        ) / mass(full)
        cert = profile(3, b, w)
        assert cert["lower"] - 1e-9 <= opt <= ours <= cert["upper"] + 1e-9
        yield dict(K=K, b=b, **cert, optimal=opt, construction=ours)
    best.cache_clear()
    mass.cache_clear()


def audit():
    for K in range(2, 7):
        for law, w in (
            ("unit", [1] + [0] * (K - 1)),
            ("flat", [1] * K),
            ("geometric", [2 ** (K - i) for i in range(K)]),
        ):
            for row in optimizer(K, w):
                print(law, row, flush=True)
                yield dict(law=law, **row)


if __name__ == "__main__":
    write("expected", audit())
