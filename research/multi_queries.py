"""Exact threshold counts and repeated-answer channels for bounded integer drivers."""

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import log, ceil, exp, lgamma, log1p
import numpy as np

from research.adaptive_certificate import fixed_questions, zero_bounds


@dataclass(frozen=True)
class Box:
    k: int
    b: int
    s: int
    r: int
    n: int = 100

    def __post_init__(self):
        if (
            self.k < 2
            or self.n < 1
            or self.r < 0
            or self.b < 0
            or abs(self.s) > self.k * self.n + self.r
        ):
            raise ValueError("empty or invalid domain")


def schedule(k, b, n):
    """A universal fixed family. Never omit the same axis on adjacent cuts."""
    for t in range(b + 1, n + 1):
        for i in range(k):
            if (t == b + 1 and b > 0) or i != (t - b - 1) % k:
                yield i, t


def fixed_decode(k, b, n, answers):
    """Index k denotes the visible winner. At B=0 always return a hidden index."""
    low = [b] * k
    high = [n] * k
    for (i, t), bit in zip(schedule(k, b, n), answers, strict=True):
        if bit:
            low[i] = max(low[i], t)
        else:
            high[i] = min(high[i], t - 1)
    if b and max(high) <= b:
        return k
    return max(range(k), key=lambda i: (high[i], low[i]))


def fixed_count(x):
    return 0 if x.b >= x.n else (x.k - 1) * (x.n - x.b) + int(x.b > 0)


