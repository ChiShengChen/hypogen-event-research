"""Regression checks for the offline economic counterexamples."""

import json

from research.adaptive_generation.v19.counterexamples.audit import (
    BOUNDS,
    CASES,
    CHALLENGE,
    HERE,
    NARROW,
    report,
    supports,
    worlds,
)
from research_app.support_sets import resolve


def test_distinct_controls_and_integer_oracle():
    results = report()
    assert [item["declared"]["route"] for item in results.values()] == [
        "single",
        "control",
        "paired",
        "unresolved",
    ]
    for case in CASES:
        assert not set(BOUNDS + NARROW).intersection(CHALLENGE)
        assert supports(case, BOUNDS) == supports(case, range(-6, 7))
        for row in worlds(case, CHALLENGE):
            lower = row["x"] - row["y"] - 2 - 6
            upper = lower + 12
            assert lower <= row["delta"] <= upper
            a, b = row["cell"]
            result = resolve(*supports(case, BOUNDS), controlled=True, first=a, second=b)
            assert result in {row["truth"], "both"}


def test_both_coordinates_needed_then_counterexample():
    codes = supports("two_checks", NARROW)
    assert resolve(*codes, controlled=True, first="B") == "both"
    assert resolve(*codes, controlled=True, second="Y") == "both"
    assert resolve(*codes, controlled=True, first="B", second="Y") == "rival"
    assert resolve(*supports("two_checks", BOUNDS), controlled=True, first="B", second="Y") == "both"
    assert {r["delta"] for r in worlds("two_checks", CHALLENGE) if r["cell"] == "BY"} == {-7, 1}


def test_archive_and_abstentions():
    data = report()
    assert data == json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    for mode, decisions, errors in [("declared", 32, 11), ("expanded", 8, 0)]:
        cases = [v[mode] for v in data.values()]
        assert sum(r["trials"] for r in cases) == 36
        assert sum(r["decided"] for r in cases) == decisions
        assert sum(r["wrong_exclusions"] for r in cases) == errors
