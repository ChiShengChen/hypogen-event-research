"""Independent enumeration, exact noisy path oracle, and publication checks."""

import csv
from itertools import product, combinations
from math import comb
from functools import lru_cache
import numpy as np
import pytest
from research.multi_queries import (
    Box,
    fixed_count,
    fixed_upper,
    fixed_decode,
    schedule,
    lower,
    protocol,
    expected,
    channel,
    binomial_error,
    width,
    anchor,
    kl_floor,
)
from research.multi_study import ROOT, panel
from research.multi_budget import boundary, match, absorption, full_tail


def brute_minimum(x):
    """Enumerate subsets of all signed and magnitude cuts, including tie sets."""
    domain = [
        v for v in product(range(-x.n, x.n + 1), repeat=x.k) if abs(sum(v) - x.s) <= x.r
    ]
    all_mask = (1 << len(domain)) - 1
    tags = [0] * (x.k + 1)
    questions = set()
    for j, v in enumerate(domain):
        mag = list(map(abs, v)) + [x.b]
        for i, a in enumerate(mag):
            if a == max(mag):
                tags[i] |= 1 << j
    for i, absolute, t in product(range(x.k), (0, 1), range(1 - x.n, x.n + 1)):
        yes = sum(
            (1 << j)
            for j, v in enumerate(domain)
            if (abs(v[i]) if absolute else v[i]) >= t
        )
        if yes not in (0, all_mask):
            questions.add(min(yes, all_mask ^ yes))

    @lru_cache(None)
    def good(bits):
        return any((tag & bits) == bits for tag in tags)

    for size in range(len(questions) + 1):
        for qs in combinations(sorted(questions), size):
            undecided = [all_mask] if not good(all_mask) else []
            for q in qs:
                undecided = [
                    child
                    for z in undecided
                    for child in (z & q, z & ~q)
                    if not good(child)
                ]
            if not undecided:
                return size
    raise AssertionError(x)


@pytest.mark.parametrize("k,n", [(2, 3), (3, 2), (4, 1), (5, 1)])
def test_exact_minimum_with_arbitrary_signed_cuts(k, n):
    for b in range(n + 1):
        for s, r in [(0, 1), (1, 2), (-1, 2)]:
            x = Box(k, b, s, r, n)
            assert brute_minimum(x) == fixed_count(x) == lower(x)[0]


def test_anchor_and_exact_sum_bounds():
    for k, n in ((3, 2), (4, 1)):
        for s in range(k * n + 1):
            for b, r in product(range(n), range(2)):
                x = Box(k, b, s, r, n)
                f, d = lower(x)
                assert f <= brute_minimum(x) <= fixed_upper(x)
                assert d <= protocol(x)[1]
    assert anchor(Box(4, 0, 10, 2)) == 5
    assert kl_floor(Box(3, 0, 0, 1), 0.1) > 200


def test_universal_schedule_and_noiseless_oracle():
    for k, n in [(2, 7), (3, 3), (4, 2), (5, 1)]:
        for b in range(n + 1):
            qs = list(schedule(k, b, n))
            assert len(qs) == fixed_count(Box(k, b, 0, 1, n))
            for v in product(range(-n, n + 1), repeat=k):
                z = fixed_decode(k, b, n, (abs(v[i]) >= t for i, t in qs))
                mag = list(map(abs, v)) + [b]
                assert mag[z] == max(mag)
                for radius in range(4):
                    for s in {sum(v) - radius, sum(v), sum(v) + radius}:
                        x = Box(k, b, s, radius, n)
                        hit, q = expected(x, v, 0.0)
                        assert hit == 1.0 and q <= protocol(x)[1], (x, v)


