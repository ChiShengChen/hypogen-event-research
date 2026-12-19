"""Rebuild isolated packets, decisions and reference values offline, without model calls."""

from copy import deepcopy

import pytest

from research.hypogen2.compiler_blind.isolated import design, score
from research.hypogen2.compiler_blind.isolated.design import HERE, read


@pytest.fixture(scope="module")
def study():
    pairs = read(HERE / "cases.json")
    records = design.build(pairs)
    inputs = design.packets(records)
    raw = read(HERE / "responses.json")
    computed = read(HERE / "results.json")
    return pairs, records, inputs, raw, computed


def test_locked_inputs_and_same_candidates(study):
    pairs, records, books, raw, _ = study
    assert design.lock(pairs, books) == read(HERE / "lock.json")
    assert len(raw) == len(books) == 8
    for side in (0, 1):
        names = [role + str(side) for role in design.ROLES]
        packets = [books[n]["items"] for n in names]
        assert all(len(rows) == 10 for rows in packets)
        assert len({row["issuer"] for row in packets[0]}) == 10
        for proposal, plain, control, diagnostic in zip(*packets, strict=True):
            assert set(proposal) == {"id", "issuer", "period", "event"}
            assert {k: plain[k] for k in proposal} == proposal
            assert set(plain) == set(proposal) | {"fields", "unit", "options"}
            for equipped in (control, diagnostic):
                assert {k: v for k, v in equipped.items() if k != "example"} == plain
                assert set(equipped["example"]) == {"rows", "columns", "values"}
            assert len(control["example"]["rows"]) == len(diagnostic["example"]["rows"])
            assert len(set(control["example"]["values"].values())) <= len(
                set(diagnostic["example"]["values"].values())
            )
    proposals = design.answers(records, raw, "generate")
    sheets, mapping = design.reviews(records, proposals)
    assert design.lock_review(raw, sheets) == read(HERE / "review_lock.json")
    assert mapping["a"] != mapping["b"]
    for name, sheet in sheets.items():
        assert len(sheet["items"]) == 20
        for entry in sheet["items"]:
            assert set(entry) == {"id", "issuer", "event", "period", "answer"}
            q = mapping[name][entry["id"]]
            assert entry["answer"] == proposals[q]


def test_replay_formulas_votes_and_primary_outcomes(study):
    _, records, _, raw, result = study
    proposals = design.answers(records, raw, "generate")
    _, mapping = design.reviews(records, proposals)
    votes = read(HERE / "votes.json")
    unmasked = {j: score.decisions(v, mapping[j]) for j, v in votes.items()}
    ranks = {arm: design.answers(records, raw, arm) for arm in design.ARMS}
    joint = []
    for q, case in result["cases"].items():
        record = records[q]
        expected = score.truth(record)
        assert len(expected) == 500 and case["gold"] == record["correct"]
        assert case["rank"] == {arm: ranks[arm][q] for arm in design.ARMS}
        assert case["votes"] == {j: v[q] for j, v in unmasked.items()}
        # The full command also recomputes the token counts with o200k_base.
        replay = score.check(proposals[q], record, expected, case["tokens"] <= 1200)
        assert replay == case["generation"]
        double = all(v["fit"] and v["test"] for v in case["votes"].values())
        assert case["dual"] == double and case["joint"] == (double and replay["hit"])
        if case["joint"]:
            joint.append(case["pair"])
    assert len(joint) == result["summary"]["joint"]["cases"]
    assert (
        sum(joint.count(k) == 2 for k in set(joint))
        == result["summary"]["joint"]["pairs"]
    )
    for arm in design.ARMS:
        assert result["summary"]["rank"][arm]["cases"] == sum(
            pick == records[q]["correct"] for q, pick in ranks[arm].items()
        )
    for arm in ("plain", "control"):
        assert result["summary"]["changes"][arm] == score.compare(
            result["cases"].values(), arm, "diagnostic"
        )


def test_books_reject_partial_or_crossed_answer_files(study):
    _, records, _, raw, _ = study
    wrong = deepcopy(raw)
    wrong["plain0"] = wrong["plain1"]
    with pytest.raises(ValueError, match="answer"):
        design.answers(records, wrong, "plain")
    with pytest.raises(ValueError, match="incomplete"):
        score.decisions({}, {"T01": "Q01"})
    with pytest.raises(ValueError, match="schema"):
        score.decisions(
            {"T01": {"fit": True, "test": 1, "reason": "OK"}}, {"T01": "Q01"}
        )


def test_pair_level_statistics_keep_fixed_and_broken_cases_separate():
    cases = [
        {"pair": 1, "rank": {"a": "K1", "b": "K2"}, "gold": "K2"},
        {"pair": 1, "rank": {"a": "K2", "b": "K3"}, "gold": "K2"},
        {"pair": 2, "rank": {"a": "K1", "b": "K3"}, "gold": "K4"},
        {"pair": 2, "rank": {"a": "K4", "b": "K4"}, "gold": "K4"},
    ]
    assert score.compare(cases, "a", "b") == {
        "gains": 1,
        "losses": 1,
        "switched": 3,
        "effect_pp": 0.0,
        "descriptive_sign_flip": 1.0,
    }
