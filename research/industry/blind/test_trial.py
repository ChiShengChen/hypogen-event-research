"""Offline contract checks. No generation, tool calls or online adjudication."""

from collections import Counter
import json

import pytest

from .design import ARMS, CASES, GROUPS, HERE, compact, packet, read
from .panels import LABELS, RATERS, assignment, display, pieces, run
from .score import ballot, score, verdict


def test_same_event_processing():
    for i in range(len(GROUPS)):
        x, y, z = (packet(i, a) for a in ARMS)
        assert x["format"] == y["format"] == z["format"]
        assert x["data"] == y["data"]
        assert y["response_schema"] == z["response_schema"]
        for key, d in z["data"].items():
            assert not d["evidence"] and not d["reviewed"] and d["candidate_limit"] == 4
            assert not d.pop("industry")["links"]["excerpt_links"]
            assert d == x["data"][key]


def test_balance_and_visibility():
    records = run()
    for i in RATERS:
        ps = pieces(records, i)
        assert len(ps) == 3 and sum(len(p["cases"]) for p in ps) == 12
        assert {k for p in ps for k in p["cases"]} == set(CASES)
        assert not any(
            w in compact(ps).lower()
            for w in ("v18", "v19", "priority_slots", "candidate_count", "route_id", "selected", "rejected")
        )
        for label in LABELS:
            assert Counter(row[label] for row in assignment(i).values()) == dict.fromkeys(ARMS, 4)
    for key in CASES:
        for label in LABELS:
            assert {assignment(i)[key][label] for i in RATERS} == set(ARMS)


def test_product_projection_and_slot_limits():
    for row in run().values():
        for a, auto in row.items():
            if "error" in auto:
                assert not display(auto, True)
                continue
            both = display(auto, True)
            assert display(auto) == both[: len(auto["selected"])] and len(both) <= 2
            assert auto["candidate_count"] == len(auto["selected"]) + len(auto.get("pending", [])) + len(
                auto["rejected"]
            )
            if a == "industry":
                assert not auto["industry"]["priority_slots"]
                assert all("audit" in q and "route_id" not in q for q in auto["selected"])
            else:
                assert "industry" not in auto


def test_invalid_votes():
    assert verdict([1, 0, -1]) == "unresolved" and verdict([1, -1, 1]) == "win"
    for a in (
        [[1, 1, 1], [1, 1, 1], 0, 1, 0, "extra"],
        [[1, 2, 1], [0, 0, 0], 1, 0, 0, "pair"],
        [[2, 2, 1], [0, 0, 0], 0, 3, 0, "range"],
        [[0, 0, 1], [0, 0, 0], 0, 0, True, "boolean"],
    ):
        with pytest.raises(AssertionError):
            ballot(a, 1)
    assert ballot([[2, 2, 2], [0, 0, 0], 0, 2, 0, "one"], 1)["total"] == 3


def test_reproduce_blind_scores():
    result = score()
    assert json.loads(json.dumps(result, ensure_ascii=False)) == read(HERE / "results.json")
    for a in ARMS:
        s = result["slices"]["all"]["scores"][a]
        assert s["shown"] <= 24
        assert s["shown"] == s["selected"] + s["leads"]


def test_diagnostics_and_reader():
    from .diagnostics import diagnostics
    from .reader import PAGE, render

    assert diagnostics() == read(HERE / "diagnostics.json")
    assert PAGE.read_text(encoding="utf-8") == render()


def test_unmatched_units_without_rescoring():
    from .audit_numbers import numeric_audit

    values = numeric_audit()
    assert values == read(HERE / "numbers.json")
    assert len(values["rejections"]) == 7
    check = values["unit_only_sensitivity"]
    assert check["before"]["shown"] == 0 and check["after"]["shown"] == 1
    assert not check["after"]["selected"]
