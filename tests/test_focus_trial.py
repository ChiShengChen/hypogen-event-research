"""Verify masking, candidate projection and the paired comparison without a tokenizer."""

from collections import Counter

import pytest
from test_economic_focus import SPEC
from test_unified import CONTEXT, FIRST, proposal

from research.hypogen2.focus import audit, design, score
from research_app import contrast


def test_blind_packets_and_assignment():
    index, sheets = design.packets()
    assert len(index) == 100
    for i in range(1, 13, 2):
        rows = sheets[f"w{i:02}"]
        assert rows == sheets[f"w{i + 1:02}"]
        assert len({index[e["id"]][:2] for e in rows}) == len(rows)
        assert all(set(e) == {"id", "issuer", "period", "event"} for e in rows)
    assert Counter(x["id"] for sheet in sheets.values() for x in sheet) == {
        k: 2 for k in index
    }


def test_mask_no_competing_proposal_or_extra_fields():
    review = {}
    for arm, p in [("direct", FIRST), ("focus", SPEC)]:
        status, view = audit.replay(CONTEXT, arm, proposal(p))
        assert status["valid"] and set(view) == {"clue", *contrast.Pair.model_fields}
        assert audit.replay(CONTEXT, arm, None)[1] is None
        for k in range(20):
            if arm == "focus" or k % 3:
                review[str(k), arm] = {"proposal": view}
    sheets, order = audit.mask(review)
    assert Counter(x for items in order.values() for x in items) == {
        k: 2 for k in review
    }
    for name, indices in order.items():
        assert len(indices) == len({k for k, _ in indices})
        assert all(set(r) == {"proposal", "id"} for r in sheets[name])


def test_invalidity_and_shared_pairs():
    def cell(k, arm):
        valid = k < 4
        hit = valid and (k < 2 if arm == "focus" else k == 2)
        return {
            "raw_valid": valid,
            "valid": valid,
            "fit": hit,
            "test": hit,
            "hit": hit,
            "input": 1,
            "output": 1,
            "failure": None if valid else "invalid",
            "votes": {s: {"fit": int(hit), "test": int(hit)} for s in "uv"}
            if valid
            else {},
        }

    cases = {
        f"{i // 2 + 1:02}{'ab'[i % 2]}": {arm: cell(i, arm) for arm in design.PROMPTS}
        for i in range(100)
    }
    result = score.summarize(cases)
    comparison = result["comparison"]
    assert comparison["change"] == 1 and comparison["union"] == 3
    assert comparison["pair_changes"][:2] == [2, -1]
    assert comparison["paired_sign_flip_p"] == 1
    assert result["arms"]["focus"]["complete_pairs"] == 1
    assert result["arms"]["focus"]["failures"] == {"invalid": 96}


def test_incomplete_ballot_not_scored(monkeypatch):
    monkeypatch.setattr(
        score, "read_answers", lambda *args: [{"fit": 1, "test": 1, "reason": "valid"}]
    )
    with pytest.raises(ValueError, match="missing panel"):
        score.load_votes({"u1": [{}]}, {"u1": [("01a", "direct")]})
