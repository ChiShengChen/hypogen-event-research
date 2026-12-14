"""Check the entire implemented tree using bin intervals, without sampling worlds."""

from collections import Counter
from policies import (
    capacity,
    parameter_interval,
    recursive,
    sparse,
    geometric,
    geometric_capacity,
    necessary_cap,
)
from study import save


class NeedBit(Exception):
    pass


def possible_loss(lo, hi, winner, radius):
    """Any other winner on a conservative bin domain, including unit grid ties?"""
    j, k = [i for i in range(3) if i != winner]
    for a, b in ((j, k), (k, j)):
        # Tied integer maximum above the selected coordinate requires
        # the remaining coordinate to be at most one.
        if lo[winner] <= 1 and max(lo[a], lo[b], lo[winner] + 1) <= min(hi[a], hi[b]):
            return True
        # Unique rival h in bin a. The other bins must be at most h-1.
        low = max(lo[a], lo[b] + 1, lo[winner] + 1, lo[b] + lo[winner] - radius)
        if low > hi[a]:
            continue
        # Minimum h - min(b_max,h-1) - min(w_max,h-1) on the interval.
        h = max(low, min(hi[a], min(hi[b], hi[winner]) + 1))
        if h - min(hi[b], h - 1) - min(hi[winner], h - 1) <= radius + 1:
            return True
    return False


def certify(K, sparse_only=False, use_geometry=False, equality=False):
    """Replay answer prefixes, verifying each leaf on an outer bin domain."""
    totals = Counter()
    peak = 0
    gap, eps = (1, 1) if equality else (2, 3)
    lower, upper = parameter_interval(K * gap, gap, eps)
    if sparse_only:
        lower = upper = (3 * K - 1).bit_length()
    policy = sparse if sparse_only else geometric if use_geometry else recursive

    def visit(transcript, lo, hi, signs):
        nonlocal peak
        i = 0

        def ask(q):
            nonlocal i
            if i == len(transcript):
                raise NeedBit(q)
            expected, answer = transcript[i]
            assert q == expected
            i += 1
            return answer

        try:
            winner = policy(ask, K * gap, gap, eps)
        except NeedBit as missing:
            assert len(transcript) < upper
            (q,) = missing.args
            assert q.threshold % gap == 0
            j, t = q.i, q.threshold // gap
            assert 0 <= j < 3
            for yes in (True, False):
                l, h, s = lo.copy(), hi.copy(), signs.copy()
                if q.absolute:
                    if yes:
                        l[j] = max(l[j], t)
                    else:
                        h[j] = min(h[j], t - 1)
                    if l[j] > h[j] or (sparse_only and min(l) > 0):
                        continue
                    if sparse_only and l.count(0) == 1:
                        h[l.index(0)] = 0
                else:
                    assert t == 0 and min(l) >= 1
                    if j in s and s[j] != yes:
                        continue
                    s[j] = yes
                visit(transcript + [(q, yes)], l, h, s)
            return

        assert i == len(transcript) and winner in range(3)
        peak = max(peak, i)
        if lo[winner] >= max(hi[j] for j in range(3) if j != winner):
            totals["interval"] += 1
        elif not signs:
            assert not sparse_only and not possible_loss(
                lo, hi, winner, 1 if equality else 2
            ), (K, lo, hi, winner)
            totals["residual"] += 1
        else:
            assert min(lo) >= 1 and len(signs) == 3
            if len(set(signs.values())) == 1:
                totals["impossible"] += 1
            else:
                assert sum(s == signs[winner] for s in signs.values()) == 1
                totals["singleton"] += 1

    visit([], [0] * 3, [K] * 3, {})
    assert lower <= peak <= upper
    return dict(
        K=K,
        policy=policy.__name__,
        equality=int(equality),
        residual=totals["residual"],
        lower=lower,
        upper=upper,
        tree_depth=peak,
        interval=totals["interval"],
        singleton=totals["singleton"],
        impossible=totals["impossible"],
    )


def windows():
    for d in range(2, 17):
        yield dict(
            depth=d,
            first_exact=necessary_cap(d - 1) + 1,
            previous=capacity(d),
            all_near=geometric_capacity(d),
            at_boundary=geometric_capacity(d, True),
            necessary_cap=necessary_cap(d),
        )


def audits():
    for eq in (False, True):
        caps = {geometric_capacity(d, eq) for d in range(2, 15)}
        for K in sorted(
            caps
            | {k + 1 for k in caps}
            | {21, 42, 83, 84, 85, 86, 100, 114, 128, 129, 155, 156, 170, 341}
        ):
            yield certify(K, use_geometry=True, equality=eq)
    for K in sorted(
        {capacity(d) for d in range(2, 15)}
        | {21, 42, 83, 84, 85, 86, 100, 114, 128, 129, 155, 156, 170, 341}
    ):
        yield certify(K, equality=True)
    for K in sorted({(1 << d) // 3 for d in range(2, 15)} | {100}):
        yield certify(K, sparse_only=True)


if __name__ == "__main__":
    save("windows.csv", windows())
    save("certificates.csv", audits())
