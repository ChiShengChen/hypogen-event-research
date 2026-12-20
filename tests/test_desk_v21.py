"""Synthetic tests for market context, correlated mixtures and selective coverage."""

from math import log, sqrt
from statistics import NormalDist

import pytest
from pydantic import ValidationError

from research.hypogen2.desk_v21 import fit, replay
from research_app import analyst_core
from research_app.desk import joint, workflow
from research_app.desk.examples import integrated_example
from research_app.desk.transmission import MarketSnapshot


def sample():
    return integrated_example()["submission"]


def origin(**changes):
    return MarketSnapshot(**(sample()["research_options"]["market"] | changes))


@pytest.mark.parametrize(
    "breadth,prior,vol,state,side",
    [
        (0.40, 0.58, 1, "decline", -1),
        (0.60, 0.60, 0.7, "advance", 1),
        (0.4001, 0.2, 0.99, "mixed", None),
        (0.60, 0.40, 1.24, "reversal", None),
        (0.39, 0.61, 1.25, "stress", None),
        (0.8, 0.75, 2.1, "stress", None),
    ],
)
def test_market_boundaries(breadth, prior, vol, state, side):
    r = joint.regime(origin(breadth=breadth, prior_breadth=prior, turbulence=vol))
    assert r["state"] == state and r["direction"] == side


@pytest.mark.parametrize(
    "change",
    [
        {"published": "2026-09-01"},
        {"published": "2026-09-26"},
        {"obtained": "2026-10-01"},
        {"obtained": "2026-09-29"},
        {"source": "http://example.org/foo"},
        {"n": 599},
        {"n": True},
        {"breadth": 1.01},
        {"turbulence": -1},
        {"prior_breadth": -0.1},
        {"outcome": 0},
        {"month": "2026-08", "published": "2026-08-31", "obtained": "2026-08-31"},
    ],
)
def test_market_receipt_rejected(change):
    sub = sample()
    sub["research_options"]["market"].update(change)
    with pytest.raises(ValidationError):
        workflow.Submission(**sub, request_id="market-bad-21")


def test_isolated_outputs_and_source():
    sub = sample()
    item = workflow.Submission(**sub, request_id="market-synthetic-21")
    assert any(x["item"] == "market_breadth" for x in workflow.sources(item))
    report = workflow.generate(item, [])
    research = analyst_core.analyze(item.core_request()).research
    assert research["core_version"] == "1.4"
    assert research["regime_v19"]["state"] == "reversal"
    assert 0 < research["joint_v20"]["p_up"] < 1
    assert research["selective_v21"]["status"] == "selected"
    assert all(report[k] == v for k, v in research.items())
    sub["research_options"].pop("market")
    plain = workflow.Submission(**sub, request_id="market-synthetic-22")
    assert "market" not in plain.model_dump(mode="json")["research_options"]
    control = workflow.generate(plain, [])
    for k in ("regime_v19", "joint_v20", "selective_v21"):
        assert report.pop(k)["published"] is False
        assert control.pop(k)["status"] == "missing_market"
    assert report == control


def test_positive_pair_and_loss_mixture():
    model = {
        "eps": (0.2,),
        "pe": (-0.1,),
        "cov": (0.09, -0.04, 0.04),
        "loss": (0.2, -0.15, 0.1),
    }
    dist = joint.forecast([1], model, 40)
    assert dist["log_return_sd_positive"] == pytest.approx(sqrt(0.05))
    positive = NormalDist(0.1, sqrt(0.05))
    loss = NormalDist(-0.15, 0.1)
    lo, hi = dist["interval80"]
    for price, q in (
        (lo, 0.1),
        (dist["price"], 0.5),
        (hi, 0.9),
        (40, 1 - dist["p_up"]),
    ):
        t = log(price / 40)
        assert 0.8 * positive.cdf(t) + 0.2 * loss.cdf(t) == pytest.approx(q)
    free = joint.forecast([1], model, 40, independent=True)
    assert free["log_return_sd_positive"] == pytest.approx(sqrt(0.13))
    assert free["interval80"][0] < lo < hi < free["interval80"][1]
    assert joint.forecast([1], model, 80)["price"] == pytest.approx(2 * dist["price"])


@pytest.mark.parametrize(
    "prob,other,state,status,side",
    [
        (0.6, 0.51, "decline", "selected", 1),
        (0.4, 0.49, "advance", "selected", -1),
        (0.6, 0.5, "decline", "unstable", None),
        (0.4, 0.5001, "advance", "unstable", None),
        (0.95, 0.8, "stress", "stress", None),
        (0.59, 0.9, "advance", "low_confidence", None),
        (0.5, 0.51, "mixed", "unstable", None),
    ],
)
def test_gate(prob, other, state, status, side):
    result = joint.gate(state, prob, [other] + [prob] * 7)
    assert result["direction"] == side and result["status"] == status
    with pytest.raises(ValueError):
        joint.gate(state, prob, [prob] * 7)


def test_paired_ridge_preserves_price_identity():
    g, r = fit.paired_ridge([(1.0, 0.1, 0.2), (-1.0, 0.3, 0.1)])
    assert g[0] + r[0] == pytest.approx((0.3 - 0.4) / 12)
    with pytest.raises(ValueError):
        fit.fit([("2022-03", (1,), 0.2, 0.3)], 1)


def test_coverage_and_paired_denominators():
    rows = [
        {"sides": {"v15": a, "v21": b}, "code": "0001", "actual": c}
        for a, b, c in [(1, -1, -1), (1, None, 1), (None, -1, 1)]
    ]
    assert replay.accuracy(rows, "v21")["coverage"] == pytest.approx(2 / 3)
    assert replay.accuracy(rows, "v21")["hits"] == 1
    assert replay.contrast(rows, "v21", "v15") == {"n": 1, "delta": 1, "ci95": [1, 1]}
    assert replay.accuracy([], "v21")["accuracy"] is None


def test_extra_origins_do_not_read_settlement_or_revised_fields():
    snap = origin()
    control = {**joint.MODELS["full"], "eps": (0.1, 0.1, 0.1), "pe": (0.1, 0.1, 0.1)}
    data = {
        "code": "0001",
        "month": "2026-09",
        "spot": 20,
        "spotPE": 10,
        "eps": 1.5,
        "threshold": 1.7,
        "v26": 22,
    }
    first = replay.external_call(data, snap, joint.MODELS, control, control)
    assert first == replay.external_call(
        data | {"actual": 1, "realized": -2, "revised": 100},
        snap,
        joint.MODELS,
        control,
        control,
    )
