"""P4 reproducibility and negative controls. No credentials, network or vocabulary required."""

import pytest

from research.hypogen2.p4 import design, review, score
from research.hypogen2.p4.design import ARMS, HERE, read


def test_blind_packets_split_siblings_and_never_read_keys(monkeypatch):
    def public(path):
        assert path == HERE / "events.json"
        return read(path)

    monkeypatch.setattr(design, "read", public)
    mask, sets = design.packets()
    assert len(mask) == 24
    assert sets["w1"] == sets["w3"] and sets["w2"] == sets["w4"]
    for rows in sets.values():
        assert all(set(item) == {"id", "issuer", "period", "event"} for item in rows)
        assert len({mask[item["id"]][:-1] for item in rows}) == len(rows) == 12
    assert not {r["id"] for r in sets["w1"]} & {r["id"] for r in sets["w2"]}


@pytest.fixture
def raw():
    return read(HERE / "answers.json"), read(HERE / "review_lock.json")["sizes"]


def test_product_registration_proposals_are_masked_for_review(raw):
    rows = review.decisions(*raw)
    assert len(rows) == 48
    mask, forms = review.forms(rows)
    assert len(mask) == 48 and forms["u"] != forms["v"]
    assert sorted(row["id"] for row in forms["u"]) == sorted(mask)
    for x in forms["u"]:
        assert set(x) == {
            "id",
            "issuer",
            "period",
            "event",
            "target",
            "why",
            "accept",
            "reject",
            "proposal",
        }
        if x["proposal"]:
            assert set(x["proposal"]) == {"clue", *review.contrast.Pair.model_fields}
            assert x["proposal"]["clue"] in x["event"]
    assert review.review_lock(*raw, rows) == read(HERE / "review_lock.json")


@pytest.mark.parametrize("mode", ["invalid", "abstain", "over_budget"])
def test_keep_failures_in_denominator(raw, mode):
    answers, sizes = raw
    source = answers["w1"][0]
    case = design.packets()[0][source["id"]]
    if mode == "invalid":
        source["proposal"] = {"metric": "fabricated"}
    elif mode == "abstain":
        source.update(proposal=None, gap="無可核對欄位")
    else:
        sizes["w1"][0] = design.OUTPUT + 1
    rows = review.decisions(answers, sizes)
    assert len(rows) == 48
    target = rows[case, "direct"]
    assert target["visible"] is None and target["rejection"] == mode


def test_no_duplicate_or_reordered_answer(raw):
    raw[0]["w3"].reverse()
    with pytest.raises(ValueError, match="reordered"):
        review.decisions(*raw)


def test_primary_requires_both_events_and_handles_ties():
    rows = {
        (f"{i:02}{x}", arm): {"pass": False}
        for arm in ARMS
        for i in range(1, 13)
        for x in "ab"
    }
    for i in range(1, 7):
        rows[f"{i:02}a", "switch"]["pass"] = True
    summary, pairs = score.tally(rows)
    assert (
        summary["switch"] == 0 and summary["exact_two_sided"] == 1 and len(pairs) == 12
    )
    for i in range(1, 7):
        rows[f"{i:02}b", "switch"]["pass"] = True
    summary, _ = score.tally(rows)
    assert summary["switch"] == 6 and summary["supports_switch"]
    assert summary["exact_two_sided"] == 1 / 32
    assert score.sign_test(5, 0) == score.sign_test(0, 5) == 1 / 16


def test_no_unknown_scores_or_missing_ballots():
    votes = read(HERE / "ratings.json")
    votes["v"][0]["fit"] = True
    with pytest.raises(ValueError, match="binary"):
        score.evaluate(votes)
    votes["v"].pop()
    with pytest.raises(ValueError, match="reordered"):
        score.evaluate(votes)


def test_archived_result_reconstructed_offline():
    result = score.evaluate(read(HERE / "ratings.json"))
    assert read(HERE / "results.json") == result
    assert len(result["cases"]) == 24 and len(result["pairs"]) == 12
    assert (
        result["secondary"]["direct"]["input_tokens"]
        == result["secondary"]["switch"]["input_tokens"]
    )
    for sid, arms in result["cases"].items():
        for arm, case in arms.items():
            assert case["pass"] == all(all(pair) for pair in case["votes"].values())
            if not case["pass"]:
                assert not result["pairs"][sid[:2]][arm]


def test_closed_book_proposals_survive_the_workbench_preview(raw):
    from research_app import contrast, mechanism_discovery

    answers, _ = raw
    _, books = design.packets()
    for writer, rows in books.items():
        for event, answer in zip(rows, answers[writer], strict=True):
            report = {
                "event_text": event["event"],
                "target": event["issuer"],
                "horizon": event["period"],
                "as_of": "2025-01-01T00:00:00Z",
            }
            result = mechanism_discovery.build(
                report, {k: v for k, v in answer.items() if k != "id"}
            )
            p = result["plan"]
            assert p and not contrast.preview(report, contrast.Plan(**p))["ready"]
            p.update(direct=True, confirmed=True, deadline="2026-01-01T00:00:00Z")
            assert contrast.preview(report, contrast.Plan(**p))["ready"]


def test_readable_audit_tracks_the_original_votes():
    from research.hypogen2.p4.cases import render

    assert render() == (HERE / "CASES.md").read_text(encoding="utf8")


@pytest.mark.parametrize("include_clue", [False, True])
def test_frozen_pool_ranking_and_error_decomposition(include_clue, monkeypatch):
    from research.hypogen2.p4 import ranking

    result = ranking.analyze(include_clue=include_clue)
    assert result == read(
        HERE / ("ranking_question.json" if include_clue else "ranking.json")
    )
    s = result["summary"]
    assert (s["both"], s["direct_only"], s["switch_only"], s["neither"]) == (
        4,
        0,
        5,
        15,
    )
    assert s["n"] - s["v20"] == s["neither"] + len(s["v20_selection_misses"])
    assert s["v20"] <= s["oracle"] == 9 and s["v20_pairs"] <= s["oracle_pairs"] == 2
    # Swapping writer labels cannot change the chosen text. Rank without any ballots.
    events = read(HERE / "events.json")
    answers = read(HERE / "answers.json")
    aliases, _ = design.packets()
    monkeypatch.setattr(ranking, "read", lambda path: pytest.fail(str(path)))
    swapped = {
        k: answers[v]
        for k, v in zip(("w1", "w2", "w3", "w4"), ("w3", "w4", "w1", "w2"), strict=True)
    }
    ranked = ranking.rank(events, swapped, aliases, include_clue=include_clue)
    for sid, r in ranked.items():
        assert (
            r["choice"]
            == {"direct": "switch", "switch": "direct", None: None}[
                result["rows"][sid]["choice"]
            ]
        )
