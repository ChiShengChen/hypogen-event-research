"""Independent grid checks, replay snapshots and counterexamples."""

from itertools import product
import csv
import pytest

from research.noisy_closed import closed, verify
from research.noisy_disclosure import View, Rule, A, D, K, fit, prior_rule
from research.noisy_exact_check import check
from research.noisy_study import ROOT, SOURCE, certify, evaluate, external, mask, stat


@pytest.mark.parametrize("n,count", [(1, 3240), (2, 51840), (3, 524160)])
def test_arbitrary_boolean_policies_and_symmetric_prior_vertices(n, count):
    assert check(n)["policies"] == count


def test_invalid_views_and_noise():
    for args in [(1, 1, 0, 1), (-1, 0, 0, 1), (1, 3, 4, 1), (0, 0, 0, 0)]:
        with pytest.raises(ValueError):
            View(*args)
    x = View(1, 2, 4, 3)
    for rates in [(), (-0.01,), (0.51,)]:
        with pytest.raises(ValueError):
            fit(x, 2, rates)
    with pytest.raises(ValueError):
        fit(x, 0)


def test_boundary_and_asymmetry():
    for sign in (-1, 1):
        x = View(1, *sorted((2 * sign, 4 * sign)), 5)
        assert prior_rule(x) == Rule("abs", 1, K, A)
        # At half the nearest sum, A can only tie or lose.
        assert closed(x).credit(sign, {D}, 0.1) == 0.9
        assert closed(x).credit(2 * sign, {A}, 0.1) == 0.9
    x = View(1, 5, 5, 5)
    # Under a point mass at (4,1), an admissible constant A beats the formula.
    assert Rule("skip", 0, A, A).credit(4, {A}, 0.1) > closed(x).credit(4, {A}, 0.1)
    for x in (View(0, 0, 0, 5), View(1, 0, 0, 5), View(0, -1, 1, 5), View(5, -9, 9, 5)):
        verify(x)


def test_same_observation_conflicting_labels():
    x = mask(-9, 1, [-1, 0], 1)
    assert x == View(1, -9, -7, 100)
    assert fit(x)[0.1].certainty == (False, False, True, (-4, -5, -3))
    left, right = [
        dict(id="t", year=2020, total=-9, eps=1, scale=1, y=dict(P=-4, V=v, M=-1, F=0))
        for v in (-5, -3)
    ]
    a, b = [evaluate([z], 2, (0.1,))[0] for z in (left, right)]
    assert (a["actual"], b["actual"]) == ("V", "P")
    assert all(a[k] == b[k] for k in a if k.startswith(("rule_", "prior_")))
    assert a["safe"] + b["safe"] == 1


def test_posterior_optima_against_naive_threshold_search():
    from math import exp

    for x in [
        View(1, -2, 0, 3),
        View(0, -1, 2, 4),
        View(2, 4, 6, 5),
        View(1, -6, -3, 4),
    ]:
        cases = []
        n = x.limit
        for a, d in product(range(-n, n + 1), repeat=2):
            if x.lo <= a + d <= x.hi:
                m = [x.b, abs(a), abs(d)]
                cases.append(
                    (
                        a,
                        {i for i, v in enumerate(m) if v == max(m)},
                        exp(-(a * a + d * d) / 8),
                    )
                )

        def utility(r):
            return sum(w * r.credit(a, h, 0.1) for a, h, w in cases) / sum(
                w for a, h, w in cases
            )

        rules = [
            Rule(kind, t, i, j)
            for kind, t, i, j in product(
                ("signed", "abs"), range(-n, n + 2), range(3), range(3)
            )
        ]
        plan = fit(x)[0.1]
        assert utility(plan.rules["free"]) == pytest.approx(max(map(utility, rules)))
        for name in ("skip", "fixed", "safe", "recode", "free"):
            assert utility(plan.rules[name]) == pytest.approx(plan.objective[name])


def test_panel_replay():
    data = list(external())
    with SOURCE.open() as f:
        assert len({r["url"] for r in csv.DictReader(f)}) == 12
    assert all(sum(z["y"].values()) == z["total"] for z in data)
    rows = evaluate(data, 2, (0.1,))
    s = stat("all", rows)
    assert (s["sources"], s["masks"], s["ordered"], s["wins"], s["losses"]) == (
        48,
        288,
        576,
        78,
        0,
    )
    assert s["safe"] == pytest.approx(0.8359375)
    assert next(certify(rows)) == dict(
        group="all",
        masks=288,
        exact_cut=38,
        exact_a=38,
        exact_full=85,
        same_a_disjoint=250,
    )
    with (ROOT / "paired.csv").open() as f:
        assert list(csv.DictReader(f)) == [
            {k: str(v) for k, v in r.items()} for r in rows
        ]