def path_oracle(x, v, p):
    # Enumerate every answer string by recursion, avoiding the CDF recurrence.
    lo, hi, sgn = width(x)
    target = [sgn * z if sgn else abs(z) for z in v]
    mag = list(map(abs, v)) + [x.b]

    def branch(i, l, u, best, tag):
        if i == x.k - 1:
            if best == hi:
                return np.array([int(mag[tag] == max(mag)), 0.0])
            yes = 1 - p if target[i] > best else p
            return np.array(
                [yes * (mag[i] == max(mag)) + (1 - yes) * (mag[tag] == max(mag)), 1.0]
            )
        if l == u:
            return branch(i + 1, lo, hi, max(best, l), i if l > best else tag)
        t = (l + u + 1) // 2
        prob = 1 - p if target[i] >= t else p
        return (
            np.array([0.0, 1.0])
            + prob * branch(i, t, u, best, tag)
            + (1 - prob) * branch(i, l, t - 1, best, tag)
        )

    return branch(0, lo, hi, lo, x.k if lo == x.b and x.b else 0)


@pytest.mark.parametrize("p", [0.0, 0.1, 0.35, 0.5])
def test_probability_recursion(p):
    for x, v in [
        (Box(3, 1, 3, 1, 4), (1, 3, -1)),
        (Box(4, 0, 0, 2, 3), (-3, 0, 0, 2)),
        (Box(2, 0, -5, 2, 5), (-3, -2)),
        (Box(2, 0, 5, 2, 5), (2, 3)),
        (Box(3, 0, 0, 1, 2), (0, 1, -1)),
    ]:
        assert np.allclose(expected(x, v, p), path_oracle(x, v, p))
    # Each of the three sign questions is uninformative at error 1/2.
    assert expected(Box(3, 0, 0, 0, 5), (-3, 1, 2), 0.5)[0] == 0.5


def test_boundary_absorption_and_matched_mixture():
    for eta in (0.05, 0.1, 0.2, 0.3):
        for h in range(1, 8):
            e, c = boundary(h, eta)
            q = np.diag([1 - eta] * (2 * h - 2), 1) + np.diag([eta] * (2 * h - 2), -1)
            inv = np.linalg.inv(np.eye(2 * h - 1) - q)[h - 1]
            assert inv[0] * eta == pytest.approx(e)
            assert inv.sum() == pytest.approx(c)
            duration = absorption(h, eta)
            assert duration.sum() == pytest.approx(1.0)
            assert np.arange(len(duration)) @ duration == pytest.approx(c)
        for depth in (1, 7, 15, 22, 95):
            a = channel("majority", depth, eta)
            seq = channel("sequential", depth, eta)
            assert max(seq.error, a.error) * depth <= 0.05 + 1e-12
            if a.threshold > 1:
                assert binomial_error(a.threshold - 2, eta) * depth > 0.05
            if seq.threshold > 1:
                assert boundary(seq.threshold - 1, eta)[0] * depth > 0.05
            h, alpha, _ = match(min(eta, a.error), eta)
            assert 0 <= alpha <= 1
            assert alpha * boundary(h, eta)[0] + (1 - alpha) * boundary(h + 1, eta)[
                0
            ] == pytest.approx(a.error)
    assert full_tail(3, 15, 0.1, 105)[:2] == (67, 71)
    assert channel("sequential", 15, 0.1, shared=True).error == 0.1


def test_invalid_and_replay():
    with pytest.raises(ValueError):
        Box(1, 2, 1, 0)
    with pytest.raises(ValueError):
        channel("sequential", 1, 0.5)
    with pytest.raises(ValueError):
        expected(Box(2, 0, 0, 0), (2, 2), 0)
    with (ROOT / "cases.csv").open() as f:
        rows = list(csv.DictReader(f))
    with (ROOT / "bounds.csv").open() as f:
        records = list(csv.DictReader(f))
    assert len(rows) == 528 and len(records) == 2640
    primary = [z for z in rows if z["k"] == "3"]
    assert len(primary) == 192
    assert np.mean([float(z["sequential_answers"]) for z in primary]) == pytest.approx(
        51.08422885
    )
    for z, (_, _, v, x) in zip(primary, panel(3, 1), strict=True):
        assert z["mask"] and expected(x, v, 0.0)[0] == 1
        assert float(z["sequential_hit"]) >= 0.95
