"""Depth-constrained identification. Only ask(i, k) accesses the unknown vector.

A query reads whether |x_i| >= k * gap. Requires a unique largest bin,
at most two positive bins, and all bins in [0, K]. The depth guarantee is
independent of the weights. Cost savings use the additional bounded spread.
"""

from bisect import bisect_left, bisect_right
from itertools import accumulate


def factor(n):
    if n < 3:
        raise ValueError("need at least three coordinates")
    return (1 << (n - 1)) - 1


def depth(n, K):
    if K < 1:
        raise ValueError("positive resolution required")
    return (factor(n) * K - 1).bit_length()


def capacity(n, b):
    return (1 << b) // factor(n)


def embedding(n, K, budget, weights, spread=1):
    """Exact integer virtual levels. weights[v-1] is mass assigned to V=v.

    Use spread=1 for the unit signed integer model. For real magnitudes
    with gap <= radius < 2*gap use spread=n. Any nonnegative integer
    counts work for correctness, including point masses.
    """
    c = factor(n)
    slots = (1 << budget) - c * K
    if slots < 0 or len(weights) != K or spread < 1:
        raise ValueError("invalid budget, length or spread")
    w = [int(x) for x in weights]
    if any(x < 0 or x != y for x, y in zip(w, weights)) or sum(w) == 0:
        raise ValueError("use nonnegative integer counts of positive total")
    sums = [0] + list(accumulate(w))
    den = c * (spread + 2) * sums[-1]
    levels = [0]
    for i in range(1, K + 1):
        mass = sums[min(K, i + spread)] - sums[max(0, i - 2)]
        levels.append(levels[-1] + 1 + slots * mass // den)
    if levels[-1] > capacity(n, budget):
        raise ArithmeticError("level allocation exceeded capacity")
    return tuple(levels)


class Policy:
    def __init__(self, n, K, budget, weights=None, spread=1):
        if budget < depth(n, K):
            raise ValueError("infeasible budget")
        self.n, self.K, self.budget = n, K, budget
        self.levels = (
            tuple(range(K + 1))
            if weights is None
            else embedding(n, K, budget, weights, spread)
        )

    def predict(self, ask):
        n, K, b, levels = self.n, self.K, self.budget, self.levels
        p = n - 1

        def test(i, cut):
            k = bisect_left(levels, cut)
            return k <= K and ask(i, k)

        def duel(i, j, lo, hi):
            # One rival comparison finishes either a singleton or a virtual pair.
            while hi - lo >= 2:
                left = bisect_left(levels, lo)
                right = bisect_right(levels, hi)
                if right == left + 1:
                    return j if test(j, levels[left] + 1) else i
                mid = (lo + hi + 1) // 2
                if test(i, mid):
                    lo = mid
                else:
                    hi = mid - 1
            return j if test(j, lo + 1) else i

        # The last coordinate need never be bounded.
        while True:
            cap = capacity(n, b)
            if cap < levels[1]:
                return p
            if b == p:
                if ask(p, 1):
                    return p
                for i in range(p - 1):
                    if ask(i, 1):
                        return i
                return p - 1
            threshold = capacity(n, b - p) + 1
            for i in range(p):
                if test(i, threshold):
                    j = p
                    for k in range(i + 1, p):
                        if ask(k, 1):
                            j = k
                            break
                    return duel(i, j, threshold, cap)
            b -= p


def evaluate(policy, bins):
    calls = []

    def ask(i, k):
        if not (0 <= i < policy.n and 1 <= k <= policy.K):
            raise ValueError("invalid measurement")
        calls.append((i, k))
        return bins[i] >= k

    pred = policy.predict(ask)
    if len(calls) > policy.budget or bins[pred] != max(bins):
        raise AssertionError((bins, pred, calls))
    return len(calls)
