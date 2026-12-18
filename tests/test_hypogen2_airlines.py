from fractions import Fraction as F

import pytest

from research.hypogen2 import airlines
from research_app.enrichment import digest


def test_replay_recovers_each_archived_threshold():
    rows = airlines.replay()
    cases = {c["id"]: c for c in airlines.cases()}
    assert len(rows) == len({r["id"] for r in rows}) == 12
    assert {r["id"] for r in rows if r["met"]} == {
        "2024-AAL",
        "2025-AAL",
        "2025-DAL",
        "2025-LUV",
        "2025-JBLU",
        "2025-ALK",
    }
    for r in rows:
        case = cases[r["id"]]
        assert digest(case["card"]) == r["card_sha256"]
        assert case["source"] == r["candidate_source"]
        assert r["prior_reported"] < r["cutoff"] < r["reported"]
        # The published operands alone should suffice to reproduce the statistic.
        value, formula, unit, *_ = airlines._metric(r["id"], r["prior"], r["observed"])
        assert (value, formula, unit) == (F(r["exact"]), r["formula"], r["unit"])
        assert abs(value - F(r["actual"])) <= F(1, 2 * 10**10)
        assert r["met"] == (value < 0 if r["expected"] == "<0" else value > 0)

    by_id = {r["id"]: F(r["exact"]) for r in rows}
    assert by_id["2024-AAL"] == 13202 - 65144 * F(12978, 60020)
    assert by_id["2024-DAL"] == F(13841, 65241) - F(13205, 60804)
    assert by_id["2024-LUV"] == 6712 - 6409 - 2 * (38221 - 35505) * F(6409, 35505)
    assert by_id["2025-AAL"] == 65762 - 65144
    assert by_id["2025-DAL"] == 66417 - 13841 / F(13867, 66417)
    assert by_id["2025-UAL"] == (70088 - 84347 * F(67064, 79678)) * F(13680, 67064)
    assert by_id["2025-ALK"] == (20179 - 15309) * F(2651, 15309)


def test_reject_different_questions_before_reading_outcomes(monkeypatch):
    cases = airlines.cases()
    cases[-1]["card"]["question"] += "?"
    monkeypatch.setattr(airlines, "cases", lambda: cases)
    monkeypatch.setattr(airlines, "_load", lambda kind: pytest.fail(kind))
    with pytest.raises(ValueError, match="questions changed"):
        airlines.replay()


def test_reject_changed_input_packet(monkeypatch):
    monkeypatch.setattr(airlines.design, "packet", lambda event: {})
    with pytest.raises(ValueError, match="input differs"):
        airlines.replay()


@pytest.mark.parametrize("bad", ["issuer", "date", "quarter", "zero", "missing"])
def test_reject_invalid_observations(bad):
    base = airlines._load("inputs")["2024-AAL"]
    outcome = airlines._load("outcomes")["2024-AAL"]
    if bad == "issuer":
        outcome["issuer"] = "DAL"
    elif bad == "date":
        outcome["source"]["reported"] = base["cutoff"]
    elif bad == "quarter":
        outcome["source"]["url"] = base["prior_source"]["url"]
    elif bad == "zero":
        outcome["actual"]["rpm"] = 0
    else:
        del outcome["actual"]["passenger"]
    with pytest.raises(ValueError):
        airlines._validate(base, outcome)