def anchor(x):
    """Magnitude cap on the other k-2 terms in a two-coordinate hard slice."""
    if x.r < 1:
        return None
    residual = max(0, abs(x.s) - x.r + 1)
    if x.k == 2:
        return None if residual else x.b
    return max(x.b, (residual + x.k - 3) // (x.k - 2))


def lower(x):
    if x.k >= 4 and x.s == 0 and x.r == 0 and x.b < x.n:
        w = x.n - x.b
        return (x.k - 3) * w, w.bit_length()
    c = anchor(x)
    if c is None or c >= x.n:
        return 0, 0
    return (x.k - 1) * (x.n - c) + int(c > 0), zero_bounds(c, x.n)[0]


def kl_floor(x, eta, delta=0.05):
    if not 0 < eta < 0.5 or not 0 < delta < 0.5:
        raise ValueError("open probability interval required")
    c = anchor(x)
    if c is None or c >= x.n:
        return 0.0

    def div(p):
        return (1 - 2 * p) * log((1 - p) / p)

    return (x.n - c) * x.k * div(delta) / (2 * div(eta))


def width(x):
    """Return low, high, direction. Direction 0 means magnitudes."""
    if x.b >= x.n:
        return x.b, x.b, 0
    if x.k == 2 and abs(x.s) >= x.r:
        left = abs(x.s) - x.r
        right = min(abs(x.s) + x.r, 2 * x.n)
        lo = max(x.b, left // 2)
        hi = min(x.n, max(lo + 1, (right + 1) // 2))
        return lo, hi, 1 if x.s >= 0 else -1
    return x.b, x.n, 0


@lru_cache(None)
def protocol(x):
    if x.b >= x.n:
        return "visible", 0
    if x.k == 3 and x.r == 0 and x.s == 0:
        return "three_signs", 3 + int(x.b > 0)
    if x.k == 2 and x.r == 0 and x.s == 0:
        return "equal", int(x.b > 0)
    if x.k == 2 and x.r == 1:
        if not x.s:
            return "alternating", zero_bounds(x.b, x.n)[0]
        return "direct", len(fixed_questions(x.b, x.s, x.n)[0])
    lo, hi, sign = width(x)
    if lo == hi:
        return "saturated", 0
    return ("oriented" if sign else "magnitude"), (x.k - 1) * (hi - lo).bit_length() + 1


def fixed_upper(x):
    """A valid schedule need not use the sum-blind universal upper bound."""
    kind, d = protocol(x)
    q = fixed_count(x)
    if kind in ("equal", "direct", "visible", "saturated"):
        return min(q, d)
    if kind == "three_signs":
        return min(q, 3 + 3 * int(x.b > 0))
    if kind == "oriented":
        lo, hi, _ = width(x)
        return min(q, 2 * (hi - lo))
    return q


def binomial_error(m, eta):
    if m < 1 or m % 2 == 0 or not 0 <= eta < 0.5:
        raise ValueError("need an odd positive count and valid error")
    if eta == 0:
        return 0.0
    i = m // 2 + 1
    term = exp(
        lgamma(m + 1)
        - lgamma(i + 1)
        - lgamma(m - i + 1)
        + i * log(eta)
        + (m - i) * log1p(-eta)
    )
    tail = term
    while i < m and term > tail * 1e-16:
        term *= ((m - i) / (i + 1)) * (eta / (1 - eta))
        i += 1
        tail += term
    return tail


@dataclass(frozen=True)
class Channel:
    threshold: int
    error: float
    cost: float


@lru_cache(None)
def channel(method, depth, eta, delta=0.05, shared=False):
    if depth < 0 or not 0 <= eta < 0.5 or not 0 < delta < 0.5:
        raise ValueError("invalid channel")
    if not depth:
        return Channel(0, 0.0, 0.0)
    if method == "sequential":
        h = 1
        if eta:
            ratio = log((1 - eta) / eta)
            h = max(1, ceil(log(depth / delta - 1) / ratio))
            while h > 1 and (eta / (1 - eta)) ** (h - 1) <= delta / (depth - delta):
                h -= 1
        odds = (eta / (1 - eta)) ** h
        p = odds / (1 + odds)
        return (
            Channel(h, eta, float(h))
            if shared
            else Channel(h, p, h * (1 - 2 * p) / (1 - 2 * eta))
        )
    if method == "majority":
        left, right = 0, 0
        while binomial_error(2 * right + 1, eta) > delta / depth:
            right = 2 * right + 1
        while left < right:
            mid = (left + right) // 2
            if binomial_error(2 * mid + 1, eta) > delta / depth:
                left = mid + 1
            else:
                right = mid
        m = 2 * left + 1
    elif method in ("once", "triple"):
        m = 1 if method == "once" else 3
    else:
        raise ValueError(method)
    return Channel(m, eta if shared else binomial_error(m, eta), float(m))


@lru_cache(maxsize=8192)
def distribution(lo, hi, v, p):
    """Probability on terminal bins of a balanced search, plus expected depth."""
    pdf = np.empty(hi - lo + 1)

    def visit(l, u, m):
        if l == u:
            pdf[l - lo] = m
            return 0.0
        t = (l + u + 1) // 2
        q = (1 - p) if v >= t else p
        return m + visit(l, t - 1, m * (1 - q)) + visit(t, u, m * q)

    steps = visit(lo, hi, 1.0)
    pdf.setflags(write=False)
    return pdf, np.cumsum(pdf), steps


def expected(x, values, p):
    """Exact clean-label accuracy and expected logical depth, given per-bit error p."""
    if (
        len(values) != x.k
        or abs(sum(values) - x.s) > x.r
        or max(map(abs, values)) > x.n
        or not 0 <= p <= 0.5
    ):
        raise ValueError("outside the specified box")
    peak = max(x.b, *map(abs, values))
    good = [int(abs(v) == peak) for v in values] + [int(x.b == peak)]
    kind, depth = protocol(x)
    if kind == "visible":
        return 1.0, 0.0
    if kind == "saturated":
        return float(good[0]), 0.0
    if kind == "equal":
        if not x.b:
            return 1.0, 0.0
        return float((1 - p) + p * int(abs(values[0]) == x.b)), 1.0
    if kind == "three_signs":
        hit = 0.0
        for bits in product((0, 1), repeat=3):
            m = 1.0
            for bit, v in zip(bits, values):
                m *= 1 - p if bit == (v >= 0) else p
            idx = (
                bits.index(1)
                if sum(bits) == 1
                else bits.index(0) if sum(bits) == 2 else 0
            )
            if x.b:
                q = 1 - p if abs(values[idx]) >= x.b else p
                hit += m * (q * good[idx] + (1 - q) * good[-1])
            else:
                hit += m * good[idx]
        return hit, float(depth)
    if kind == "direct":
        queries, labels = fixed_questions(x.b, x.s, x.n)
        ans = []
        for letter, op, t in queries:
            z = values["AD".index(letter)]
            ans.append(z >= t if op == ">=" else z <= t)
        hit = 0.0
        for j, bits in enumerate(product((0, 1), repeat=len(queries))):
            prob = 1.0
            for bit, a in zip(bits, ans):
                prob *= 1 - p if bit == a else p
            hit += prob * good["ADK".index(labels[j])]
        return hit, float(depth)
    if kind == "alternating":
        l, u = max(0, x.b - 1), x.n
        pivot = (l + u + 1) // 2

        def walk(lo, hi, m):
            if lo == hi:
                return m * good[2 if lo < x.b else (lo - pivot) % 2], 0.0
            mid = (lo + hi + 1) // 2
            prob = 1 - p if abs(values[(mid - pivot) % 2]) >= mid else p
            a, c = walk(lo, mid - 1, m * (1 - prob))
            b, d = walk(mid, hi, m * prob)
            return a + b, c + d + m

        return walk(l, u, 1.0)
    lo, hi, sign = width(x)
    vals = tuple(sign * v if sign else abs(v) for v in values)
    # Distribution of the current largest bin and joint mass with a correct tag.
    # In ties we retain the previous winner, including K at the bottom bin.
    mass = np.zeros(hi - lo + 1)
    mass[0] = 1.0
    right = mass * (good[-1] if lo == x.b and x.b else good[0])
    steps = 0.0
    for i, v in enumerate(vals[:-1]):
        pdf, cdf, length = distribution(lo, hi, v, p)
        new = np.zeros_like(mass)
        new[1:] = pdf[1:] * np.cumsum(mass)[:-1]
        right = right * cdf + new * good[i]
        mass = mass * cdf + new
        steps += length
    # A last question is unnecessary when the champion is already in the top bin.
    yes = np.where(vals[-1] > np.arange(lo, hi + 1), 1 - p, p)
    yes[-1] = 0.0
    hit = float(np.sum(right * (1 - yes) + mass * yes * good[x.k - 1]))
    return hit, steps + float(mass[:-1].sum())
