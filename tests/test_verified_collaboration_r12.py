"""Public fixtures for proof-carrying bounded experiments and analyst overrides."""

from collections import Counter
from copy import deepcopy
from itertools import product

import pytest

from research.hypogen2.reasoning_r2.sources import put
from research.hypogen2.reasoning_r12 import (
    evaluation,
    judging,
    packets,
    policies,
    worlds,
)
from research.hypogen2.reasoning_r12.__main__ import demo
from research_app.experiment_partner import consult, evidence, negotiate
from research_app.verified_contrasts import certify, inspect_claim, verify

SETTINGS = ["0000", "1100"]
CUTS = [0, 1, 2]
ROWS = [["00000", "01000", 4, 1], ["11000", "01000", -3, 2], ["11001", "00001", -10, 1]]
CASE = {
    "seen": [],
    "menu": [
        ["00000", "11000", 2],
        ["11001", "00001", 1],
        ["00000", "01000", 1],
        ["00000", "11000", 1],
    ],
    "deploy": SETTINGS,
    "cuts": CUTS,
}


def test_reversed_and_interaction():
    p = certify(ROWS, SETTINGS, CUTS)
    assert p["intervals"] == [[4, 10], [9, 11], [-1, 7]]
    assert p["witnesses"][0]["upper"]["path"] == [1, -2]
    assert p["status"] == ["P", "P", "?"]
    assert verify(ROWS, SETTINGS, CUTS, p)


def test_endpoint_is_attainable_by_enumeration():
    vals = [
        (l, h, h - l)
        for l, h, a in product(range(-3, 14), range(6, 14), range(2, 8))
        if abs(a - 4) <= 1 and abs(a - l + 3) <= 2 and abs(h - 10) <= 1
    ]
    p = certify(ROWS, SETTINGS, CUTS)
    assert p["intervals"] == [[min(t), max(t)] for t in zip(*vals, strict=True)]


def test_equality_and_disconnection():
    p = certify(ROWS[:2], SETTINGS, [10, 0, 0])
    assert p["status"] == ["N", "U", "U"]
    assert p["witnesses"][1]["cut"] == ["00001"]
    p = certify(ROWS, SETTINGS, [4, 9, 7])
    assert p["status"] == ["?", "?", "N"]


@pytest.mark.parametrize(
    "field",
    [
        "surface",
        "feasible",
        "cut",
        "reverse",
        "zero",
        "index",
        "bound",
        "gap",
        "label",
        "bad_end",
    ],
)
def test_reject_corruption(field):
    p = certify(ROWS[:2], SETTINGS, CUTS)
    r = p["witnesses"][0]["upper"]
    if field == "surface":
        r["surface"]["00000"] += 100
    if field == "feasible":
        p["feasible"]["00000"] += 100
    if field == "cut":
        p["witnesses"][1]["cut"].append("11001")
    if field == "reverse":
        r["path"][1] = 2
    if field == "zero":
        r["path"][0] = 0
    if field == "index":
        r["path"][1] = 5
    if field == "bound":
        p["intervals"][0][0] -= 1
    if field == "gap":
        p["intervals"][2] = [1, 1]
    if field == "label":
        p["status"][1] = "N"
    if field == "bad_end":
        r["path"] = r["path"][:1]
    with pytest.raises(ValueError):
        verify(ROWS[:2], SETTINGS, CUTS, p)


def test_independent_checker(monkeypatch):
    from research_app import verified_contrasts as v

    p = certify(ROWS, SETTINGS, CUTS)
    monkeypatch.setattr(v, "path", None)
    monkeypatch.setattr(v, "evaluate", None)
    monkeypatch.setattr(v, "surface", None)
    assert verify(ROWS, SETTINGS, CUTS, p)


def test_feasible_but_does_not_attain_bound():
    p = certify(ROWS, SETTINGS, CUTS)
    low = p["witnesses"][0]
    low["upper"]["surface"] = low["lower"]["surface"]
    with pytest.raises(ValueError, match="attained"):
        verify(ROWS, SETTINGS, CUTS, p)


def test_contradiction_outside_target_component():
    with pytest.raises(ValueError, match="feasible"):
        certify(
            ROWS + [["10110", "10100", 2, 0], ["10100", "10110", 1, 0]], SETTINGS, CUTS
        )


@pytest.mark.parametrize("v", [True, 1.5, 10**8, float("inf"), float("nan")])
def test_strict_integers(v):
    with pytest.raises(ValueError):
        certify([["00000", "10000", v, 1]], SETTINGS, CUTS)


