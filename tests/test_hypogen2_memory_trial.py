"""Freeze checks, outcome isolation, budget accounting and blind-packet replay."""

from collections import Counter
from copy import deepcopy
from fractions import Fraction

import pytest

from research.hypogen2.p2 import audit, blind, design, discrimination, repeat, score
from research.hypogen2.p2.design import ARMS, CODES, HERE, WRITERS, read


@pytest.fixture(scope="module")
def packets():
    return design.packets()


def test_frozen_balanced_allocation_and_visibility(packets):
    assert design.lock(packets) == read(HERE / "lock.json")
    allocation = design.assignments()
    surface = {sid: {} for sid in allocation}
    for writer, rows in packets.items():
        assert len(rows) == len({r["id"] for r in rows}) == 26
        for r in rows:
            sid = r["id"]
            assert set(r) == {"id", "notes", "event"}
            assert all(arm not in r["event"] for arm in ARMS)
            surface[sid][allocation[sid][writer]] = r
        for prefix in ("S", "A"):
            n = Counter(
                allocation[s][writer] for s in allocation if s.startswith(prefix)
            )
            assert set(n) == set(ARMS) and max(n.values()) - min(n.values()) <= 1
    for sid, v in surface.items():
        assert set(v) == set(ARMS)
        assert not v["off"]["notes"]
        assert len({r["event"] for r in v.values()}) == 1
        assert v["links"]["notes"] == v["full"]["notes"][:-1]
        assert len(v["links"]["notes"]) == int(sid[0] == "S")
        if sid.startswith("A"):
            assert v["off"] == v["links"]


def test_future_changes_cannot_affect_generation(monkeypatch, packets):
    original = design.read

    def change(path):
        assert path.name != "airline_outcomes_2025.json"
        val = original(path)
        if path.name == "scenarios.json":
            for r in val:
                del r["values"], r["missing"]
        return val

    monkeypatch.setattr(design, "read", change)
    assert design.packets() == packets


def test_masks_reverse_positions_and_guard_ballot_ids(packets):
    archive = read(HERE / "decisions.json")
    ballots = blind.forms(packets, archive["answers"])
    assert {j: design.h(rows) for j, rows in ballots.items()} == archive["ballots"]
    for a, b in zip(ballots["j1"], reversed(ballots["j2"]), strict=True):
        assert a["id"] == b["id"] and a["event"] == b["event"]
        assert set(a) == set(b) == {"id", "event", "A", "B", "C"}
        for l, m in zip("ABC", "CBA", strict=True):
            assert a[l] == b[m]
            assert set(a[l]) == {"pick", "sign", "test"}
    bad = read(HERE / "votes.json")["votes"]
    bad["j2"][0]["best"] = "AA"
    with pytest.raises(ValueError, match="invalid best"):
        blind.validate_votes(ballots, bad)
    bad = deepcopy(archive["answers"])
    bad["x"][0]["pick"] = "QP"
    with pytest.raises(ValueError, match="bad decision"):
        blind.outputs(packets, bad)
    bad = deepcopy(archive["answers"])
    bad["x"].reverse()
    with pytest.raises(ValueError, match="reordered"):
        blind.outputs(packets, bad)


def test_one_check_no_retry_and_direction_does_not_cancel_information():
    row = dict(zip(CODES, [25, -30, 24, -20, 1], strict=True))
    hidden = score.credit("P", row, ["P"], sign="-")
    assert (
        hidden["hit"]
        == hidden["available"]
        == hidden["largest"]
        == hidden["share"]
        == 0
    )
    assert hidden["ignoring_missing"] == 1
    wrong = score.credit("Q", row, ["P"], sign="-")
    assert wrong["hit"] == 1 and wrong["signed_hit"] == 0
    assert wrong["at30"] == 0 and wrong["share"] == 0.25
    assert score.credit("C", row, [])["hit"] == 0
    assert score.credit("P", row, [], sign="-")["signed_hit"] == 1


def test_exact_additive_filing_bridge():
    inputs = design.airlines("inputs", 2025)
    for name, row in design.airlines("outcomes", 2025).items():
        old, new = inputs[name]["q2_prior"], row["actual"]
        assert row["source"]["reported"] > inputs[name]["cutoff"]
        values = design.bridge(old, new)
        assert sum(values.values()) == Fraction(str(new["op"])) - Fraction(
            str(old["op"])
        )
        assert values["Q"] + values["P"] == Fraction(str(new["passenger"])) - Fraction(
            str(old["passenger"])
        )
        assert values["C"] == Fraction(str(old["fuel"])) - Fraction(str(new["fuel"]))


def test_score_replay_and_tie_handling():
    result = score.score()
    assert result == read(HERE / "results.json")
    assert score.matched([0] * 8)["exact_p"] == 1
    assert score.matched([1] * 6)["exact_p"] == 0.03125
    for row in result["cases"]:
        assert sum(x["vote"] for x in row["actions"].values()) == pytest.approx(1)
        for action in row["actions"].values():
            assert (action["observed"] is None) == (action["pick"] in row["missing"])
            assert action["tokens"]["in"] <= 400 and action["tokens"]["out"] <= 200
    assert [result["panels"]["S"]["arm"][a]["hit"] for a in ARMS] == [13, 13, 14]
    assert [result["panels"]["A"]["arm"][a]["hit"] for a in ARMS] == [7, 6, 7]
    assert result["panels"]["S"]["paired"]["full_vs_links"]["changed"] == ["S02"]
    assert result["panels"]["A"]["paired"]["full_vs_off"]["changed"] == []


def test_exploratory_repetition_same_packets_not_new_companies(packets):
    batches = repeat.reshuffle()
    assert repeat.original_order(packets, batches) == packets
    assert all(batches[w] != packets[w] for w in WRITERS)
    assert repeat.repeat() == read(HERE / "repeat_results.json")


def test_discrimination_pass_blinded_to_outcomes_and_arms():
    ids, batches = discrimination.blind_inputs()
    assert len(set(ids.values())) == 78
    assert all(
        set(r) == {"id", "sector", "pick", "sign", "test"}
        for rows in batches.values()
        for r in rows
    )
    assert {design.h(r) for r in batches["r1"]} == {design.h(r) for r in batches["r2"]}
    archive = read(HERE / "coding.json")
    assert discrimination.evaluate(archive) == archive["summary"]
    assert (HERE / "CASES.md").read_text(encoding="utf8") == audit.ledger(
        read(HERE / "results.json"), read(HERE / "repeat_results.json")
    )
