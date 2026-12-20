"""Synthetic V22 model, historical isolation, benchmark accounting and ranking."""

from math import log

import pytest
from pydantic import ValidationError

from research.hypogen2.desk_v21.fit import raw_features
from research.hypogen2.desk_v22 import diagnostics, fit, score
from research_app import analyst_core
from research_app.desk import excess, workflow
from research_app.desk.examples import integrated_example
from research_app.desk.excess_weights import WEIGHTS


def test_pair_of_benchmarks_and_omission():
    sample = integrated_example()["submission"]
    item = workflow.Submission(**sample, request_id="test-excess-22")
    report = workflow.generate(item, [])
    x = report["excess_v22"]
    assert x["due"] == "2027-09"
    assert x["status"] == "research" and x["published"] is False
    assert x["vs_peers"] == pytest.approx(0.024107127150901377)
    assert x["vs_market"] == pytest.approx(x["vs_peers"] + x["implied_sector_spread"])
    assert x["vs_peers"] == pytest.approx(x["peer_without_eps"] + x["eps_delta"])
    request = item.core_request().model_dump(mode="json")
    for field in ("research_options", "pricing"):
        request.pop(field)
        research = analyst_core.analyze(analyst_core.AnalystRequest(**request)).research
        if field == "research_options":
            assert research["excess_v22"] == x
        else:
            assert research["excess_v22"] == {"status": "no_market", "published": False}


@pytest.mark.parametrize(
    "foreign", ["peerReturn", "marketReturn", "excess", "excess_v22"]
)
def test_no_future_labels_at_boundary(foreign):
    sub = workflow.Submission(
        **integrated_example()["submission"], request_id="test-excess-22"
    )
    body = sub.core_request().model_dump(mode="json")
    body["research_options"][foreign] = 0.2
    with pytest.raises(ValidationError):
        analyst_core.AnalystRequest(**body)


def test_earnings_sensitivity_and_refit():
    plain = excess.predict([0, 0, 0], WEIGHTS)
    assert not any(plain.values())
    changed = excess.predict([0.3, 0, 0], WEIGHTS)
    assert changed["vs_peers"] > 0
    assert changed["peer_without_eps"] == 0
    large = excess.predict(
        [0.5, 0, 0], WEIGHTS | {"market": (10, 0, 0), "peer": (-10, 0, 0)}
    )
    assert (large["vs_market"], large["vs_peers"]) == (0.25, -0.25)


@pytest.mark.parametrize("x", [(1.0, 0, 0), (0, 0), (0, 0, float("nan"))])
def test_bad_features(x):
    with pytest.raises(ValueError):
        excess.predict(x, WEIGHTS)


def test_paired_shrinkage_erases_month_effect_and_guards_cutoff():
    obs = [
        ("2022-06", (0.0, 1, 0), (0.1, 0.2)),
        ("2022-06", (0.5, 1, 0), (0.2, -0.1)),
        ("2023-03", (-0.4, 0, 1), (-0.9, 0.8)),
    ]
    b = fit.coefficients(obs)
    assert b["market"] == pytest.approx((0.025 / 10.125, 0, 0))
    assert b["peer"] == pytest.approx((-0.075 / 10.125, 0, 0))
    assert b["peer_without_eps"] == (0, 0)
    with pytest.raises(ValueError):
        fit.coefficients(obs + [("2023-05", *obs[0][1:])])


def benchmark():
    fields = {"code": "0001", "month": "2025-06", "sector": "製造", "peers": 8}
    return (
        {"month": "2025-06", "code": "0001", "spot": 100, "actual": 95},
        fields | {"peerReturn": -0.20, "marketReturn": 0.1, "excess": 0.15},
        fields | {"vintage": "2025-04", "hasPeers": True},
    )


def test_relative_to_negative_industry_is_not_absolute_direction():
    market, peer = fit.checked_targets(*benchmark())
    assert (market, peer) == pytest.approx((-0.15, 0.15))


