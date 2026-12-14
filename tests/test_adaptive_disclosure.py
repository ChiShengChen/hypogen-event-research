"""Independent brute-force checks of the depth-two solver and noiseless bounds."""

from collections import defaultdict
from functools import lru_cache
from itertools import product, combinations
import csv
import numpy as np
import pytest

from research.adaptive_certificate import verify, zero_bounds, zero_path
from research.adaptive_disclosure import Mass, optimize, replay, cuts, answer
from research.adaptive_study import ROOT
from research.noisy_disclosure import View, states, weights, fit
from research.noisy_study import external, examples


def brute_zero(n, b):
    # Restrict to A=x>=0, D=-y<=0. Every allowed question on this quadrant
    # is a threshold of x or y, possibly complemented.
    cells = [(x, y) for x, y in product(range(n + 1), repeat=2) if abs(x - y) <= 1]
    tags = []
    for x, y in cells:
        peak = max(b, x, y)
        tags.append({k for k, v in enumerate((b, x, y)) if v == peak})
    universe = frozenset(range(len(cells)))
    tests = [
        frozenset(i for i, c in enumerate(cells) if c[k] >= t)
        for k in (0, 1)
        for t in range(1, n + 1)
    ]

    @lru_cache(None)
    def done(ids):
        return bool(set.intersection(*(tags[i] for i in ids)))

    @lru_cache(None)
    def depth(ids):
        if done(ids):
            return 0
        return 1 + min(
            max(depth(ids & q), depth(ids - q)) for q in tests if ids & q and ids - q
        )

    for size in range(2 * n + 1):
        for qs in combinations(tests, size):
            parts = defaultdict(set)
            for i in universe:
                parts[tuple(i in q for q in qs)].add(i)
            if all(done(frozenset(z)) for z in parts.values()):
                return depth(universe), size
    raise AssertionError


@pytest.mark.parametrize("n", range(1, 7))
def test_adaptive_and_fixed_depth_against_bruteforce(n):
    for b in range(n + 1):
        assert brute_zero(n, b) == zero_bounds(b, n)
        if b < n:
            for a, d in product(range(-n, n + 1), repeat=2):
                if abs(a + d) <= 1:
                    _, path = zero_path(b, n, a, d)
                    assert path[0][0] == "A"


def test_all_signs_and_endpoints():
    for n in range(1, 13):
        for b in range(n + 2):
            for s in range(-2 * n, 2 * n + 1):
                _, upper = verify(b, s, n)
                if s:
                    assert upper <= 2
                else:
                    assert upper == zero_bounds(b, n)[0]


def direct(x, eta, cost, reject):
    a, d, h = states(x)
    w = weights(x, a, d, 2)
    n = len(cuts(x))
    vals = np.column_stack([h, np.full(len(a), reject or 0.0)])
    responses = np.array(
        [[answer(x, q, aa, dd) for aa, dd in zip(a, d)] for q in range(2 * n)]
    )
    prob = eta + (1 - 2 * eta) * responses

    def stop(m):
        return (m @ vals).max()

    def extra(m):
        return np.array(
            [stop(m * z) + stop(m * (1 - z)) - cost * m.sum() for z in prob]
        )

    v0 = stop(w)
    result = defaultdict(list)
    for z in prob[:n]:
        parts = [w * (1 - z), w * z]
        t = [stop(m) for m in parts]
        qs = [extra(m) for m in parts]
        result["one"].append(sum(t) - cost)
        result["fixed2"].append(max(qs[0] + qs[1]) - cost)
        result["adaptive2"].append(sum(max(v) for v in qs) - cost)
        result["stop_only"].append(
            max(np.maximum(qs[0], t[0]) + np.maximum(qs[1], t[1])) - cost
        )
        for key, ids in [
            ("same", slice(None, n)),
            ("switch", slice(n, None)),
            ("adaptive", slice(None)),
        ]:
            result[key].append(sum(max(u, max(v[ids])) for u, v in zip(t, qs)) - cost)
    best = {
        k: max(v) if k in ("fixed2", "adaptive2") else max([v0] + v)
        for k, v in result.items()
    }
    best["pre"] = max(best["fixed2"], best["one"])
    best["none"] = v0
    return best


@pytest.mark.parametrize(
    "eta,cost,reject",
    [(0, 0, None), (0.1, 0.02, None), (0.2, 0.01, 0.8), (0.5, 0.1, 0.8)],
)
def test_values_and_path_replay(eta, cost, reject):
    for x in [
        View(1, -1, 1, 3),
        View(0, 2, 4, 3),
        View(2, -4, -2, 3),
        View(1, -4, 0, 3),
    ]:
        plans = optimize(Mass(x), eta, (cost,), reject)[cost]
        truth = direct(x, eta, cost, reject)
        a, d, _ = states(x)
        w = weights(x, a, d, 2)
        for k, p in plans.items():
            if k != "greedy":
                assert p.prior == pytest.approx(truth[k], abs=1e-10)
            vals = np.array(
                [replay(x, p, i, j, eta, cost, reject) for i, j in zip(a, d)]
            )
            assert w @ vals[:, 3] == pytest.approx(p.prior, abs=1e-10)
            assert w @ vals[:, 2] == pytest.approx(p.prior_questions, abs=1e-10)
            assert (vals[:, 5] <= vals[:, 4]).all()


def test_noiseless_shared_flips_and_baseline():
    for x in (View(1, -9, -7, 100), View(0, -1, 1, 6)):
        plans = optimize(Mass(x), 0.1, (0,))[0]
        assert plans["one"].prior == pytest.approx(fit(x)[0.1].objective["free"])
        for p in plans.values():
            for e in (0, 0.1, 0.5):
                a, d = x.lo // 2, x.hi // 2
                assert replay(x, p, a, d, e, 0)[2] == pytest.approx(
                    replay(x, p, a, d, e, 0, correlated=True)[2]
                )


def test_published_panel_and_primary():
    with (ROOT / "cases.csv").open() as f:
        rows = list(csv.DictReader(f))
    with (ROOT / "certificates.csv").open() as f:
        cert = list(csv.DictReader(f))
    assert len(rows) == 576 and len(cert) == 288
    assert [sum(int(r["lower"]) == d for r in cert) for d in (1, 2, 7)] == [38, 221, 29]
    plans = {}
    for row, (raw, pair, i, j, x) in zip(rows, examples(external())):
        assert (row["id"], row["A"], row["D"]) == (raw["id"], i, j)
        if x not in plans:
            plans[x] = optimize(Mass(x))[0.02]
        for k, p in plans[x].items():
            v = replay(x, p, raw["y"][i], raw["y"][j], 0.1, 0.02)
            for idx, metric in [(0, "hit"), (2, "questions"), (3, "net")]:
                assert float(row[k + "_" + metric]) == pytest.approx(v[idx], abs=1e-9)
    assert np.mean(
        [float(r["adaptive_net"]) - float(r["pre_net"]) for r in rows]
    ) == pytest.approx(0.005607639, abs=1e-9)
