"""Independent bitmask oracle for all finite supports and missing observations."""

from itertools import product

import pytest

from research_app.support_sets import analyze, resolve


def _survivors(mask, left, right):
    # Each bit is a complete outcome. Matching any bit keeps that explanation.
    return ("neither", "mechanism", "rival", "both")[bool(mask & left) + 2 * bool(mask & right)]


@pytest.mark.parametrize("controlled", [False, True])
def test_exhaustive_outcomes_and_routes(controlled):
    if controlled:
        cells = {"AY": 1, "AN": 2, "BY": 4, "BN": 8}
        first = {"A": 3, "B": 12}
        second = {"Y": 5, "N": 10}
    else:
        cells = {"A": 1, "B": 2}
        first = cells
        second = {}
    full = sum(cells.values())
    pairs = 0
    for left, right in product(range(1, full + 1), repeat=2):
        pairs += 1
        primary = [code for code, mask in cells.items() if mask & left]
        rival = [code for code, mask in cells.items() if mask & right]

        def shared(table):
            return [key for key, mask in table.items() if _survivors(mask, left, right) == "both"]

        # Try the available measurements in cost order and stop at the first
        # partition which never leaves both explanations possible.
        routes = [("single", first)]
        if controlled:
            routes.extend([("control", second), ("paired", cells)])
        expected = next((name for name, table in routes if not shared(table)), "unresolved")
        result = analyze(primary, rival, controlled=controlled)
        assert result["route"] == expected
        assert result["primary_overlap"] == shared(first)
        assert result["control_overlap"] == shared(second)
        assert result["overlap"] == shared(cells)
        assert result["cells"] == [
            {"code": code, "decision": _survivors(mask, left, right)} for code, mask in cells.items()
        ]
        assert result == analyze(primary[::-1], rival[::-1], controlled=controlled)
        for a, b in product([None, *first], [None, *second]):
            mask = first.get(a, full) & second.get(b, full)
            actual = resolve(primary, rival, first=a, second=b, controlled=controlled)
            assert actual == _survivors(mask, left, right), (left, right, a, b)
    assert pairs == (225 if controlled else 9)


def test_joint_observation_requires_one_consistent_cell():
    # The diagonals agree on both marginal supports, but disagree in every cell.
    primary, rival = ["AY", "BN"], ["AN", "BY"]
    assert analyze(primary, rival, controlled=True)["route"] == "paired"
    assert resolve(primary, rival, controlled=True, first="A") == "both"
    assert resolve(primary, rival, controlled=True, second="N") == "both"
    assert resolve(primary, rival, controlled=True, first="A", second="N") == "rival"


@pytest.mark.parametrize("fn", [analyze, resolve])
@pytest.mark.parametrize(
    "bad",
    [[], None, "A", ("A",), {"A": True}, [1], [[]], ["A", "A"], ["a"], [" A"], ["AY"], ["B", "C"]],
)
def test_reject_invalid_supports(fn, bad):
    for a, b in ((bad, ["B"]), (["B"], bad)):
        with pytest.raises(ValueError):
            fn(a, b)


@pytest.mark.parametrize("fn", [analyze, resolve])
def test_validate_mode_and_dimensions(fn):
    for value in (0, 1, None, "false"):
        with pytest.raises(ValueError):
            fn(["A"], ["B"], controlled=value)
    for bad in (["A"], ["AY", "BY", "AY"], ["AY", "N"], ["YA"], ["BX"]):
        with pytest.raises(ValueError):
            fn(["AY"], bad, controlled=True)


def test_outside_model_is_distinct_from_missing_evidence():
    assert resolve(["A"], ["B"]) == "both"
    assert resolve(["A"], ["B"], first="") == "neither"
    assert resolve(["A"], ["B"], second="Y") == "neither"
    assert resolve(["AY"], ["AN"], first="B", controlled=True) == "neither"
    assert resolve(["AY"], ["AN"], second="?", controlled=True) == "neither"