def test_numeric_checker_does_not_fill_gaps():
    p = certify(ROWS[:2], SETTINGS, CUTS)
    verdict = inspect_claim(p, ["N", "U", "P"], [-2, -300])
    assert verdict == {"conflicts": [1, 3], "outside": [1], "unbounded": [2, 3]}
    m = evaluation.metrics(p, ["P", "U", "U", 6, 2, "sample"], [6, 3, -3])
    assert m["supported"] == 1 / 3 and m["status"] == 1 and m["mae"] == 0.5
    assert evaluation.metrics(p, None, [1, 2, 1])["supported"] == 0


def test_precision_guard_and_order():
    assert negotiate(CASE, [], [1, 2])["reason"] == "precision"
    assert negotiate(CASE, [], [1, 2])["plan"] == [2, 4]
    assert negotiate(CASE, [], [4, 2])["plan"] == [4, 2]
    assert negotiate(CASE, [], [4, 2])["reason"] == "accepted"
    q = negotiate(CASE, [], [1, 3])
    assert q["reason"] == "connectivity" and q["widths"] == [2, 2, 4]


def test_conditional_guard_and_no_repeat():
    p = negotiate(CASE, [[4, 8]], [3])
    assert p["plan"] == [2]
    assert p["reason"] == "connectivity"
    assert consult(CASE, [[2, -6], [4, 2]])["decision"] is None
    with pytest.raises(ValueError):
        negotiate(CASE, [[2, 6], [4, 1]])


@pytest.mark.parametrize("plan", [[True, 2], [0, 1], [1], [1, 2, 3], [2, 2], [2, 5]])
def test_plan_validation(plan):
    with pytest.raises(ValueError):
        negotiate(CASE, [], plan)


@pytest.mark.parametrize(
    "bad", [[[2, 0], [2, 1]], [[False, 1]], [[1, 3.5]], [[1, 3], [2, 2], [3, 1]]]
)
def test_reject_invalid_measurements(bad):
    with pytest.raises(ValueError):
        evidence(CASE, bad)


def test_no_ground_truth_or_future():
    with pytest.raises(ValueError):
        consult({**CASE, "responses": [1, 3, 2, 4]}, [])
    data = demo()
    original = deepcopy(data)
    result = consult(**data)
    assert data == original and result["review"]["outside"] == [1]
    assert result["proof"]["status"] == ["P", "?", "N"]


def test_seeded_design_and_width_guarantee():
    cases, h = worlds.make(43)
    assert (cases, h) == worlds.make(43)
    assert len(cases) == 40 and len({str(c) for c in cases.values()}) == 40
    for b in range(2):
        assert Counter(
            (h[k]["shape"], h[k]["law"]) for k in packets.names(b)
        ) == Counter(product(worlds.SHAPES, worlds.LAWS))
    for k, c in cases.items():
        assert set(c) == {"deploy", "cuts", "seen", "menu"}
        dec = negotiate(c, [])
        plan = dec["plan"]
        readings = [[j, h[k]["responses"][j - 1]] for j in plan]
        p = consult(c, readings)["proof"]
        for y, width, interval in zip(
            h[k]["effects"], dec["widths"], p["intervals"], strict=True
        ):
            if width is not None:
                lo, hi = interval
                assert hi - lo <= width and lo <= y <= hi
            else:
                assert interval is None
        sim = policies.simulate(c, h[k])
        assert (
            sim["scores"]["hindsight"]["identified"]
            >= sim["scores"]["automatic"]["identified"]
        )


def test_masking(tmp_path):
    cases, _ = worlds.make(11)
    put(tmp_path / "public.json", cases)
    r = {
        "answers": [
            [1, 2, "start"],
            [2, "next"],
            ["N", "N", "U", 934111, 1, "draft"],
            ["U", "?", "U", 934111, 0, "final"],
        ],
        "readings": [[1, 8], [2, -2]],
        "decisions": ["secret"],
    }
    writers = {a: dict.fromkeys(cases, r) for a in packets.ARMS}
    orders = []
    for j in (0, 1):
        texts, ordering = judging.material(tmp_path, j, writers)
        assert all(
            v not in "".join(texts)
            for v in ("934111", "secret", "assisted", "actual_effect")
        )
        orders.append(dict(ordering.values()))
        assert sum(o[0] == "direct" for o in orders[-1].values()) == 20
    assert all(v == orders[1][k][::-1] for k, v in orders[0].items())


def test_matched_caps(monkeypatch):
    monkeypatch.setattr(packets, "count", len)
    assert not packets.valid(["W01", 1, 1, "x"], 0)
    assert packets.valid(["W01", 1, 2, "x"], 0)
    assert not packets.valid(["W01", 1, "x" * 77], 1)
    assert packets.valid(["W01", "P", "?", "N", 1, 2, "x"], 2)
    assert not packets.valid(["W01", "P", "N", "N", True, 2, "x"], 3)


def test_stress_and_enumeration():
    from research.hypogen2.reasoning_r2.sources import read
    from research.hypogen2.reasoning_r12 import lock, stress

    assert stress.run() == read(lock.HERE / "stress.json")
