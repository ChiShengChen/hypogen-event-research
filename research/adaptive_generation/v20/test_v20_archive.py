"""Verify the frozen model responses and the independent retrieval simulation."""

import json

from research.adaptive_generation.v20.budget import diagnostic
from research.adaptive_generation.v20.cases import CASES, HERE
from research.adaptive_generation.v20.replay import stats
from research.adaptive_generation.v20.showcase import PAGE, render


def test_four_packets_and_unchanged_responses():
    rows = stats()
    assert len(rows) == len(CASES) == 4
    assert rows == json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    assert all(row["searches"] == 0 for row in rows.values())
    assert sum(len(row["retained_paths"]) for row in rows.values()) == 8
    assert sum(row["selected"] for row in rows.values()) == 3
    assert sum(row["pending"] for row in rows.values()) == 4
    assert render() == PAGE.read_text(encoding="utf-8")


def test_routing_with_simulated_clock_and_adapter():
    result = diagnostic()
    assert result == json.loads((HERE / "budget.json").read_text(encoding="utf-8"))
    assert result["simulated"] and result["legacy_calls"] == 30 and result["v20_calls"] == 4
    assert max(row["v20_calls"] for row in result["rows"]) == 1
