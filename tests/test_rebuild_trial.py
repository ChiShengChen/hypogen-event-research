"""Sealed trial, hidden-grid diagnostics and independent arithmetic checks."""

from copy import deepcopy

import pytest

from research.hypogen2.rebuild import design as d
from research.hypogen2.rebuild import extra, review, score


def test_blind_books_and_negative_controls():
    books, slots = d.packets()
    assert d.lock(books, slots) == d.read(d.HERE / "first_lock.json")
    for i in (0, 1):
        assert len(books[f"calc{i}"]) == 8
        for q, c in books[f"calc{i}"].items():
            assert set(c) == {"event", "fields", "clause", "batches"}
            a = books[f"free{i}"][q]
            assert (
                set(a) == {"event", "fields", "visible", "observations"}
                and len(a["visible"]) == 3
            )
    ans = d.read(d.HERE / "answers.json")
    copies, maps, _, stamp = review.blind(ans)
    assert maps["vote0"] != maps["vote1"]
    assert all(
        set(c) == {"event", "fields", "formula"}
        for b in copies.values()
        for c in b.values()
    )
    assert stamp == d.read(d.HERE / "review_lock.json")
    changed = deepcopy(ans)
    changed["calc0"]["Q01"] = ["99999"]
    with pytest.raises(ValueError):
        score.judge(d.read(d.HERE / "votes.json"), changed)


def test_all_frozen_outcomes_and_review_decisions():
    r = score.replay()
    assert r == d.read(d.HERE / "results.json")
    assert r["primary"]["full"] == {"singleton": 64}
    assert r["primary"]["absent"] == {"conflict": 40, "singleton": 24}
    assert r["primary"]["hit"] == 15 and r["primary"]["old_hit"] == 8
    assert r["review"]["controls_pass"] == [0, 0]
    assert r["independent"]["agree"] == 23
    assert r["independent"]["free"]["events_joint"] == 13
    assert r["independent"]["local"]["events_joint"] == 5


def test_extra_control_preserves_first_batch():
    raw = d.read(d.HERE / "extra_answers.json")
    r = extra.run(raw)
    assert r == d.read(d.HERE / "extra_results.json")
    assert r["counts"]["extra"] == 24 and r["counts"]["all_free"] == 35
    assert r["counts"]["fallback_calls"] == 12 and r["counts"]["selective"] == 27
    raw[0].clear()
    with pytest.raises(ValueError):
        extra.run(raw)
