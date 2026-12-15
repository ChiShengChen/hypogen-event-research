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
