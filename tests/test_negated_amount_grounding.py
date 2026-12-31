"""Explicit assertions only; this is not a general negation verifier."""
import pytest
from research_app.auto_questions import rejection


def verdict(quote, baseline):
    data = {"evidence": [{"id": "E1", "quote": quote}], "event_text": quote,
            "finance": {"calculations": []}}
    return rejection({"evidence_ids": ["E1"], "baseline": baseline}, data)


@pytest.mark.parametrize("quote,baseline", [
    ("2024年營收不是 146 億美元。", "2024年營收是146億美元。"),
    ("2024年第一季淨利不是 2,900 萬元。", "2024年第一季淨利是2,900萬元。"),
])
def test_identical_explicit_denial_is_not_positive_evidence(quote, baseline):
    assert verdict(quote, baseline) is not None


@pytest.mark.parametrize("quote,baseline", [
    ("營收不是150億美元，營收是146億美元。", "營收是146億美元。"),
    ("營收是146億美元。", "營收是146億美元。"),
    ("營收不是146億美元。", "若營收是146億美元，則利潤改善。"),
    ("第一季營收不是146億美元，第二季營收是146億美元。", "第二季營收是146億美元。"),
    ("若需求萎縮；營收不是146億美元。", "營收是146億美元。"),
    ("營收不是146億美元。", "若需求增加；營收是146億美元。"),
    ("2024年；營收不是146億美元。2025年；營收是146億美元。", "營收是146億美元。"),
    ("營收不是150億美元,營收是146億美元。", "營收是146億美元。"),
    ("營收不是146億美元。", "營收是146億美元。"),
    ("2024年營收不是146億美元。", "2025年營收是146億美元。"),
    ("The company reported revenue was not $14.6 billion.", "營收為146億美元。"),
])
def test_distinct_numbers_hypotheses_and_qualifiers_are_not_conflated(quote, baseline):
    assert verdict(quote, baseline) is None
