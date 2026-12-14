"""Check the entire implemented tree using bin intervals, without sampling worlds."""

from collections import Counter
from policies import capacity, depth_interval, recursive, sparse
from study import save


class NeedBit(Exception):
    pass


def certify(K, sparse_only=False):
    """Replay each answer prefix. Ignore the sum except for the all-live sign lemma."""
    totals = Counter()
    peak = 0
    lower, upper = depth_interval(K)
    if sparse_only:
        upper = lower
    policy = sparse if sparse_only else recursive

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
            winner = policy(ask, K, 1, 1)
        except NeedBit as missing:
            assert len(transcript) < upper
            (q,) = missing.args
            j, t = q.i, q.threshold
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
        sparse_only=int(sparse_only),
        lower=lower,
        upper=upper,
        tree_depth=peak,
        interval=totals["interval"],
        singleton=totals["singleton"],
        impossible=totals["impossible"],
    )


def windows():
    # Independent lower capacity recurrence from the first two zero answers.
    cap = [0, 0, 1]
    for d in range(2, 17):
        if d > 2:
            cap.append(cap[d - 2] + (1 << (d - 2)))
        assert cap[d] == (1 << d) // 3
        assert cap[d - 1] < capacity(d) <= cap[d]
        yield dict(
            depth=d,
            first_exact=cap[d - 1] + 1,
            last_certified=capacity(d),
            necessary_cap=cap[d],
        )


def audits():
    caps = {capacity(d) for d in range(2, 15)}
    for K in sorted(caps | {k + 1 for k in caps} | {85, 86, 100}):
        yield certify(K)
    for K in sorted({(1 << d) // 3 for d in range(2, 15)} | {100}):
        yield certify(K, sparse_only=True)


if __name__ == "__main__":
    save("windows.csv", windows())
    save("certificates.csv", audits())
