"""Synthetic V9 paths, pairing and leakage checks. No financial archive needed."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from research.hypogen2.desk_v9 import evaluate as ev
from research_app.desk import workflow
from research_app.desk.examples import example
from research_app.desk.horizon import Pricing, project, value


def prices(**kwargs):
    return {
        "code": "0001",
        "as_of": "2025-09-30",
        "close": 45,
        "comparable": True,
        "history_pe": {f"2025-{i:02d}": 12 for i in [1, 2, 3, 5, 7, 8]},
        "peers": {str(1000 + i): 14 for i in range(5)},
        "source": "https://example.org/price",
        "locator": "synthetic",
    } | kwargs


def item():
    return dict(
        id="0001-2025Q3",
        period="2025Q3",
        snapshot="2025-09-30",
        name="test",
        group="D",
        past=[1, 1, 1, 1],
        eps_v4=1.5,
        eps_v6=2.0,
        **prices(),
    )


def truth(**kw):
    return {
        "id": "0001-2025Q3",
        "actual": [2.0, 1, 1, 1],
        "prices": [62] + [48] * 11,
        "cash": 2,
        "due": "2026-09-30",
        "strict": True,
        "exact": True,
        "matched": True,
        "action": False,
    } | kw


def test_causal_paths():
    p = project([1, 2, 3, 4], 3, 5)
    assert p["paths"]["persist"] == [5, 4, 4, 4.5]
    assert p["paths"]["reverse"] == [5, 0, 2, 3.5]
    assert p["band"] == [10.5, 17.5]
    assert p["persist_if"] == "above" and p["threshold"] == 3
    assert project([1, 2, 3, 4], 3, 1)["threshold"] is None
    assert project([1, 2, 3, 4], 3, -1)["persist_if"] == "below"


def test_factorial_prices_and_cash():
    p = ev.predict(item())
    v = p["market"]
    assert v["combined"] == 12 and v["spot"] == 11.25
    assert v["prices"] == {
        "flat": 45,
        "trailing_history": 48,
        "v6_spot": 56.25,
        "v4_history": 54,
        "eps_only": 60,
        "pe_only": 54,
        "both": 60,
    }
    assert v["implied_eps"] == 3.75
    r = ev.settle(p, truth())
    assert r["price_errors"]["both"] == pytest.approx(100 * 12 / 45)
    assert r["total_return"] == pytest.approx(5 / 45)
    assert r["touch"] and r["end"] < 60 and r["eps_errors"]["v6"] == 0
    assert r["next"] == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"history_pe": {"2025-10": 4}},
        {"history_pe": {"2024-09": 4}},
        {"as_of": "2025-09-21"},
        {"peers": {"0001": 1}},
        {"peers": {"X": 1}},
        {"close": 0},
        {"close": float("nan")},
        {"future_close": 100},
        {"history_pe": {"2025-03": -1}},
        {"comparable": 1},
    ],
)
def test_market_boundaries(kwargs):
    with pytest.raises(ValidationError):
        Pricing(**prices(**kwargs))


def test_identity_and_sources():
    a = example()
    a["request_id"] = "sample-000000"
    with pytest.raises(ValidationError):
        workflow.Submission(**a, pricing=prices())
    a["data"]["packet"]["as_of"] = "2025-09-30"
    with pytest.raises(ValidationError):
        workflow.Submission(**a, pricing=prices(code="9999"))
    s = workflow.Submission(**a, pricing=prices())
    assert workflow.sources(s)[-1]["url"] == prices()["source"]
    base = workflow.Submission(**a)
    assert "pricing" not in base.model_dump(mode="json")
    old = workflow.generate(base, [])
    new = workflow.generate(s, [])
    assert new.pop("horizon_v9")["published"] is False
    assert old.pop("horizon_v9")["valuation"]["status"] == "no_market"
    assert old.pop("guard_v10")["status"] == "no_market"
    assert new.pop("guard_v10")["published"] is False
    plain, priced = old.pop("expectation_v15"), new.pop("expectation_v15")
    for key in ("repricing_v16", "multiple_v17"):
        assert old.pop(key)["status"] == "no_market"
        assert new.pop(key)["published"] is False
    assert old.pop("excess_v22") == {"published": False, "status": "no_market"}
    assert new.pop("excess_v22") == {"published": False, "status": "loss"}
    assert plain["fiscal"] == priced["fiscal"]
    assert plain["rolling"]["status"] == "no_market"
    assert old == new


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"peers": {}}, "short_peers"),
        ({"history_pe": {}}, "short_history"),
        ({"history_pe": {f"2025-{i:02d}": 10 for i in range(1, 7)}}, "short_history"),
        ({"comparable": False}, "basis"),
    ],
)
def test_abstain(change, reason):
    p = value(project([1] * 4, 1, 1), Pricing(**prices(**change)))
    assert p["status"] == reason and p.get("prices", {}).get("both") is None


def test_near_zero_and_zero_scenario():
    m = Pricing(**prices())
    assert value(project([0.1, 0.2, -0.3, 0], 1, 1), m)["status"] == "loss"
    x = value(project([1] * 4, 1, -4), m)
    assert x["status"] == "forecast_loss" and x["prices"]["both"] is None
    assert x["prices"]["v4_history"] == 48
    assert value(project([1] * 4, 1, -2), m)["band"] is None


def test_future_outcomes_cannot_change_the_call():
    x = item()
    p = ev.predict(x)
    initial = deepcopy(p)
    for y in (
        truth(action=True),
        truth(actual=[None] * 4),
        truth(prices=[None] * 12),
        truth(actual=[-10] * 4),
    ):
        ev.settle(p, y)
        assert p == initial == ev.predict(x)
    with pytest.raises(ValueError):
        ev.settle(p, truth(id="9999-2025Q3"))
    with pytest.raises(ValueError):
        ev.settle(p, truth(due="2026-08-31"))


def test_masking_earnings_and_prices_separately():
    p = ev.predict(item())
    rows = [
        ev.settle(p, t)
        for t in (
            truth(),
            truth(action=True),
            truth(prices=[None] * 12),
            truth(actual=[None] * 4),
        )
    ]
    stats = ev.summarize(rows)
    assert stats["n"] == 4 and stats["eps_n"] == stats["price_n"] == 2
    assert stats["price_status"] == {"action": 1, "scored": 2, "missing_end": 1}
    assert ev.touched(4, 5, [6, 4, 6]) and ev.touched(5, 5, [6, 6]) is None
    assert ev.touched(4, 5, [4, None]) is None
    assert ev.paired(rows, "eps", "v6", "v4", draws=100) is None
    rows.append(dict(rows[0], code="0002"))
    assert ev.paired(rows, "eps", "v6", "v4", draws=100)["ci95"] == [-0.5, -0.5]


def test_right_derivative_controls_all_positive_weights():
    from research.hypogen2.desk_v9.diagnostics import shrinkage

    def case(target, end):
        return {
            "price_status": "scored",
            "close": 100,
            "end": end,
            "market": {"prices": {"both": target}},
        }

    data = [case(103, 105), case(95, 106), case(98, 100)]
    a = shrinkage(data)
    assert a["flat_right_derivative_pp"] == pytest.approx(4 / 3)
    assert a["nonnegative_weight_cannot_improve"]
    assert all(error >= a["grid"]["0"] for error in a["grid"].values())
    assert not shrinkage([data[0]])["nonnegative_weight_cannot_improve"]
    assert shrinkage([]) is None


def test_reports_exclude_ytd_and_diluted(tmp_path):
    from research.hypogen2.desk_v9.supplement import filing

    f = tmp_path / "example.html"

    def tag(name, start, num):
        return f'<ix:nonFraction name="ifrs-full:{name}EarningsLossPerShare" contextRef="From2025{start}To20250630" unitRef="EarningsPerShare" scale="0" sign="-">{num}</ix:nonFraction>'

    f.write_text(
        "<title> 0001 2025Q2 Financial report</title>"
        + tag("Basic", "0401", 0.51)
        + tag("Basic", "0101", 1.95)
        + tag("Diluted", "0401", 1.9)
    )
    assert filing(f, "0001") == {"2025Q2": -0.51}
    with pytest.raises(ValueError):
        filing(f, "0002")


def test_blank_eps_is_missing(tmp_path):
    from research.hypogen2.desk_v9.supplement import earnings

    f = tmp_path / "synthetic.html"

    def row(q, value):
        return (
            f'<tr><td><a href="?kind=0001&y=1140{q}">114年0{q}季</a></td>'
            + "<td>x</td>" * 5
            + f"<td>{value}</td></tr>"
        )

    f.write_text(
        "<title>測試(0001)季損益表</title>"
        + row(1, "")
        + row(2, "0.00")
        + row(3, "-0.38")
    )
    assert earnings(f, "0001") == {"2025Q2": 0.0, "2025Q3": -0.38}


def test_missing_end_cannot_be_filled_by_previous_month():
    row = ev.settle(ev.predict(item()), truth(prices=[101] * 11 + [None]))
    assert row["price_status"] == "missing_end" and row["eps_status"] == "scored"
    assert "price_errors" not in row


def test_missing_valuation_cannot_move_eps():
    ref = ev.predict(item())
    missing = ev.predict(dict(item(), close=None))
    assert ref["projection"] == missing["projection"]
    assert missing["status"] == "no_market"
    assert ev.settle(missing, truth())["eps_status"] == "scored"
