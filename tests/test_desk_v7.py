from copy import deepcopy

import pytest

from research_app import analyst_v3
from research_app.desk import shadow, turns
from research_app.desk.examples import example


def pair():
    data = analyst_v3.Input(**example()["data"])
    r = analyst_v3.forecast(data)
    r["v6_shadow"] = shadow.compare(data, r)
    return data, r


def test_skip():
    d, r = pair()
    assert turns.review(d, r)["status"] == "before_holdout"
    r["v6_shadow"]["reason"] = "months"
    assert turns.review(d, r)["status"] == "months"
    d.packet.quarters[-1].eps = 0.0
    assert turns.review(d, r)["status"] == "zero"


def test_score_readonly():
    d, r = pair()
    r["period"] = "2026Q2"
    old = deepcopy(r)
    s = turns.review(d, r)
    assert s["score"] == pytest.approx(0.41275737, abs=0.00001)
    assert r == old and len(s["terms"]) == 3
    r["actual"] = {"eps": -100}
    assert turns.review(d, r) == s


def test_quota():
    rs = [
        dict(period="2026Q3", code=str(i), turn_v7=dict(status="research", score=0.1))
        for i in reversed(range(6))
    ]
    rs.append(dict(period="2026Q3", code="a", turn_v7=dict(status="zero")))
    assert turns.queue(rs) == ["0", "1"]
    with pytest.raises(ValueError):
        turns.queue(rs + rs)
    with pytest.raises(ValueError):
        turns.queue(rs, 0)
    rs[0]["period"] = "2026Q2"
    with pytest.raises(ValueError):
        turns.queue(rs)
