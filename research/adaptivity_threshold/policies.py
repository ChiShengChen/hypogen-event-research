"""Binary coordinate queries. The policy never receives the unknown vector.

Grid policies use integer units. To run a promised-gap policy, query bin j
at the physical threshold j*gamma. Indices are zero based.
"""

from dataclasses import dataclass
from functools import lru_cache
from math import ceil, log
from phase10 import FRONTIERS, below


@dataclass(frozen=True)
class Query:
    i: int
    threshold: int
    absolute: bool = True

    def read(self, x):
        z = x[self.i]
        return (abs(z) if self.absolute else z) >= self.threshold


class Oracle:
    def __init__(self, values):
        self._values = values
        self.log = []

    def __call__(self, q):
        a = q.read(self._values)
        self.log.append((q, a))
        return a


def bounds(n, B, gap, eps):
    """Conditional on nonempty support. Bounds concern optima, not measured costs."""
    if n < 3 or not 0 < gap <= B or eps < 0:
        raise ValueError("check dimension, bound, margin and radius")
    K = B // gap
    if n == 3 and eps < gap:
        if B + eps < 2 * gap:
            raise ValueError("empty three-factor support")
        cost = 2 + int(B + eps >= 3 * gap)
        return cost, cost, cost, cost
    if n == 3:
        lower, upper = parameter_interval(B, gap, eps)
        return 2 * K, 2 * K, lower, upper
    lo = (n - 1) * (K if eps >= gap else K // 2)
    return (
        max(n - 1, lo),
        (n - 1) * K,
        max((n - 1).bit_length(), lo.bit_length()),
        (n - 1) * K.bit_length() + 1,
    )


def schedule(n, K, gap=1):
    return [
        Query(i, t * gap) for t in range(1, K + 1) for i in range(n) if i != (t - 1) % n
    ]


def fixed(ask, n, K, gap=1):
    lo, hi = [0] * n, [K] * n
    for q in schedule(n, K, gap):
        t = q.threshold // gap
        if ask(q):
            lo[q.i] = max(lo[q.i], t)
        else:
            hi[q.i] = min(hi[q.i], t - 1)
    return max(range(n), key=lambda i: (hi[i], lo[i]))


def low_cost(ask, B, gap, eps):
    """Exact triple policy below the margin. Requires a nonempty promise."""
    if not 0 <= eps < gap or B + eps < 2 * gap:
        raise ValueError("invalid low-radius promise")
    if B + eps < 3 * gap:
        answers = [ask(Query(i, 2 * gap - eps)) for i in (0, 1)]
        return answers.index(True) if any(answers) else 2
    return signs(ask)


def singleton(ask):
    """Only for triples. Zero is nonnegative. None denotes all same sign."""
    s = [ask(Query(i, 0, False)) for i in range(3)]
    total = sum(s)
    return s.index(total == 1) if total in (1, 2) else None


def signs(ask):
    s = singleton(ask)
    return 0 if s is None else s


def binary(ask, n, K, gap=1):
    """Locate n-1 bins. Retain only strict improvements, then test the last."""
    incumbent, index = 0, 0
    for i in range(n - 1):
        low, high = incumbent, K
        while low < high:
            mid = (low + high + 1) // 2
            if ask(Query(i, mid * gap)):
                low = mid
            else:
                high = mid - 1
        if low > incumbent:
            incumbent, index = low, i
        if incumbent == K:
            return index
    return n - 1 if ask(Query(n - 1, (incumbent + 1) * gap)) else index


def parallel(ask, n, K, rounds, gap=1):
    """At most rounds batches. Every cut is frozen before its batch is read."""
    if rounds < 1:
        raise ValueError("positive number of batches required")
    base = 2
    while base**rounds < K + 1:
        base += 1
    lo, hi = [0] * n, [K] * n
    batches = []
    for _ in range(rounds):
        batch = []
        for i in range(n):
            width = hi[i] - lo[i] + 1
            parts = min(base, width)
            batch.extend(
                Query(i, (lo[i] + width * j // parts) * gap) for j in range(1, parts)
            )
        if not batch:
            break
        batches.append(tuple(batch))
        for q in batch:
            i, t = q.i, q.threshold // gap
            if ask(q):
                lo[i] = max(lo[i], t)
            else:
                hi[i] = min(hi[i], t - 1)
    assert lo == hi
    return lo.index(max(lo)), batches


def refine(ask, n, B, eps=None):
    """Margin-free integer decoder. Optional free upper bound on |sum|, n=3."""
    if eps is not None and eps < 0:
        raise ValueError("negative radius")
    memo = {}

    def read(q):
        if q not in memo:
            memo[q] = ask(q)
        return memo[q]

    if n == 3 and eps is not None:
        s = singleton(read)
        if s is None and eps == 0:
            return 0, True
        if s is not None and (
            eps == 0
            or (eps <= B and all(read(Query(i, eps)) for i in range(n) if i != s))
        ):
            return s, True
    lo, hi = [0] * n, [B] * n
    while True:
        i = max(range(n), key=lo.__getitem__)
        if lo[i] >= max(hi[j] for j in range(n) if j != i):
            return i, False
        best = lo[i]
        for j in range(n):
            if hi[j] <= best or hi[j] == lo[j]:
                continue
            t = (lo[j] + hi[j] + 1) // 2
            if read(Query(j, t)):
                lo[j] = t
            else:
                hi[j] = t - 1


def witnesses(n, K, gap, eps):
    """(layer, i, j, x, y) pairs. Values are physical units."""
    from itertools import combinations

    if n == 3 and eps < gap:
        return
    wide = eps >= gap
    for t in range(1, (K if wide else K // 2) + 1):
        for i, j in combinations(range(n), 2):
            x = [0] * n
            if wide:
                x[i], x[j] = t, 1 - t
                y = x.copy()
                y[i], y[j] = t - 1, -t
            else:
                u, v = [l for l in range(n) if l not in (i, j)][:2]
                x[i], x[j], x[u], x[v] = 2 * t, 2 * t - 2, 1 - 2 * t, 1 - 2 * t
                y = x.copy()
                y[i], y[j] = x[j], x[i]
            yield t, i, j, tuple(a * gap for a in x), tuple(a * gap for a in y)


def noisy_fixed(ask, n, K, repetitions, gap=1):
    """Maximum likelihood over each monotone threshold string. Fixed budget."""
    bins = []
    for i in range(n):
        best, score, est = 0, 0, 0
        for t in range(1, K + 1):
            q = Query(i, t * gap)
            score += 2 * sum(ask(q) for _ in range(repetitions)) - repetitions
            if score > best:
                best, est = score, t
        bins.append(est)
    return bins.index(max(bins))


def walk_budget(n, K, delta):
    """One read per edge check. Requires 3*eta <= 1/4 after amplification."""
    return ceil(max(4 * K.bit_length(), 32 * log(n / delta)))


def noisy_walk(ask, n, K, steps, gap=1):
    """Walk on interval tree with a tail below each leaf. At most 3 reads/step."""
    bins = []
    for i in range(n):
        path = [(0, K)]
        for _ in range(steps):
            lo, hi = path[-1]
            if (lo > 0 and not ask(Query(i, lo * gap))) or (
                hi < K and ask(Query(i, (hi + 1) * gap))
            ):
                path.pop()
            elif lo == hi:
                path.append((lo, hi))
            else:
                m = (lo + hi + 1) // 2
                path.append((m, hi) if ask(Query(i, m * gap)) else (lo, m - 1))
        bins.append(path[-1][0])
    return bins.index(max(bins))


def near_boundary(ask, B, gap, eps):
    """Triple with gap <= epsilon < 2*gap. Compare two survivors in pairs of bins."""
    if not (0 < gap <= B and gap <= eps < 2 * gap):
        raise ValueError("outside near-boundary regime")
    K = B // gap
    live = [i for i in range(3) if ask(Query(i, gap))]
    if not live:  # all zero on the optional tied integer grid
        return 0
    if len(live) == 3:
        return signs(ask)
    if len(live) == 1:
        return live[0]
    i, j = live
    # Find the adjacent pair (2p+1, 2p+2) containing bin i.
    a, b = 0, (K - 1) // 2
    while a < b:
        mid = (a + b + 1) // 2
        if ask(Query(i, (2 * mid + 1) * gap)):
            a = mid
        else:
            b = mid - 1
    t = 2 * a + 2
    return j if t <= K and ask(Query(j, t * gap)) else i


def high_capacity(r):
    """Extra levels above a known floor on one coordinate, with r reads."""
    if r < 3:
        raise ValueError("at least three reads required")
    return ((1 << r) - (2 if r % 2 else 4)) // 3


def capacity(d):
    """With d reads, two bins can be bounded by this number and the third free."""
    if d < 2:
        raise ValueError("at least two reads required")
    result = 2 if d % 2 else 1
    for k in range(4 + d % 2, d + 1, 2):
        result += 1 + high_capacity(k - 1)
    return result


def necessary_cap(d):
    """Dense triple capacity upper bound. Obstructions at depths six to eight lift by two."""
    return (1 << d) // 3 - int(d >= 6) - 2 * int(d >= 8 and d % 2 == 0)


def geometric_capacity(d, at_boundary=False):
    """Two capped bins and one unrestricted bin, with at most d questions."""
    if d < 2:
        raise ValueError("at least two reads required")
    if d <= 4:
        return (1 << d) // 3
    if d == 5:
        return 10 if at_boundary else 9
    if d == 6:
        return 20
    value = (40 if d % 2 else 81) + int(at_boundary)
    for k in range(9 + (1 - d % 2), d + 1, 2):
        value, _ = _extend(k, value + 1, 1 if at_boundary else 2)
    return value


def _extend(d, t, s):
    width = 1 << (d - 2)
    pairs = max(0, (width - 2 + 2 * s - 2 * t + 7) // 8)
    return t + width - 2 * pairs - 2, pairs


def parameter_interval(B, gap, eps):
    """Use the exact ten-bin frontier and two certified affine extensions."""
    if not 0 < gap <= B or eps < gap:
        raise ValueError("require a positive gap at most B and eps >= gap")
    K = B // gap
    if below(K, B, gap, eps):
        d = FRONTIERS[K][1]
        return d, d
    if K == 10 and eps < 2 * gap:
        return 6, 6
    if eps >= 2 * gap:
        return depth_interval(K)[0], min(2 * K, 2 * K.bit_length() + 1)
    return depth_interval(K, eps == gap)


def depth_interval(K, at_boundary=False):
    """Triple bounds for gap <= eps < 2*gap. Set at_boundary only at equality."""
    if K < 1:
        raise ValueError("positive bin cap required")
    h = (3 * K - 1).bit_length()
    lower = h + int(K > necessary_cap(h))
    return lower, h + int(K > geometric_capacity(h, at_boundary))


def _duel(test, i, j, lo, hi):
    # Only i is bounded. Localize its adjacent pair, then compare j.
    left, right = 0, (hi - lo) // 2
    while left < right:
        mid = (left + right + 1) // 2
        if test(i, lo + 2 * mid):
            left = mid
        else:
            right = mid - 1
    return j if test(j, lo + 2 * left + 1) else i


def sparse(ask, B, gap, eps):
    """Optimal with a public promise that some magnitude is strictly below gap."""
    if not (0 < gap <= B and eps >= gap):
        raise ValueError("invalid sparse promise")
    d = (3 * (B // gap) - 1).bit_length()

    def test(i, t):
        return ask(Query(i, t * gap))

    # Query the bounded pair first. Coordinate 2 need never have a cap.
    while d >= 4:
        cap = (1 << d) // 3
        t = 1 + (1 << (d - 2)) // 3
        if test(0, t):
            return _duel(test, 0, 1 if test(1, 1) else 2, t, cap)
        if test(1, t):
            return _duel(test, 1, 2, t, cap)
        d -= 2
    if d == 3:
        return _three(test, 2, 0, 1, 0)
    return _two(test, 2, 0, 1)


def _two(test, a, b, c):
    if test(a, 1):
        return a
    return b if test(b, 1) else c


def _three(test, a, b, c, t):
    # Bin a >= t, bins b,c <= t+2.
    if test(a, t + 2):
        return a
    if test(b, t + 1):
        return c if test(c, t + 2) else b
    return c if test(c, t + 1) else a


@lru_cache(maxsize=1)
def _base_trees():
    import json
    from pathlib import Path

    return json.loads((Path(__file__).parent / "results/base_trees.json").read_text())


def geometric(ask, B, gap, eps):
    """Three-bin policy using the residual to resolve high pairs in two bits."""
    if not (0 < gap <= B and gap <= eps < 2 * gap):
        raise ValueError("outside near-boundary regime")
    equality = eps == gap
    _, d = parameter_interval(B, gap, eps)
    if not equality and below(B // gap, B, gap, eps):
        from phase10 import policy

        return policy(ask, _base_trees()[str(B // gap)], gap, eps, B // gap)

    def test(i, t):
        return ask(Query(i, t * gap))

    a, b, c = 0, 1, 2
    s = 1 if equality else 2
    while d >= 9:
        floor = geometric_capacity(d - 2, equality) + 1
        cap, p = _extend(d, floor, s)
        if not test(a, floor):
            if test(b, floor):
                return _duel(test, b, c, floor, cap)
            a, b, c = c, a, b
            d -= 2
            continue

        # Double the slots for early pairs so each gets an extra query.
        def block(slot):
            return slot // 2 if slot < 2 * p else slot - p

        left, right = 0, (1 << (d - 3)) - 1
        while block(left) != block(right):
            mid = (left + right + 1) // 2
            if test(a, floor + 2 * block(mid)):
                left = mid
            else:
                right = mid - 1
        idx = block(left)
        level = floor + 2 * idx
        if level == cap:
            return a
        if not test(b, level + 1):
            return c if test(c, level + 1) else a
        start = level + 1
        length = 2 * (level - s)
        if idx < p and test(b, start + length):
            start += length
        return c if test(c, start + level - s) else b

    if d == 2:
        return _two(test, a, b, c)
    if d == 3:
        return _three(test, a, b, c, 0)
    order = (a, b, c)
    node = _base_trees()[str(geometric_capacity(d, equality))]
    while isinstance(node, list):
        i, t, yes, no = node
        node = yes if test(order[i], t) else no
    return order[node]


def recursive(ask, B, gap, eps):
    """Preserve the earlier policy wherever it attains the new budget."""
    if not (0 < gap <= B and gap <= eps < 2 * gap):
        raise ValueError("outside near-boundary regime")
    K = B // gap
    _, depth = parameter_interval(B, gap, eps)
    if K > capacity(depth):
        return geometric(ask, B, gap, eps)
    return _original_tree(ask, gap, depth)


def _original_tree(ask, gap, depth):
    def test(i, t):
        return ask(Query(i, t * gap))

    def high(a, b, c, t, r):
        # a >= t, b and c <= t + high_capacity(r). No upper bound needed on a.
        while r >= 5:
            u = t + 1 + high_capacity(r - 2)
            cap = t + high_capacity(r)
            if test(b, u):
                if test(c, 1):
                    return signs(ask)
                return _duel(test, b, a, u, cap)
            if test(c, u):
                return _duel(test, c, a, u, cap)
            r -= 2
        if r == 4:
            if not test(a, t + 2):
                if test(b, t + 1):
                    return _duel(test, b, c, t + 1, t + 4)
                return _duel(test, a, c, t, t + 1)
            t += 2
        return _three(test, a, b, c, t)

    a, b, c = 0, 1, 2
    while depth >= 4:
        t = capacity(depth - 2) + 1
        if test(a, t):
            return high(a, b, c, t, depth - 1)
        if test(b, t):
            return _duel(test, b, c, t, capacity(depth))
        # Only c can exceed the new cap. Move it into the free position.
        a, b, c = c, a, b
        depth -= 2
    if depth == 3:
        return high(a, b, c, 0, 3)
    return _two(test, a, b, c)


def identify(ask, n, B, gap, eps, adaptive=True):
    """Use public parameters only. Assumes the promised margin and radius are true."""
    bounds(n, B, gap, eps)
    K = B // gap
    if n == 3 and eps < gap:
        return low_cost(ask, B, gap, eps)
    if not adaptive:
        return fixed(ask, n, K, gap)
    if n == 3 and eps < 2 * gap:
        return recursive(ask, B, gap, eps)
    if (n - 1) * K <= (n - 1) * K.bit_length() + 1:
        return fixed(ask, n, K, gap)
    return binary(ask, n, K, gap)
