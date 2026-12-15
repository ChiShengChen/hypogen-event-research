"""Exercise V6 without requiring network access or downloading a tokenizer."""
from pathlib import Path

import pytest

from research.adaptive_generation.v17.replay import Replay
from research_app import allocation
from research_app.adapters import with_generation
from research_app.competing import collect
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import V6, configure


def test_budget_config(monkeypatch):
    identity = {}
    monkeypatch.setenv("RESEARCH_TOKEN_EXTRA_BUDGET", "-1")
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v5")
    configure(identity)
    assert "token_extra_budget" not in identity
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v6")
    with pytest.raises(ValueError, match="EXTRA_BUDGET"):
        configure({})
    monkeypatch.delenv("RESEARCH_TOKEN_EXTRA_BUDGET")
    configure(identity)
    assert identity["token_extra_budget"] == 128 and identity["token_efficiency"] == V6


def test_shared_vs_equal(monkeypatch):
    rows = [dict(id="a", quote="demand"), dict(id="b", quote="supplier"),
            dict(id="c", quote="competitor")]
    packet = dict(event_text="supply chain", evidence=rows)
    initial = dict(bull=rows[:1], bear=rows)
    # Count only marked disclosures for an exact synthetic budget boundary.
    monkeypatch.setattr(allocation, "token_count", lambda: lambda text: text.count('"id":') * 10)
    identity = dict(token_efficiency=V6, token_extra_budget=10)
    same, log = allocation.allocate(packet, initial, identity, equal=True)
    assert same == initial and log["remaining"] == 10
    final, log = allocation.allocate(packet, initial, identity)
    assert final["bull"] == rows[:2] and initial["bull"] == rows[:1]
    assert log["spent"] == {"bull": 10, "bear": 0}
    assert log["steps"][0]["units"] == 2 and log["remaining"] == 0
    assert log["stop"] == "budget"


@pytest.mark.parametrize("budget,stop", [(0, "zero_budget"), (128, "tokenizer_unavailable"),
                                         (10000, "no_new_channel")])
def test_v6_drafts_and_review(monkeypatch, budget, stop):
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v6")
    monkeypatch.setenv("RESEARCH_TOKEN_EXTRA_BUDGET", str(budget))
    monkeypatch.setenv("RESEARCH_TOKEN_CACHE_DISCOUNT", "0")
    monkeypatch.setattr(allocation, "token_count", lambda: None if budget == 128 else len)
    engine = with_generation(Replay(), "v20")
    path = Path(__file__).resolve().parents[1] / "research_app/examples/asml-q3.json"
    context = build_context(Event.model_validate_json(path.read_bytes()))
    # The replay responses cite Costco. Supply a visible ASML ID so review actually runs.
    engine.responses["bull"]["case"]["evidence_ids"] = ["asml-q3:actual"]
    context["evidence"].append(dict(context["evidence"][0], synthetic=True, id="fake"))
    _, audit = collect(engine, context)
    log = audit["routing"]["allocation"]
    assert log["stop"] == stop
    assert sum(log["spent"].values()) + log["remaining"] == budget
    assert len(engine.calls) == 5 and engine.calls[-1]["evidence"] == context["evidence"][:-1]
    for call in engine.calls[:4]:
        panel = audit["stance_evidence"][call["stance"]]
        assert panel["included"] == [r["id"] for r in call["evidence"]]
        assert set(panel["protected"]) <= set(panel["included"])
        assert "fake" not in panel["included"] + panel["omitted"]
    assert bool(log["steps"]) == (budget == 10000)


@pytest.mark.parametrize("bad", ["nan", "inf", "-0.01"])
def test_v7_cost_config(monkeypatch, bad):
    monkeypatch.setenv("RESEARCH_TOKEN_COST_PER_100", bad)
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v6")
    configure({})
    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v7")
    with pytest.raises(ValueError, match="COST_PER_100"):
        configure({})


def test_v7_recompute_and_stop(monkeypatch):
    from research_app.token_efficiency import V7

    rows = [dict(id=c, quote="no economic keywords") for c in "abcd"]
    initial = {"base": rows[:1], "bear": rows}
    packet = dict(event_text="", evidence=rows)
    monkeypatch.setattr(allocation, "token_count", lambda: lambda text: text.count('"id":') * 10)
    monkeypatch.setattr(allocation, "predict", lambda rows, p, r:
                        (0.9 if r["id"] == "c" else 0.5) if len(p) == 1 else 0.01)
    identity = dict(token_efficiency=V7, token_extra_budget=100, token_cost_per_100=0.2)
    final, log = allocation.allocate(packet, initial, identity)
    assert final["base"] == [rows[0], rows[2]] and final["bear"] == rows
    assert log["remaining"] == 90 and log["stop"] == "nonpositive_gain"
    assert log["rejected"]["net"] < 0
    assert len(log["steps"]) == 1
    identity["token_extra_budget"] = 9
    assert allocation.allocate(packet, initial, identity)[1]["stop"] == "budget"


def test_v7_integration(monkeypatch):
    from research_app.token_efficiency import V7

    monkeypatch.setenv("RESEARCH_TOKEN_EFFICIENCY", "v7")
    monkeypatch.setenv("RESEARCH_TOKEN_EXTRA_BUDGET", "8000")
    monkeypatch.setenv("RESEARCH_TOKEN_COST_PER_100", "0.1")
    monkeypatch.setenv("RESEARCH_TOKEN_CACHE_DISCOUNT", "0")
    monkeypatch.setattr(allocation, "token_count", lambda: len)
    engine = with_generation(Replay(), "v20")
    assert engine.identity["token_efficiency"] == V7 and engine.identity["token_weights"]
    path = Path(__file__).resolve().parents[1] / "research_app/examples/asml-q3.json"
    context = build_context(Event.model_validate_json(path.read_bytes()))
    engine.responses["bull"]["case"]["evidence_ids"] = ["asml-q3:actual"]
    _, audit = collect(engine, context)
    log = audit["routing"]["allocation"]
    assert log["cost_per_100"] == 0.1 and log["stop"] == "nonpositive_gain"
    assert log["steps"] and all(s["net"] > 0 for s in log["steps"])
    assert engine.calls[-1]["evidence"] == context["evidence"]
    for call in engine.calls[:4]:
        actual = [r["id"] for r in call["evidence"]]
        panel = audit["stance_evidence"][call["stance"]]
        assert actual == panel["included"] and set(panel["protected"]) <= set(actual)
