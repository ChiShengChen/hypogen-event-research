"""Replay the frozen blind protocol without tiktoken, network or a live model."""

from collections import Counter

import pytest

from research.hypogen2.hybrid import design, score
from research.hypogen2.hybrid.design import ARMS, HERE, PHASES, read


def test_paired_inference_resamples_notices():
    tie = score.paired_effect([0] * 24)
    assert tie["pp"] == 0 and tie["interval_pp"] == [0, 0] and tie["sign_p"] == 1
    wins = score.paired_effect([1] * 4)
    assert wins["interval_pp"] == [25, 25] and wins["sign_p"] == 0.125
    assert score.paired_effect([-1] * 4)["sign_p"] == wins["sign_p"]


def test_booklet_separation_and_masked_controls():
    cases = read(HERE / "cases.json")
    answers = read(HERE / "answers.json")
    sizes = read(HERE / "usage.json")
    records, books, lock = design.initial(cases)
    assert len(records) == 24
    state = {}
    for phase in PHASES:
        design.check(phase, lock)
        for role, b in books.items():
            assert set(b["items"]) == set(answers[phase][role])
            for q, item in b["items"].items():
                if phase == "draft":
                    assert set(item) == {"issuer", "event", "period"}
                elif phase == "review":
                    assert set(item) == {
                        "event",
                        "target",
                        "fields",
                        "original",
                        "options",
                    }
                    assert set(item["original"]) & set(item["options"].values())
                    assert all(k.startswith("T") for k in item["options"])
                else:
                    fields = {
                        "issuer",
                        "event",
                        "period",
                        "target",
                        "fields",
                        "existing",
                    }
                    if role.startswith("hybrid"):
                        control = books["double" + role[-1]]["items"][q]
                        assert item == {**control, "contrasts": item["contrasts"]}
                        for pair in item["contrasts"]:
                            assert set(pair) == {
                                "change",
                                "column",
                                "left",
                                "right",
                                "totals",
                            }
                            assert len(pair["totals"]) == len(item["existing"])
                    else:
                        assert set(item) == fields
        if phase != "review":
            books, lock = design.advance(
                records, phase, books, answers[phase], sizes[phase], state
            )
    for panel in ("blind0", "blind1"):
        assert Counter(
            q
            for name, group in state["mapping"].items()
            if name.startswith(panel)
            for q in group.values()
        ) == Counter(state["index"].keys())
    for opts in state["pools"].values():
        if opts["first"] is not None:
            protected = opts["first"].rules
            for arm in ("double", "hybrid"):
                assert opts[arm].rules[: len(protected)] == protected
                assert len(opts[arm].rules) <= len(protected) + 1
    with pytest.raises(ValueError, match="drift"):
        design.check("review", {**lock, "usage": "changed"})


def test_immutable_replay_keeps_abstentions_and_errors():
    result = score.verify()
    records = design.build(read(HERE / "cases.json"))
    assert len(records) == 24
    assert result["review"]["controls"] == 48
    for q, r in records.items():
        assert r["sparse"] == {t: rows[:1] for t, rows in r["archive"].items()}
        for mode in ARMS:
            d = result["events"][q][mode]
            for archive in score.engine.ARCHIVES:
                world = d["traces"][archive]
                assert sorted(world) == list(score.SLOTS)
                assert all(
                    len(tickets) == len(set(tickets)) <= 2
                    for _, tickets, _, _ in world.values()
                )
            if mode in ("double", "hybrid"):
                assert d["split_pass"] <= d["split"] <= d["second"] <= 1
                assert d["second_pass"] <= d["second"]
    for arm in ARMS:
        for archive in score.engine.ARCHIVES:
            v = result["summary"][arm][archive]
            assert sum(v[k] for k in score.engine.METRICS if k != "reads") == 96
            assert v["correct_on_identifiable"] + v["absent"] <= v["identifiable"]
    d = result["primary"]
    assert d["higher"] + d["lower"] + d["equal"] == 24
    assert d["pp"] == round(
        100 * result["hybrid_minus_double"]["correct"]["net"] / 96, 4
    )


def test_exploratory_questions_are_never_scored_as_answers():
    from research.hypogen2.hybrid import clarify

    results = read(HERE / "results.json")
    diagnostic = clarify.run()
    assert diagnostic == read(HERE / "clarify.json")
    for arm, details in diagnostic.items():
        summary = details["summary"]
        assert summary["worlds"] == results["summary"][arm]["archive"]["unresolved"]
        assert summary["all_distinct"] <= summary["questions"] <= summary["groups"]
        for q, groups in details["events"].items():
            for g in groups:
                if g["example"]:
                    example = g["example"]
                    assert list(example["predictions"]) == g["active"]
                    assert (
                        len(set(example["predictions"].values()))
                        == example["distinct"]
                        >= 2
                    )
                    assert "amount" not in example
                    assert "若" in example["question"]
                tied = [
                    active
                    for state, _read, active, _alert in results["events"][q][arm][
                        "traces"
                    ]["archive"].values()
                    if state == "unresolved"
                ]
                assert tied.count(g["active"]) == g["worlds"]
