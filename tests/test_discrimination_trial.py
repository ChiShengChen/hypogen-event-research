"""Offline replays of the signed questions, independent votes and exploratory checks."""

from copy import deepcopy

import pytest

from research.hypogen2.discrimination import archive, challenge, design, score
from research.hypogen2.p4.design import read


def test_frozen_benchmark_and_partial_control():
    data = score.verify()
    assert data["agreement"] == {
        "unique": 132,
        "matched": 132,
        "missing": 0,
        "differences": [],
    }
    assert data["blind"] == data["oracle"]
    assert data["primary"]["equal"] == 16 and data["primary"]["sign_p"] == 1
    assert data["review"]["controls"]["passes"] == [0, 0]
    assert data["review"]["prompts"]["both_pass"] == 34
    assert data["truth_absent"]["active"]["wrong"] == 49
    assert data["blind"]["active"]["questions"] == 70
    assert data["blind"]["active"]["rows"] == 138
    assert all(
        sum(arm[s] for s in score.OUTCOMES) == 64 for arm in data["blind"].values()
    )


def test_isolation_and_locks():
    raw = read(design.HERE / "answers.json")
    cases = read(design.HERE / "cases.json")

    def collect(phase, books, stamp):
        for book in books.values():
            per_notice = {}
            for item in book["items"].values():
                if phase == "review":
                    assert set(item) == {"event", "question"}
                else:
                    assert set(item) == {"event", "clause", "question"}
                    assert (
                        per_notice.setdefault(item["event"], item["clause"])
                        == item["clause"]
                    )
                    assert "依約應結清多少元" in item["question"]
        return raw[phase]

    _, _, mapping = design.stages(cases, collect)
    assert set(mapping["judge0"].values()) == set(mapping["judge1"].values())
    assert mapping["judge0"] != mapping["judge1"]
    changed = deepcopy(raw)
    changed["first"]["first0"]["B01"]["reason"] += "變更"
    with pytest.raises(ValueError, match="second drift"):
        score.replay(cases, changed)


def test_cold_chain_remaining_budget_limits_discrimination():
    t = design.build(read(design.HERE / "cases.json"))["Q15"]
    first = t.first_or_next("active", t.all, [])
    assert first.outputs == ("2", "5", "3", "3")
    assert not t.rank((2, 3), 1, 1, first)
    extra = t.rank((2, 3), 2, 1, first)[0].probe
    assert extra.outputs[2:] == ("8", "7")
    assert len(extra.rows) == 2


def test_hybrid_oracle_retains_every_prior_decision():
    result = archive.verify()
    assert result["before"]["correct"] == 71 and result["after"]["correct"] == 90
    assert result["questions"] == 20 and result["rows"] == 33
    for event in result["events"].values():
        for record in event.values():
            if record["before"] != "unresolved":
                assert not record["answers"] and record["before"] == record["after"]


def test_exploratory_challenge_never_promotes_a_fabricated_alternative():
    result = challenge.verify()
    assert result["full"]["rejected"] == 0
    assert result["truth_absent"]["rejected"] == 13
    for run in result.values():
        for event in run["events"].values():
            for row in event.values():
                if row["asked"]:
                    assert row["warning"] and row["original"] in ("correct", "wrong")
                    assert row["rejected"] == (row["amount"] != row["expected"])


def test_supplement_keeps_conditions_and_unique_assignments_separate():
    from research.hypogen2.discrimination import supplement

    result = supplement.run()
    assert result["archive"] == {"n": 20, "exact": 20, "correct": 19, "conflict": 1}
    assert (
        result["full"]["consistent"] == 15 and result["truth_absent"]["rejected"] == 13
    )
    assert read(design.HERE / "supplement.json")["result"]["unique"] == 56


def test_matched_controls_keep_cost_and_valid_counterexamples():
    from research.hypogen2.discrimination import controls

    data = controls.verify()
    assert data["full"]["uniform"] == 0
    assert data["truth_absent"]["opportunities"] == 23
    for group in data.values():
        for row in group["events"].values():
            a, b = row["all"]
            c, d = row["separating"]
            assert 0 <= c <= a <= b and c <= d <= b and d > 0
            assert row["chosen"] <= c and row["simplest"] <= c
