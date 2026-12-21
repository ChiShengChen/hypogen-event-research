"""Fresh, synthetic observations. No company-level benchmark inputs in this repo."""

from dataclasses import asdict, replace
from hashlib import sha256

import pytest

from research.hypogen2.reasoning_r8.blind import answer, panel
from research.hypogen2.reasoning_r8.evaluation import experiment
from research.hypogen2.reasoning_r8.pipeline import locked
from research_app.cross_source import (
    Measure,
    compare_context,
    industry,
    outside,
    review,
    scope_review,
    shipment_check,
    triangulate,
)
from research_app.market_evidence import cost_panel, price_volume
from research_app.mechanism_study import research
from research_app.mechanism_tests import Probe, design, entropy, plan, rivals

END = "2026-05-31"
OLD = {"R": 100, "C": 60, "E": 30, "O": 10}
NEW = {"R": 120, "C": 72, "E": 30, "O": 18}


def firm(i, quote, sic="1234"):
    cik = str(i).zfill(10)
    a = f"{cik}-26-000001"
    r = {
        "issuer": cik,
        "quote": quote,
        "kind": "report",
        "filed": "2026-04-21",
        "role": "attribution",
        "accession": a,
        "sha256": sha256(cik.encode()).hexdigest(),
        "id": sha256(quote.encode()).hexdigest(),
        "url": f"https://www.sec.gov/Archives/edgar/data/{i}/{a.replace('-', '')}/a.htm",
    }
    return {
        "cik": cik,
        "sic": sic,
        "company": f"Maker{i}",
        "end": "2026-03-31",
        "accepted": "2026-04-21T11:20:00Z",
        "passages": [r],
        "history": {"2025Q1": {"level": OLD}, "2026Q1": {"level": NEW}},
    }, r


A, S = firm(1, "Higher volumes lifted sales to Maker2, our customer, by ten percent.")
B, T = firm(
    2, "Increased volumes of capped glass vials met demand from industrial customers."
)
C, U = firm(
    3, "Labor stoppages led to lower volumes and a reduction in vial shipments."
)
D = Measure(
    "one",
    "pair",
    "vials",
    "accepted deliveries",
    "west",
    "2026-01-01",
    "2026-03-31",
    "pieces",
    10,
    15,
)
E = replace(D, group="two")


def test_scope_and_order():
    assert industry(A, A) == 0
    assert industry(A, dict(B, sic="1235")) == 3
    assert industry(A, dict(B, end="2026-02-28")) == 0
    assert outside(A, [A], [S], "volume", END) is None
    assert (
        outside(A, [dict(C, sic="1235"), B], [S], "volume", END)["issuer"] == B["cik"]
    )
    with pytest.raises(ValueError):
        outside(A, [B, B], [S], "volume", END)


@pytest.mark.parametrize(
    "bad",
    [
        {"issuer": "other"},
        {"filed": "2026-06-01"},
        {"url": "http://example.com"},
        {"kind": "release"},
        {"id": "bogus"},
        {"quote": "changed"},
        {"sha256": "x"},
        {"accession": "bad"},
    ],
)
def test_provenance(bad):
    with pytest.raises(ValueError):
        outside(A, [dict(B, passages=[dict(T, **bad)])], [S], "volume", END)


def test_reprints_and_status():
    copy, _ = firm(4, S["quote"].replace("ten", "12"))
    assert outside(A, [copy], [S], "volume", END) is None
    assert compare_context([S], None)["status"] == "no_peer"
    assert compare_context([S], {"record": S})["status"] == "dependent"
    x = outside(A, [B], [S], "volumes", END)
    assert compare_context([S], x)["status"] == "parallel"
    assert scope_review([S], x)["decision"] == "context_only"
    q = outside(A, [C], [S], "volumes", END)
    assert compare_context([S], q)["status"] == "divergent"
    assert compare_context([S], dict(x, level=2))["status"] == "insufficient_scope"


def test_intent_is_not_outcome():
    f, _ = firm(7, "Our focus is to seek higher volumes through expansion into retail.")
    x = outside(A, [f], [S], "volumes", END)
    assert scope_review([S], x)["decision"] == "defer"


def test_conflict_and_dependence():
    y = triangulate(
        A, S, D, [(B, T, E, "customer", True), (B, T, E, "customer", True)], END
    )
    assert y["origins"] == 1 and y["status"] == "aligned"
    assert not y["causal_identification"]
    other = replace(E, group="third", low=-20, high=-2)
    n = (C, U, other, "supplier", True)
    assert triangulate(A, S, D, [n], END)["status"] == "opposed"
    assert (
        triangulate(A, S, D, [n, (B, T, E, "customer", True)], END)["status"]
        == "conflicting"
    )


@pytest.mark.parametrize(
    "patch",
    [
        {"group": "one"},
        {"metric": "orders"},
        {"product": "cases"},
        {"unit": "USD"},
        {"low": 0},
        {"end": "2026-03-30"},
        {"subject": "unrelated"},
        {"region": "east"},
    ],
)
def test_defer(patch):
    x = triangulate(A, S, D, [(B, T, replace(E, **patch), "competitor", False)], END)
    assert x["status"] == "defer" and not x["origins"]


