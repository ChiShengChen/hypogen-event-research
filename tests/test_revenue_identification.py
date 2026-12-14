from itertools import product, combinations
from random import Random
from research.revenue_panel import panel, packet, batches, KEYS, STAGES
from research.revenue_identification import (
    solve,
    leaders,
    compatible,
    enumerate_small,
    load_answers,
    scores,
)


def test_source_and_rounding():
    cases = list(panel())
    assert len({(r["issuer"], r["quarter"], r["segment"]) for r in cases}) == 56
    assert len({c["quarter"] for c in cases}) == 8
    for c in cases:
        assert max(map(abs, c["y"].values())) <= 7 * c["scale"]
        assert compatible(packet(c, KEYS), c["y"])
    assert sum(not compatible(packet(c, KEYS, exact=True), c["y"]) for c in cases) == 12


def test_agreement_with_independent_enumeration():
    rng = Random(214)
    for _ in range(100):
        x = {j: sorted(rng.choices(range(-3, 4), k=2)) for j in KEYS}
        x["sum"] = sorted(rng.choices(range(-15, 16), k=2))
        ref = set()
        for v in product(*(range(x[k][0], x[k][1] + 1) for k in KEYS)):
            if x["sum"][0] <= sum(v) <= x["sum"][1]:
                ref.update(k for k, t in zip(KEYS, v) if abs(t) == max(map(abs, v)))
        assert set(solve(x)) == ref


def test_masking_independence():
    for c in panel():
        altered = dict(c, y=dict(c["y"], P=100, M=-100))
        assert packet(c, "VF") == packet(altered, "VF")
        altered = dict(c, y=dict(c["y"], M=-100))
        assert packet(c, "VF", True) == packet(altered, "VF", True)


def test_nested_sets_and_witnesses():
    for c in panel():
        prev = set(KEYS)
        for s, known in STAGES.items():
            x = packet(c, known, s == "coarse")
            ws = solve(x)
            assert set(leaders(c["y"])) <= set(ws) <= prev
            for k, y in ws.items():
                assert compatible(x, y) and k in leaders(y)
            if len(known) >= 2:
                assert "".join(ws) == enumerate_small(x)
            prev = set(ws)
        assert prev == set(leaders(c["y"]))


def test_two_unknowns_bound():
    for c in panel():
        for known in combinations(KEYS, 2):
            assert set(KEYS) - set(known) <= set(solve(packet(c, known)))


def test_batches_and_seal():
    assert len(list(batches())) == 16
    assert len(load_answers()) == 224


def test_negative_and_tied_drivers():
    assert leaders(dict(P=1, V=-4, M=2, F=4)) == "VF"
    assert scores("PV", "P", "P")["wrong_single"] == 1
    assert scores("PV", "P", "P")["exact"] == 0
    assert scores("PV", "PV", "P")["contains_actual"] == 0


def test_history_bounds_and_s50():
    from research.revenue_history import stress, windows

    assert len(list(windows())) == 28
    rows = list(stress())
    assert not any(r["excludes"] for r in rows if r["pad"] == "base")
    bad = [
        r
        for r in rows
        if r["pad"] == 1 and r["stage"] == "coarse" and r["wrong_driver"]
    ]
    assert [(r["id"], r["actual"], r["possible"]) for r in bad] == [("S50", "M", "V")]


def test_query_policy_is_observation_only():
    from research.revenue_queries import worlds, choose, replay
    from research.revenue_panel import TEST
    from fractions import Fraction

    for c in panel():
        for s in TEST:
            x = packet(c, "VF", s == "coarse")
            ws = worlds(x)
            assert set("".join(w["label"] for w in ws)) == set(solve(x))
            k, cost = choose(ws, "adaptive")
            assert cost == min(choose(ws, j)[1] for j in "PM")
            if not k:
                assert len(set(w["label"] for w in ws)) == 1
                assert cost == Fraction(0)
            out = replay(c, s, "adaptive")
            assert out["label"] == leaders(c["y"])
            assert out["asked"].startswith(k)


def test_full_evidence_ties_and_empty():
    assert (
        solve({"P": [3, 2], "M": [0, 1], "F": [0, 0], "V": [0, 0], "sum": [3, 3]}) == {}
    )
    assert sum(len(leaders(c["y"])) > 1 for c in panel()) == 15
