"""Audit the identical inputs and replay both sets of blind ballots."""

from copy import deepcopy

import pytest

from . import locked, panels
from .design import ARMS, CASES, HERE, RAW, read
from .score import exact, score, validate


def test_replay_both_panels():
    for phase in ("locked", "revised"):
        saved = read(HERE / f"{phase}.json")
        assert score(phase) == saved
        assert not saved["errors"]
        for group in saved["per_event"].values():
            assert len({x["selected"] for x in group.values()}) == 1
            assert all(x["shown"] <= 2 for x in group.values())


def test_no_unmasking_or_duplicate_votes():
    records = panels.run()
    for i in panels.RATERS:
        for k in CASES:
            case, aliases = panels.masked(records, i, k)
            assert set(case) == {"text", "date", "groups", "cards"}
            assert not set(ARMS) & set(case["groups"])
            assert set(aliases.values()) == set(case["groups"])
            assert len({tuple(v) for v in case["groups"].values()}) == len(case["groups"])
    case, _ = panels.masked(records, 1, "D01")
    vote = deepcopy(read(RAW / "revised/vote1.json")["D01"])
    only = next(label for label, keys in case["groups"].items() if len(keys) == 1)
    vote["groups"][only][0] = 2
    with pytest.raises(AssertionError):
        validate(case, vote)


def test_selection_changes_are_accounted_for():
    first = locked.run()
    now = panels.run()
    changed = set()
    for key in CASES:
        for k in ("v20", "first"):
            assert panels.display(first[key][k], True) == panels.display(now[key][k], True)
        if panels.display(first[key]["economic"], True) != panels.display(now[key]["economic"], True):
            changed.add(key)
    assert changed == {"D04", "D06", "S2"}
    s = now["S2"]["economic"]
    assert {p["priority"]["lever"] for p in s["pending"] if "lead" in p} == {"庫存緩衝", "訂單歸屬"}
    assert not s["selected"] and s["action"] == "stop"


def test_event_level_sign_flips():
    assert exact([0, 0]) == 1
    assert exact([1, -1]) == 1
    assert exact([1, 1, 1, 0]) == 0.25


def test_reader_and_attribution():
    from .reader import PAGE, render
    from .diagnostics import analyze

    assert PAGE.read_text(encoding="utf-8") == render()
    outputs = analyze()
    assert outputs == read(HERE / "effects.json")
    assert outputs["posthoc_keep_and_fill"]["changed"] == ["S4"]
    assert sum(len(g["cases"]) for g in outputs["groups"].values()) == 12
