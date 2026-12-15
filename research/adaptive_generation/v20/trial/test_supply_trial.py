"""Tests read sealed packets only. No adapter process is started."""

from collections import Counter
from itertools import product as combinations
from statistics import mean
import pytest
from research.adaptive_generation.v20.trial.design import (
    CASES,
    GROUPS,
    HERE,
    RAW,
    digest,
    jobs,
    location,
    packet,
    read,
)
from research.adaptive_generation.v20.trial.panels import GROUP_ARMS, LABELS, assignment, run, pieces
from research.adaptive_generation.v20.trial.score import ballot, score, sign_flip, verdict


def test_locked_requests_and_control_outputs():
    old = read(HERE / "reference" / "requests.json")
    all_reqs = read(HERE / "requests.json")
    assert len(old) == 9 and len(all_reqs) == 16
    results = read(HERE / "results.json")
    for name, g, a in jobs():
        if name.startswith("g"):
            assert all_reqs[name] == old[name]
        assert digest(packet(g, a)) == all_reqs[name]["sha256"]
        assert digest(read(location(name))) == results["generation"][name]["sha256"]
        assert list(sorted(read(location(name)))) == sorted(GROUPS[g])
    reference = results["desk"]["slices"]["development"]["scores"]
    for arm, s, l in [("v18", 21, 0), ("v19", 6, 15), ("industry", 9, 13)]:
        assert (reference[arm]["selected"], reference[arm]["leads"]) == (s, l)


@pytest.mark.parametrize("kind", ["desk", "path"])
def test_balanced_display_and_no_extra_slots(kind):
    records = run()
    arms = GROUP_ARMS[kind]
    rotations = []
    for i in range(1, len(arms) + 1):
        mask = assignment(kind, i)
        rotations.append(mask)
        for block in GROUPS:
            for label in LABELS[kind]:
                assert Counter(mask[k][label] for k in block) == Counter(
                    {a: len(block) // len(arms) for a in arms}
                )
        packets = list(pieces(records, kind, i))
        ordered = [k for p in packets for k in p["cases"]]
        assert sorted(ordered) == sorted(CASES)
        for chunk in packets:
            for k, item in chunk["cases"].items():
                assert set(item) == {"text", "date", "groups"}
                for letter, cards in item["groups"].items():
                    arm = mask[k][letter]
                    assert cards == records[k][arm][kind] and len(cards) <= 2
                    assert all(len(card) == (8 if kind == "desk" else 6) for card in cards)
    for k in CASES:
        for label in LABELS[kind]:
            assert {m[k][label] for m in rotations} == set(arms)


def test_missing_slots_and_votes():
    one = [[2, 1, 2], [0, 0, 0], 0, 1, 0, "少一題"]
    assert ballot(one, 1)["total"] == 2.5
    with pytest.raises(AssertionError):
        ballot(one, 0)
    with pytest.raises(AssertionError):
        ballot([one[0], one[1], 1, *one[3:]], 1)
    assert verdict([1, 1, 0, 0]) == "unresolved" and verdict([0, -1, -1, -1]) == "loss"
    assert verdict([1, 0]) == "unresolved" and verdict([1, 1]) == "win"
    assert sign_flip([0, 0, 0]) == 1 and sign_flip([1] * 4) == 0.125


def test_archive_matches_ballots_and_recompute_pairs():
    result = score()
    assert read(HERE / "results.json") == result
    for kind, arms in GROUP_ARMS.items():
        bundle = result[kind]
        for split in ("development", "fresh"):
            part = bundle["slices"][split]
            for dim in ("total", "industry"):
                comparison = part["v20_minus"]["industry"][dim]
                delta = [
                    bundle["per_event"][k]["v20"][dim] - bundle["per_event"][k]["industry"][dim]
                    for k in part["cases"]
                ]
                assert mean(delta) == comparison["delta"]
                assert sum(comparison["votes"].values()) == len(delta)
                assert (
                    abs(mean(delta) - (part["scores"]["v20"][dim] - part["scores"]["industry"][dim]))
                    < 1e-10
                )
                exact = mean(
                    abs(sum(sign * d for sign, d in zip(flips, delta))) >= abs(sum(delta))
                    for flips in combinations([-1, 1], repeat=len(delta))
                )
                assert exact == comparison["exact_sign_flip_p"]
        for i in range(1, len(arms) + 1):
            assert digest(read(RAW / f"{kind}{i}.json")) == bundle["hashes"][str(i)]["answer"]


def test_supplement_and_visible_limits():
    from research.adaptive_generation.v20.trial.diagnostics import summary
    from research.adaptive_generation.v20.trial.reader import render, PAGE
    from research_app.capacity import analyze
    from research.adaptive_generation.v20.trial.design import sample

    assert read(HERE / "diagnostics.json") == summary()
    assert PAGE.read_text(encoding="utf-8") == render()
    frozen = summary()["fresh"]
    (cap,) = frozen["H1"]["capacity"]
    assert (cap["binding"], cap["next_binding"], cap["throughput"], cap["unlock"]) == (
        ["檢驗"],
        ["組裝"],
        110,
        45,
    )
    # Describe observed coverage in this frozen trial without requiring a parser gap in future products.
    alt = analyze({"event_text": sample("H2").text.replace("箱", "件")})
    assert len(alt) == 1 and alt[0]["unlock"] == 0
