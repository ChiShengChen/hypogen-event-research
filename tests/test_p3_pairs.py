"""Rebuild the two sealed P3 forms and keep text quality separate from disclosure."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256

import pytest

from research.hypogen2.p2 import design
from research.hypogen2.p3 import pairs
from research_app.enrichment import digest


@pytest.fixture(scope="module")
def rows():
    return pairs.inputs()


@pytest.fixture
def ratings():
    return pairs.read(pairs.HERE / "ratings.json")


def test_locked_inputs_do_not_use_current_outcomes_or_judgments(monkeypatch, rows):
    raw = design.read

    def public_only(path):
        # The archive lock hashes whole files, but prompts must not depend on
        # the withheld values, actual availability or the later ratings.
        assert path.name not in {
            "results.json",
            "airline_outcomes_2025.json",
            "pairs.json",
            "ratings.json",
        }
        data = raw(path)
        if path.name == "scenarios.json":
            for case in data:
                del case["values"], case["missing"]
        return data

    monkeypatch.setattr(design, "read", public_only)
    monkeypatch.setattr(pairs, "read", public_only)
    assert pairs.inputs() == rows
    assert Counter(s[0] for s in rows) == {"S": 18, "A": 8}
    assert all(r["method"] == "local" for r in rows.values())


def test_masked_forms_preserve_original_question_and_lock(rows, ratings):
    masks, batches = pairs.forms(rows)
    sealed = pairs.read(pairs.HERE / "pair_lock.json")
    assert sealed["mapping"] == {k: list(pair) for k, pair in masks.items()}
    assert sealed["plans_sha256"] == digest(rows)
    assert sealed["instructions_sha256"] == sha256(pairs.RUBRIC.encode()).hexdigest()
    assert sealed["rows_sha256"] == {j: digest(batch) for j, batch in batches.items()}
    assert len(masks) == len(set(masks.values())) == 52
    assert set(masks.values()) == {(sid, arm) for sid in rows for arm in ("p2", "p3")}
    assert set(ratings) == set(batches) == {"u", "v"}
    assert batches["u"] != batches["v"]
    for judge, batch in batches.items():
        assert len(batch) == len({item["id"] for item in batch}) == 52
        assert [r["id"] for r in ratings[judge]] == [r["id"] for r in batch]
        for item in batch:
            sid, arm = masks[item["id"]]
            source = rows[sid]
            assert item == {
                "id": item["id"],
                "event": source["event"],
                "field": source["field"],
                "test": source[arm],
            }
            assert source["field"] == design.LABELS[sid[0]][source["code"]]
            assert source["plan"]["unit"] == design.UNITS[sid[0]]
            assert source["plan"]["upper_cut"] == source["plan"]["lower_cut"] == "0"


def test_paired_replay_and_independent_decoding(ratings):
    replay = pairs.evaluate(ratings)
    assert replay == pairs.read(pairs.HERE / "pairs.json")
    masks = pairs.read(pairs.HERE / "pair_lock.json")["mapping"]
    decoded = {
        (sid, arm, j): r["code"]
        for j, votes in ratings.items()
        for r in votes
        for sid, arm in [masks[r["id"]]]
    }
    prior = {
        r["id"]: r["actions"]["off"]
        for r in pairs.read(pairs.OLD / "results.json")["cases"]
    }
    missing = set()
    for row in replay["cases"]:
        sid = row["id"]
        old = prior[sid]
        assert row["field"] == design.LABELS[sid[0]][old["pick"]]
        for arm in ("p2", "p3"):
            assert row["codes"][arm] == [decoded[sid, arm, j] for j in pairs.JUDGES]
        assert row["observed"] == old["observed"]
        if old["observed"] is None:
            assert row["decision"] == "missing"
            missing.add(sid)
        else:
            assert row["decision"] == ("upper" if old["observed"] > 0 else "lower")
    assert missing == {"S04", "S07", "S08", "S10", "S16"}
    for family, n, observed in (("S", 18, 13), ("A", 8, 8)):
        summary = replay["panels"][family]
        assert summary["n"] == n
        assert summary["p2"]["both_D"] == 0
        assert summary["p3"]["both_D"] == n
        assert summary["p3"]["both_D_observed"] == observed


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ("order", "unexpected review order"),
        ("absent", "unexpected review order"),
        ("code", "invalid code"),
        ("empty", "invalid code"),
        ("altered", "review forms changed"),
    ],
)
def test_reject_ambiguous_or_modified_ballots(
    monkeypatch, rows, ratings, change, error
):
    snapshot = deepcopy(rows)
    monkeypatch.setattr(pairs, "inputs", lambda: snapshot)
    votes = ratings["v"]
    if change == "order":
        votes.reverse()
    elif change == "absent":
        votes.pop()
    elif change == "code":
        votes[0]["code"] = "?"
    elif change == "empty":
        votes[0]["reason"] = " "
    else:
        snapshot["A01"]["p3"] += "評讀後改寫"
    with pytest.raises(ValueError, match=error):
        pairs.evaluate(ratings)


def test_zero_and_single_judge_do_not_count_as_resolved(monkeypatch, rows, ratings):
    monkeypatch.setattr(pairs, "inputs", lambda: rows)
    records = pairs.read(pairs.OLD / "results.json")
    raw = pairs.read
    monkeypatch.setattr(
        pairs,
        "read",
        lambda path: records if path == pairs.OLD / "results.json" else raw(path),
    )
    actions = {r["id"]: r["actions"]["off"] for r in records["cases"]}
    actions["A01"]["observed"] = 0
    masks = raw(pairs.HERE / "pair_lock.json")["mapping"]
    next(r for r in ratings["u"] if masks[r["id"]] == ["A02", "p3"])["code"] = "F"
    result = pairs.evaluate(ratings)
    assert (
        next(d for d in result["cases"] if d["id"] == "A01")["decision"]
        == "inconclusive"
    )
    assert result["panels"]["A"]["p3"] == {
        "both_D": 7,
        "both_D_observed": 6,
        "same": 7,
        "per_judge": [7, 8],
    }
    actions["A01"]["pick"] = "Q" if actions["A01"]["pick"] != "Q" else "P"
    with pytest.raises(ValueError, match="different P2 choice"):
        pairs.evaluate(ratings)


def test_posthoc_input_ablation_is_reproducible():
    from research.hypogen2.p3 import sensitivity

    report = sensitivity.run()
    assert report == pairs.read(pairs.HERE / "sensitivity.json")
    assert report["distinct_pairs"] == 8
    assert sum(report["same_pair_from_label_and_unit_only"].values()) == 26
    assert sum(report["same_metric_from_test_and_event_without_label"].values()) == 23
    assert {case["id"] for case in report["differences"]} == {"S05", "S06", "S16"}
