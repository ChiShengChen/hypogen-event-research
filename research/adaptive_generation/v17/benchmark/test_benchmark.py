"""Regression checks for archived batches, reviewer assignment and results."""

import json

from research.adaptive_generation.v17.benchmark.design import (
    EVENTS,
    HERE,
    SIDES,
    VERSIONS,
    load,
    mapping,
)
from research.adaptive_generation.v17.benchmark.diagnostic import audit
from research.adaptive_generation.v17.benchmark.replay import displayed, panel, run
from research.adaptive_generation.v17.benchmark.score import compare, evaluate, sign_test
from research.adaptive_generation.v17.benchmark.view import PAGE, updated


def test_exact_replay():
    assert evaluate() == json.loads((HERE / "results.json").read_text(encoding="utf-8"))
    assert audit() == json.loads((HERE / "diagnostic.json").read_text(encoding="utf-8"))
    assert updated() == PAGE.read_text(encoding="utf-8")


def test_three_positions_and_no_review_metadata():
    data = run()
    panels = [panel(data, i)["cases"] for i in range(3)]
    assert len(set(tuple(p.keys()) for p in panels)) == 3
    for k in EVENTS:
        for letter in "ABC":
            assert {mapping(i, k)[letter] for i in range(3)} == set(VERSIONS)
            for i, p in enumerate(panels):
                g = p[k]["groups"][letter]
                assert g == displayed(data[k][mapping(i, k)[letter]])
                assert len(g) == 2 and all(len(card) == 14 and card[0] in SIDES for card in g)
                assert set(p[k]) == {"facts", "groups"}


def test_coverage_and_controls():
    data = run()
    for name in (*VERSIONS[:2], *SIDES, "review", "rating1", "rating2", "rating3"):
        assert set(load(name)) == set(EVENTS)
    for k in EVENTS:
        for a in VERSIONS[:2]:
            r = data[k][a]
            assert r["selected"] == r["selectors"][a]
            assert r["lengths"] == r["draft_lengths"]
        r = data[k]["v17"]
        assert set(r["draft_lengths"]) == set(r["retained"]) | set(r["critic_dropped"])
        assert not r["missing_review"] and not r["gate_dropped"]
        assert not r["flags_after"]
    assert sum(len(r["v17"]["retained"]) for r in data.values()) == 19


def test_exact_sign_and_ties():
    assert sign_test(0, 0) == sign_test(2, 2) == 1
    assert sign_test(0, 6) == sign_test(6, 0) == 0.03125

    def outcome(scores):
        rows = {"x": {"a": [{"pair": [x]} for x in scores], "b": [{"pair": [1]}] * 3}}
        return compare(rows, "pair", "a", "b", ["x"])["events"]["x"]["outcome"]

    assert outcome([0, 2, 1]) == outcome([2, 1, 1]) == "unresolved"
    assert outcome([0, 2, 2]) == "win"
    assert outcome([2, 0, 0]) == "loss"
