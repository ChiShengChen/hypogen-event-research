"""Optional V14 numerical experiments. No API keys, network or application writes."""

from random import Random
import pytest

np = pytest.importorskip("numpy")
from research.joint_sets.robust import commitment, transfer
from research.joint_sets.robust.core import Check, Problem, family, beliefs, BITS, FLIPS
from research.joint_sets.robust.simulate import draw, original, trial
from research.joint_sets.robust.analysis import curve, features, integral_weights
from research.joint_sets.robust.diagnose import root_values


def test_all_link_signs_and_marginals():
    p = [0.12, 0.85, 0.5, 0.7]
    parents = [0, 1, 1]
    odds = [4.0, 0.1, 10.0]
    distributions, independent = family(p, parents, odds)
    np.testing.assert_allclose(independent @ BITS, p)
    for mask, weights in enumerate(distributions):
        np.testing.assert_allclose(weights @ BITS, p)
        for j, i in enumerate(parents):
            pairs = 2 * BITS[:, i].astype(int) + BITS[:, j + 1]
            a, b, c, d = np.bincount(pairs, weights=weights)
            assert a * d / (b * c) == pytest.approx(
                1 / odds[j] if FLIPS[mask, j] else odds[j]
            )


def test_invalid_graph_or_prior():
    with pytest.raises(ValueError):
        family([0.2] * 4, [0, 2, 1], [4] * 3)
    with pytest.raises(ValueError):
        transfer.problem().solve(np.array([0.1] * 16))
    with pytest.raises(ValueError):
        family([0.1, 0.5, 0.2, 0.8], [0, 1, 2], [1, -1, 2])


def test_rho_zero_reproduces_application():
    rng = Random(1832)
    for _ in range(8):
        cards, parents, odds, p, checks = draw(rng)
        graphs, i = family(p, parents, odds)
        model = Problem(cards, checks)
        _, value = original(cards, parents, odds, p, checks)
        models = beliefs(graphs, i, rho=0)
        policies = [model.solve(models[k]) for k in "NSR"]
        for policy in policies:
            assert policy.value == pytest.approx(value, abs=1e-10)
            np.testing.assert_allclose(policy.by_world, policies[0].by_world)


@pytest.mark.parametrize(
    "reliability,availability,price,budget",
    [
        (0.5, 1, 0.01, 0.28),
        (0.9, 0, 0.02, 0.28),
        (0.99, 1, 4.0, 8.0),
        (1.0, 1.0, 0.05, 0.04),
    ],
)
def test_stop(reliability, availability, price, budget):
    cards, parents, odds, p, _ = draw(Random(531))
    check = Check(1, reliability, availability, price)
    task = Problem(cards, [check], budget)
    for model in beliefs(*family(p, parents, odds)).values():
        policy = task.solve(model)
        assert isinstance(policy.decisions[()], tuple)
        assert not policy.by_world[:, 4:].any()


def test_paid_unknown_cost_and_exact_value():
    cards = [dict(quality=1.0, stance="up", evidence_ids=["s"])] * 4
    model = Problem(cards, [Check(1, 1.0, 0.75, 0.1)], targets=(1,))
    policy = model.solve(np.ones(16) / 16)
    assert policy.decisions[()] == 1
    assert policy.replay({1: 2})[1] == (1,)
    np.testing.assert_allclose(policy.by_world[:, 5], 0.1)
    assert policy.value == pytest.approx(0.75 * 0.5 * 1.55 + 0.25 * 0.35 - 0.1)


def test_polynomial_integral_and_all_crossings():
    weights = integral_weights()
    assert sum(weights) == pytest.approx(1)
    # Composite-free Simpson is exact for a cubic.
    values = np.arange(8) ** 2
    f = curve(values)
    assert weights @ values == pytest.approx((f(0) + 4 * f(0.25) + f(0.5)) / 6)
    test = np.polynomial.Polynomial.fromroots([0.12, 0.33, 0.73])
    assert features(-test)["roots"] == pytest.approx([0.12, 0.33, 0.73])
    assert features(-test)["first"] == pytest.approx(0.12)


def test_regret_and_world_scores():
    data, check = trial(Random(987))
    assert data.shape == (6, 8, 6)
    assert 0 <= check["max_bound_fraction"] <= 1 + 1e-10
    assert np.max(data[:, :, 4]) <= 2 + 1e-10
    assert np.max(data[:, :, 5]) <= 0.28 + 1e-10


def test_cross_fitted_no_future_or_self():
    rows = transfer.records()
    held = [r for r in rows if r["year"] == 2025]
    assert len(held) == 42
    for r in held:
        past = transfer.training(rows, r)
        assert len(past) == 13 * (1 + r["q"])
        assert all(
            x["ticker"] != r["ticker"]
            and x["filed"] < r["filed"]
            and x["quarter"] < r["quarter"]
            for x in past
        )
    assert not set(transfer.TARGETS).intersection(transfer.problem().checks)


def test_independent_analytic_stopping_check_and_commitment():
    task = transfer.problem()
    data = transfer.records()
    p, o = transfer.fit(transfer.training(data, data[-1]))
    models = beliefs(*family(p, [0, 1, 2], o))
    menu = commitment.menu(task)
    for name, priors in models.items():
        stop, gain = root_values(priors, 0.08)
        r = task.solve(priors)
        assert stop + max(gain, 0) == pytest.approx(r.value)
        j, v, a, net = commitment.best(menu, priors, 0.08)
        assert (priors @ net).min() == pytest.approx(v + max(0, a))
        assert v + max(a, 0) >= r.value - 1e-10
        if name != "R":
            assert v + max(a, 0) == pytest.approx(r.value)
        assert commitment.best(menu, priors, 0.0)[2] >= -1e-10


def test_all_probes_hidden_unless_paid():
    task = transfer.problem()
    priors = family([0.55, 0.42, 0.48, 0.43], [0, 1, 2], [7, 20, 12])[0]
    for prior in [priors, priors[:1]]:
        solution = task.solve(prior)
        for bits in BITS.astype(int):
            h, chosen, score = transfer.settle(task, solution, bits)
            assert all(q in (0, 3) for q, _ in h)
            assert set(chosen) <= set(transfer.TARGETS)
            assert score[5] == pytest.approx(0.08 * len(h))
