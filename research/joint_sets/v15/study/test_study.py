"""Independent checks of C0, calibration, isolation and numerical decision rules."""

from itertools import product
import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("sklearn")
from research.joint_sets.v15.study import design as d, learn as l, policy as pol, external as ext
from research.joint_sets.robust.core import FLIPS
from research.joint_sets.robust.diagnose import root_values


def small():
    p, pa, w, world, t, c = map(np.array, zip(*(d.draw(i) for i in range(14))))
    return l.Evidence(p, pa, t, c), w, world


def test_free_signal_counterexample():
    # Same X and Y marginals. Each row specifies P(X=1 | Y=0), P(X=1 | Y=1).
    beliefs = np.array([[0.6, 0.9], [0.9, 0.6]])
    returns = 2 * beliefs - 1
    stop = max(0, returns.mean(axis=1).min())
    plans = list(product((0, 1), repeat=2))
    fixed = max((returns * np.array(plan)).mean(axis=1).min() for plan in plans)
    recursive = np.maximum(0, returns.min(axis=0)).mean()
    assert [stop, fixed, recursive] == pytest.approx([0.5, 0.5, 0.2])


def test_perturbed_priors_and_marginals():
    e, w, world = small()
    for i, mask in enumerate(FLIPS):
        est = l.joint(e, w * np.where(mask, -1, 1))
        np.testing.assert_allclose(est, world[:, i], atol=1e-11)
    raw = l.raw_odds(e.tables)
    np.testing.assert_allclose(l.log_odds(e, l.rho(e, raw)), raw, atol=1e-10)
    np.testing.assert_allclose(l.joint(e, raw) @ l.BITS, e.p, atol=1e-10)


def test_zero_and_one():
    e, w, world = small()
    m = l.distributions(e, 0.0, 1.0)
    np.testing.assert_allclose(m["global"], m["nominal"])
    np.testing.assert_allclose(m["adaptive"], m["independent"])


def test_history_no_label_features():
    e, _, _ = small()
    x = l.features(e)
    assert np.isfinite(x).all()
    np.testing.assert_allclose(x[-3:], l.features(e.subset(slice(-1, None))))
    assert set(vars(e)) == {"p", "parents", "tables", "copies"}


def test_query_choice_and_fee():
    e, _, world = small()
    for fee in d.FEES:
        ids = pol.choose(world[:, 0], fee)
        for g, i in zip(world[:, 0], ids):
            start, v = root_values(g[None, :], fee)
            assert g @ (pol.gross[i] - fee * pol.questions[i]) == pytest.approx(
                start + max(0, v)
            )
    for k in (0, 1, 2):
        ids = pol.choose(world[:, 0], 0.04, k)
        assert np.all(pol.questions[ids] == k)


def test_same_spending_not_same_count_per_tree():
    _, _, world = small()
    target = world[:, 0]
    for n in (0, 0.2, 1.0, 1.4, 2.0):
        values = pol.fixed_match(target, target, 0.04, n)
        assert values[:, 1].mean() == pytest.approx(n)


def test_committed_ignores_free_observation():
    e, _, _ = small()
    sets = l.scenarios(e)
    for ps in sets:
        scores = (pol.gross @ ps.T).min(axis=1)
        assert scores[pol.start >= 0].max() >= scores[pol.start < 0].max() - 1e-10
        assert scores.max() >= pol.game(0).solve(ps).value - 1e-10


def test_paired_inference_and_tie_order():
    assert d.choose(np.ones((3, 11))) == 0
    z = np.zeros(2000)
    c = d.compare(dict(nominal=z, mixture=z, adaptive=z + 1, **{"global": z}))
    assert all(r["lo"] == r["hi"] == 1 for r in c.values())


def test_filing_and_digit_isolation():
    panel = ext.read("panel")
    assert len({row["accession"] for row in panel}) == len(panel)
    digits = set()
    for src, k, train, test, ids in ext.folds():
        if src == "filing":
            assert all(
                r["issuer"] == k and r["filed"] >= "2026"
                for r in panel
                if r["accession"] in ids
            )
            assert len(train) == sum(
                r["issuer"] != k and r["filed"] < "2026" for r in panel
            )
        else:
            assert not digits.intersection(ids)
            digits.update(ids)
        assert not set(pol.task.checks).intersection((1, 2))
    assert len(digits) == 1797
