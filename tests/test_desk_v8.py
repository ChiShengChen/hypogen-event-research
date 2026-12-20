from copy import deepcopy

import pytest

from research_app import analyst_v3
from research_app.desk import inquiry as iq
from research_app.desk import shadow, turns
from research_app.desk.examples import example


def case():
    d = analyst_v3.Input(**example()["data"])
    r = analyst_v3.forecast(d)
    r["v6_shadow"] = shadow.compare(d, r)
    r["turn_v7"] = turns.review(d, r)
    return d, r


def test_no_future_weights():
    d, r = case()
    old = deepcopy(r)
    a = iq.review(d, r)
    assert a["status"] == "skip" and "options" not in a
    assert (
        a["eps_low"] <= r["v6_shadow"]["eps"] + 1e-10
        and a["eps_high"] >= r["v6_shadow"]["eps"] - 1e-10
    )
    assert r == old
    r["shares_m"] = None
    assert "gross" not in iq.review(d, r)


def test_cost_sign_and_abstain():
    r = dict(eps=-0.2, scale=10, base=[5, 8, 1], lastyear=[8, 4, 0])
    assert iq.revise(r, 1, 5) == pytest.approx(0.1)
    assert iq.revise(r, 0, 20) == pytest.approx(0.1)
    assert iq.revise(r, 0, None) == -0.2
    assert iq.plan(r, [{"gain": 0}] * 9) is None
    assert iq.plan(r, [{"gain": j} for j in range(9)]) == 2


def test_single_older_lookup(monkeypatch):
    from research_app.desk import inquiry_weights

    monkeypatch.setattr(inquiry_weights, "WEIGHTS", [{"gain": 1}] * 9)
    d, r = case()
    r["turn_v7"]["status"] = "research"
    a = iq.review(d, r)
    assert a["status"] == "answered" and a["target"] == d.packet.quarters[0].period
    assert a["answer"] == pytest.approx(iq.ratios(d.packet.quarters[0])[0])
    d.packet.quarters = d.packet.quarters[-4:]
    b = iq.review(d, r)
    assert b["status"] == "missing" and b["eps"] == r["v6_shadow"]["eps"]
