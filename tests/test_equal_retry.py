"""Guard against label leakage, asymmetric preprocessing and counting common drafts twice."""

from copy import deepcopy

import pytest
from test_economic_focus import SPEC
from test_unified import ABSTAIN, CONTEXT, proposal
from test_unified import FIRST as VALID

from research.hypogen2.retry import audit, design, routes, score


def test_new_draft_packets_separate_siblings_and_reference():
    index, batches = design.packets()
    assert len(index) == 120 and len(batches) == 6
    all_ids = []
    for rows in batches.values():
        keys = [index[r["id"]] for r in rows]
        assert len(keys) == len({k[:2] for k in keys}) == 20
        assert all(set(r) == {"id", "issuer", "period", "event"} for r in rows)
        all_ids.extend(keys)
    assert sorted(all_ids) == design.IDS


@pytest.mark.parametrize("n", [0, 1, 2, 5, 17, 120])
def test_retry_order_never_places_siblings_together(n):
    ids = design.IDS[:n]
    groups = audit.split(ids)
    assert groups == audit.split(ids)
    assert sorted(k for g in groups for k in g) == ids
    assert all(len(g) == len({k[:2] for k in g}) for g in groups)


def test_three_valid_answers_go_to_three_independent_readers_per_panel():
    review = {
        (k, a): {"proposal": {"metric": "同一測試"}}
        for k in design.IDS[:11]
        for a in design.ARMS
    }
    sheets, order = audit.distribute(review)
    for name, rows in sheets.items():
        assert len({k for k, a in order[name]}) == len(rows)
        assert all(set(x) == {"id", "proposal"} for x in rows)
    for panel in "uv":
        assert sorted(
            pair
            for name, group in order.items()
            if name.startswith(panel)
            for pair in group
        ) == sorted(review)


def cell(status="accepted", hit=True, initial=None):
    return {
        "initial": initial or status,
        "votes": {p: {"fit": int(hit), "test": int(hit)} for p in "uv"}
        if status == "accepted"
        else {},
        "status": status,
        "hit": hit,
        "test": hit,
        "fit": hit,
        "input": 500,
        "output": 300,
    }


def case(**rows):
    return {
        "drafts": rows,
        "outcomes": {m: score.policy(rows, m) for m in score.METHODS},
    }


def test_matched_quarter_repair_precedes_retry_and_retains_original_route():
    event = CONTEXT | {
        "period": "2025年第1季",
        "event": CONTEXT["event"] + "載客量年增。",
    }
    direct = proposal(VALID | {"baseline": "2025Q1逐日對2024Q1同線客流"})
    focused = proposal(SPEC | {"window": "2025Q1逐日", "baseline": "2024Q1同線客流"})
    answers = {"first": direct, "direct": direct, "focus": focused}
    rows = {k: routes.run(event, k, v) for k, v in answers.items()}
    assert rows["first"] == rows["direct"]
    assert rows["first"]["initial"] == "invalid"
    assert all(r["status"] == "accepted" for r in rows.values())
    routes.production(event, answers, rows)
    c = case(first=cell(initial="invalid"), direct=cell(), focus=cell(hit=False))[
        "outcomes"
    ]
    assert not c["original"]["selected"]
    assert c["deployed"]["calls"] == 2 and not c["deployed"]["hit"]
    assert c["economic"] == c["shared"] == c["retry"] and c["shared"]["hit"]


@pytest.mark.parametrize("sample", [ABSTAIN, proposal(VALID)])
def test_never_retry_valid_or_explicit_abstention(sample):
    rows = {"first": routes.run(CONTEXT, "first", sample)}
    routes.production(CONTEXT, {"first": sample}, rows)
    assert rows["first"]["status"] == ("abstain" if sample == ABSTAIN else "accepted")
    c = case(first=cell(status=rows["first"]["status"]))["outcomes"]
    assert all(x["calls"] == 1 for x in c.values())


def test_shared_drafts_and_tied_sibling_gains_do_not_create_evidence():
    records = {k: case(first=cell()) for k in design.IDS}
    summary = score.compare(records)["comparison"]
    assert summary["exact_two_sided_p"] is None
    for key, hit in [("01a", True), ("01b", False)]:
        records[key] = case(
            first=cell("invalid", False), direct=cell(hit=hit), focus=cell(hit=not hit)
        )
    combined = score.compare(records)
    assert (
        combined["methods"]["retry"]["hit"]
        == combined["methods"]["economic"]["hit"]
        == 119
    )
    assert combined["methods"]["economic"]["calls"] == 122
    c = combined["comparison"]
    assert (
        c["union"] == 120
        and c["informative_pairs"] == 0
        and c["exact_two_sided_p"] == 1
    )
    assert c["retry_only"] == ["01a"] and c["economic_only"] == ["01b"]
    unequal = deepcopy(records)
    unequal["01a"]["outcomes"]["economic"]["input"] += 1
    with pytest.raises(ValueError, match="unequal opportunity"):
        score.compare(unequal)


def test_wrong_denominator_and_incomplete_vote_fail_closed(monkeypatch):
    with pytest.raises(ValueError, match="denominator"):
        score.compare({})
    monkeypatch.setattr(
        score,
        "read_answers",
        lambda *args: [{"fit": 1, "test": 1, "reason": "checked"}],
    )
    with pytest.raises(ValueError, match="incomplete review"):
        score.ballots({"u1": [{}]}, {"u1": [("01a", "first")]})


def test_minimum_two_sided_probability_uses_companies_not_events():
    records = {k: case(first=cell()) for k in design.IDS}
    for k in design.IDS[:12]:
        records[k] = case(
            first=cell("invalid", False), direct=cell(hit=False), focus=cell(hit=True)
        )
    result = score.compare(records)["comparison"]
    assert result["informative_pairs"] == 6
    assert result["change"] == 12
    assert result["minimum_two_sided_p"] == result["exact_two_sided_p"] == 2 / 64