@pytest.mark.parametrize(
    "i,change",
    [
        (0, {"actual": 0}),
        (0, {"code": "0002"}),
        (1, {"peerReturn": 0.1, "excess": -0.15}),
        (1, {"excess": -0.05}),
        (1, {"sector": "其他"}),
        (2, {"vintage": "2025-05"}),
        (2, {"peers": 4}),
        (2, {"hasPeers": False}),
        (2, {"month": "2024-06"}),
    ],
)
def test_benchmark_validation(i, change):
    rows = benchmark()
    rows[i].update(change)
    with pytest.raises(ValueError):
        fit.checked_targets(*rows)


def test_v26_factor_removal_and_clean_features():
    row = {"spot": 40, "v26": 52, "eps": 8, "spotPE": 10, "threshold": 4}
    assert raw_features(row)[0] == log(2)
    future = row | {"actual": 0, "revised": -5, "realized": -1, "peerReturn": 10}
    assert raw_features(row) == raw_features(future)
    d = diagnostics.remove_eps(row)
    assert (1 + d["no_eps_factor"]) * (1 + d["eps_only"]) == pytest.approx(1.3)
    assert d == diagnostics.remove_eps(future)


def test_mid_ranks_with_ties_and_no_cross_industry_credit():
    assert score.ranks([4, 1, 3, 3]) == [4, 1, 2.5, 2.5]
    group = [
        {"v22": 0, "target": v, "sector": sec}
        for v, sec in [(1, "A"), (2, "A"), (0, "B")]
    ]
    assert score.rank_metrics(group, "v22") == {
        "ic": None,
        "pairs": 1,
        "agreement": 0.5,
    }
    for row in group:
        row["v22"] = -row["target"]
    assert score.rank_metrics(group, "v22")["ic"] == pytest.approx(-1)
    assert score.rank_metrics(group, "v22")["agreement"] == 0


def test_only_mutual_peers_in_same_month():
    base = {
        "month": "2024-09",
        "change": 0.1,
        "v20": 0,
        "v22": 0.1,
        "without_eps": 0,
        "eps_only": 0.1,
    }
    a, b = (
        base | {"code": "A", "peers": ["B"]},
        base | {"code": "B", "peers": ["A"], "change": 0, "v22": 0},
    )
    assert diagnostics.mutual_pairs([a, b])["agreement"]["v22"] == 1
    assert diagnostics.mutual_pairs([a, b | {"peers": []}])["pairs"] == 0
    assert diagnostics.mutual_pairs([a, b | {"month": "2025-09"}])["pairs"] == 0
    with pytest.raises(ValueError):
        diagnostics.mutual_pairs([a, a])


def test_consistent_aggregate_denominators_and_pairing():
    import json
    from pathlib import Path

    root = Path(fit.__file__).parent
    stats = json.loads((root / "summary.json").read_text())
    extra = json.loads((root / "diagnostics.json").read_text())
    assert stats["training"]["n"] == 359
    assert extra["earlier"]["n"] == 724
    overlap = stats["desk_overlap"]
    assert overlap["peer"]["n"] + overlap["excluded"]["no_benchmark"] == 540
    assert extra["desk_mutual"]["eligible"] == 540
    for panel, n in [(stats["test"], 490), (overlap, 58)]:
        for name in ("market", "peer"):
            report = panel[name]
            assert sum(m["n"] for m in report["monthly"].values()) == n == report["n"]
            for base, diff in report["paired"].items():
                errors = report["scores"]
                assert diff["mae_gain"] == pytest.approx(
                    errors[base]["mae"] - errors["v22"]["mae"]
                )
            for key in ("zero", "v35", "v22", "without_eps"):
                pooled = (
                    sum(m["n"] * m[key]["mae"] for m in report["monthly"].values()) / n
                )
                assert pooled == pytest.approx(report["scores"][key]["mae"])
