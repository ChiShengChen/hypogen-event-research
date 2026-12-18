"""Exact checks for the controlled two-query experiment."""

import json

import pytest

from research.hypogen2.unified import utility


@pytest.fixture(scope="module")
def replay():
    result = utility.audit()
    assert result == json.loads(utility.ARCHIVE.read_text(encoding="utf-8"))
    return result


@pytest.mark.parametrize("pool", ["original", "same_event"])
def test_audit_replays_and_matches_the_finite_horizon_bound(replay, pool):
    result = replay if pool == "original" else replay[pool]
    assert result["cases"] == 54
    correct = result["regimes"]["matched"]
    # The planner can choose to imitate any of these policies or stop.
    assert all(m["voi_2_losses"] == 0 for m in correct.values())
    assert correct["voi_1"]["voi_2_wins"] > 0
    assert correct["best_fixed"]["gain_over_prior"] > 0
    for regime, policies in result["regimes"].items():
        for m in policies.values():
            assert m["net"] == pytest.approx(m["gross"] - m["cost"], abs=2e-9)
            assert 0 <= m["queries"] <= 2
        if regime in ("rare_answers", "no_signal"):
            assert policies["voi_2"]["gain_over_prior"] < 0
        # Precommitted checks cannot condition on the realized data law.
        for name in ("first", "prior", "best_fixed"):
            assert policies[name]["cost"] == correct[name]["cost"]


def test_branching_and_set_payoffs_use_the_same_objective():
    plan = next(utility.designs())
    trees, predicted = utility.policies(plan)
    # A and B share a stance and one of two evidence items.
    assert utility.payoff(plan, ("A", "B"), {"A", "B"}) == pytest.approx(
        0.8 + 0.9 + 0.4 + 0.2 - 2 * 0.05 - 0.35 / 2
    )
    assert utility.payoff(plan, ("A", "B"), {"A"}) == pytest.approx(
        0.8 + 0.4 + 0.2 - 2 * 0.05 - 0.8
    )
    assert {leaf.history for leaf in trees["first"]} == {
        (("A", a),) for a in ("support", "contradict", "unknown")
    }
    assert len({tuple(k for k, _ in leaf.history) for leaf in trees["best_fixed"]}) == 1
    paths = {tuple(k for k, _ in leaf.history) for leaf in trees["voi_2"]}
    assert paths == {("B",), ("B", "A"), ("B", "C")}
    # The first observation costs 0.03 even on the 10% unknown branch.
    score = utility.evaluate(plan, trees["voi_2"])
    assert score["queries"] == pytest.approx(1.9)
    assert score["cost"] == pytest.approx(1.9 * 0.03)
    assert score["net"] == pytest.approx(predicted)


def test_no_information_stops_only_if_the_planner_knows_it():
    plan = next(utility.designs())
    law = utility.truth(plan, "no_signal")
    assert law.instruments[0].reliability == 0.5
    assert plan.instruments[0].reliability == 0.85
    calibrated, _ = utility.policies(law)
    for name in ("best_fixed", "voi_1", "voi_2"):
        assert calibrated[name] == calibrated["prior"]
    original, _ = utility.policies(plan)
    prior = utility.evaluate(law, original["prior"])
    for name in ("first", "best_fixed", "voi_1", "voi_2"):
        misled = utility.evaluate(law, original[name])
        assert misled["gross"] <= prior["gross"] + 1e-10
        assert misled["net"] < prior["net"]


def test_horizon_is_hard_even_if_optimizer_asks_again():
    plan = next(utility.designs())
    # An accidentally inflated budget would permit a third check on this tree.
    plan.budget = 3 * plan.instruments[0].cost
    with pytest.raises(AssertionError, match="two-check horizon"):
        utility.policies(plan)


def test_same_event_full_overlap_and_cost_of_misspecification(replay):
    cards = utility.SAME_EVENT
    assert cards == {
        k: {"id": k, "quality": 1.0, "stance": "event", "evidence_ids": ["one_event"]}
        for k in ("A", "B", "C")
    }
    plan = next(utility.designs())
    assert utility.payoff(plan, ("A", "C"), {"A", "C"}, cards) == pytest.approx(
        2.0 + 0.4 + 0.2 - 2 * 0.05 - 0.35
    )
    regimes = replay["same_event"]["regimes"]
    correct = regimes["matched"]
    assert correct["voi_2"]["net"] > correct["prior"]["net"]
    for regime in ("no_signal", "rare_answers"):
        row = regimes[regime]
        assert row["prior"]["net"] == correct["prior"]["net"]
        assert row["voi_2"]["net"] < row["prior"]["net"]
        assert row["voi_2"]["losses_to_prior"] > 27