def test_review_trace():
    w = {"firm": B, "record": T, "measure": asdict(E), "role": "customer"}
    args = {
        "claim": {"firm": A, "record": S, "measure": asdict(D)},
        "witnesses": [w],
        "cutoff": END,
    }
    assert review(args)["status"] == "defer"
    w["relationship"] = {"source": S, "counterparty": "Maker2"}
    assert review(args)["status"] == "aligned"
    w["relationship"]["counterparty"] = "Maker9"
    assert review(args)["status"] == "defer"
    with pytest.raises(ValueError):
        review(dict(args, cutoff="2026-03-31"))


def test_lag():
    args = {
        "items": True,
        "relationship": "sales to Maker2",
        "invoice_unit": "pallet",
        "dispatch_unit": "pallet",
    }
    assert shipment_check(A, S, B, T, END, **args)["decision"] == "defer"
    assert (
        shipment_check(A, S, B, T, END, **args, lag_days=0, ratio=1)["decision"]
        == "comparable"
    )
    assert (
        shipment_check(A, S, B, T, END, **args, lag_days=2, ratio=1)["decision"]
        == "defer"
    )


def test_market_math():
    parts = price_volume([2, 1], [50, 70])
    assert parts["change"] == 30 and parts["price"] == 60 and parts["volume"] == -30
    with pytest.raises(ValueError):
        price_volume([0, 1], [2, 1])
    x = {
        "firm": A,
        "p": S,
        "q": firm(1, "Gallons increased.")[1],
        "origin": "a",
        "series": ["price", "USD", "gallon", "prior", A["end"]],
        "price": [2, 1],
        "quantity": [50, 70],
    }
    assert not cost_panel([x], END)[0]["consistent"]
    with pytest.raises(ValueError):
        cost_panel([x, x], END)


@pytest.mark.parametrize(
    "now,path",
    [
        (NEW, "sales"),
        ({"R": 100, "C": 78, "E": 30, "O": -8}, "margin"),
        ({"R": 100, "C": 60, "E": 40, "O": 0}, "burden"),
    ],
)
def test_paths(now, path):
    p = rivals(OLD, now)
    assert p["path"] == path and p["models"][0]["path"][0] != p["models"][1]["path"][0]
    assert sum(p["contributions"].values()) == pytest.approx(now["O"] - OLD["O"])
    assert rivals(OLD, OLD)["models"] == []


def test_research():
    _f, r = firm(1, "Operating expenses decreased because rent fell.")
    h = dict(A, passages=[S, r])
    for mode in ("active", "fixed"):
        x = research(h, [B], cutoff=END, mode=mode)
        assert x["readings"] == 3 and x["first"]["id"] != x["second"]["id"]
        assert not x["identified"]
    assert research(h, [], cutoff=END, mode="writer", question="rent")["readings"] == 2
    with pytest.raises(ValueError):
        research(A, [B], cutoff=END)


def test_known_information():
    p = Probe("signal", (1, 0), 0.75, 0, "group")
    assert entropy([1, 1]) == 1 and p.gain([1, 1]) == 0.75
    assert p.posterior([1, 1], None) == (0.5, 0.5)
    assert p.posterior([1, 1], True) == (1, 0)
    assert not plan([1, 1], [p], used=["group"])
    assert not plan([1, 1], [replace(p, cost=0.76)])
    assert not plan([1, 1], [replace(p, cost=0.1)], budget=0.05)
    assert (
        design([1, 1], [p, p.__class__("second", (1, 0), 0.5, 0, "group")])["gain"]
        == 0.75
    )


def test_known_design():
    z = experiment()
    assert z["optimal_top1"]["accuracy"] >= max(
        x["accuracy"] for x in z["fixed"].values()
    )
    assert z["optimal_information"]["entropy"] <= min(
        x["entropy"] for x in z["fixed"].values()
    )
    assert all(x["mass"] == pytest.approx(1.0) for x in z["fixed"].values())
    assert design([0.99, 0.01], [Probe("x", (0.8, 0.2))], goal="top1")["name"] is None
    assert (
        design([0.99, 0.01], [Probe("x", (0.8, 0.2))], goal="information")["name"]
        == "x"
    )
    with pytest.raises(ValueError):
        Probe("x", (1.0, -1))
    with pytest.raises(ValueError):
        design([0.5, 0.5], [], goal="unknown")
    with pytest.raises(ValueError):
        plan([0.5, 0.5], [Probe("x", (0.1, 0.1, 0.1))])
    with pytest.raises(ValueError):
        entropy([0, 0])


def test_blind_invalid(tmp_path):
    assert answer([["x"], ["x"]], "x", 0) is None
    assert answer([["x", "a", "b", "c", "d", "e", -101]], "x", 1) is None
    with pytest.raises(ValueError):
        panel([{}] * 31)
    with pytest.raises(FileNotFoundError):
        locked(tmp_path)


def test_reference_sensitivity():
    from research_app.market_evidence import reference_check

    z = reference_check(
        [9, 9, 16], [10, 10, 10], [{"price_delta": 1}, {"price_delta": -1}]
    )
    assert z["sign_matches"] == 1 and not z["stable_direction"]
    assert z["exclude_month_change"] == [2.5, 2.5, -1]
    assert not z["identifies_pass_through"]
    with pytest.raises(ValueError):
        reference_check([1, 2], [2, 3, 4], [{"price_delta": 1}])
    with pytest.raises(ValueError):
        reference_check([1, 2, 3], [2, 3, float("nan")], [{"price_delta": 1}])
