"""Profit-flip zero boundary, tenths (成) and scale-equivalent money amounts.

Covers the two saved false rejections named P05 (Etsy, PR #236) and Q10
(Johnson & Johnson, PR #237) and the cases an earlier prototype let through.
"""
import json
from pathlib import Path

import pytest

from research_app import auto_questions as aq
from research_app import money_units
from research_app.auto_questions import currency_notes, quantities, rejection
from research_app.chinese_percent import tenth_values

ROOT = Path(__file__).resolve().parents[1]
BLOCKED = "金額或比例未能對應引文或試算"


def data(event="公司公告收購。", evidence=()):
    return {"evidence": list(evidence), "event_text": event, "finance": {"calculations": []}}


def cited(quote, **extra):
    return data(evidence=[dict(id="E1", quote=quote, **extra)])


def saved(path):
    record = json.loads((ROOT / path).read_text(encoding="utf-8"))
    return json.loads(record["model_messages"][-1]), record["packet"]


# ---------------------------------------------------------------- P05: zero boundary


def test_p05_saved_candidates_are_no_longer_rejected():
    batch, packet = saved("research/hypogen2/goal_budgeted_blind/P05_hypogen.json")
    assert len(batch["candidates"]) == 2
    for row in batch["candidates"]:
        assert row["profit_flip"].startswith("> 0 美元")
        assert rejection(row, packet) is None


def test_p05_saved_response_now_yields_a_card():
    batch, packet = saved("research/hypogen2/goal_budgeted_blind/P05_hypogen.json")
    compiled = aq.compile_batch(aq.AutoBatch.model_validate(batch), packet, 1)
    assert len(compiled["selected"]) == 1
    assert compiled["action"] == "research"


@pytest.mark.parametrize("op", [">", ">=", "<", "<=", "≥", "≤", "＞", "＜"])
def test_profit_flip_leading_inequality_against_zero_is_a_sign_boundary(op):
    row = {"evidence_ids": [], "profit_flip": f"{op} 0 美元時，差額使營業利益高於未出售基準。等於零為損益兩平。"}
    assert rejection(row, data()) is None


@pytest.mark.parametrize("text", [
    "= 0 美元，本次處分不影響獲利。",
    "!= 0 美元時才需要重估。",
    "＝0 美元，本次處分不影響獲利。",
])
def test_profit_flip_equality_with_zero_still_needs_evidence(text):
    assert rejection({"evidence_ids": [], "profit_flip": text}, data()) == BLOCKED


@pytest.mark.parametrize("text", [
    "> 0 美元時成立，去年處分損益實際=0美元。",
    "> 0 美元時成立，但公司已認列損失 500 萬美元。",
    "> 0 美元時成立；毛利率將提高 12%。",
    "> 5 美元時才增利。",
    "公司處分損益為 0 美元，故不影響獲利。",
    "差額 > 0 美元時才增利。",
])
def test_profit_flip_cannot_launder_other_amounts(text):
    assert rejection({"evidence_ids": [], "profit_flip": text}, data()) == BLOCKED


@pytest.mark.parametrize("field", ["mechanism", "baseline", "question", "rival", "metric", "source"])
def test_leading_zero_outside_condition_fields_still_needs_evidence(field):
    assert rejection({"evidence_ids": [], field: "> 0 美元時成立。"}, data()) == BLOCKED


def test_full_width_operator_in_outcome_field_is_a_threshold():
    row = {"evidence_ids": [], "expected": "＞0 美元／次。公告日條款明示須額外付款。",
           "alternative": "＝0 美元／次。公告日條款明示無須額外付款。"}
    assert rejection(row, data()) is None
    row["expected"] = "＞0 美元／次，去年實際收費＝0 美元。"
    assert rejection(row, data()) == BLOCKED


def test_disclosed_zero_still_supports_a_zero_statement():
    row = {"evidence_ids": [], "profit_flip": "公司處分損益為 0 美元，故不影響獲利。"}
    assert rejection(row, data("公司公告本次處分損益為0美元。")) is None


# ---------------------------------------------------------------- tenths (成)


@pytest.mark.parametrize("text,expected", [
    ("毛利率提高一成。", {10}),
    ("營收減少一成的情境", {-10}),
    ("約兩成至三成", {20, 30}),
    ("三成五。", {35}),
    ("兩成半左右", {25}),
    ("3.5成以上", {35}),
    ("下滑2成，", {-20}),
    ("一成多", {10}),
])
def test_tenths_are_percentages(text, expected):
    assert {value for value, unit in tenth_values(text) if unit == "%"} == expected


@pytest.mark.parametrize("text", ["統一成本結構", "第一成員", "達成目標", "完成，", "十成把握", "二合一成為主流"])
def test_ordinary_words_with_cheng_are_not_tenths(text):
    assert tenth_values(text) == set()


@pytest.mark.parametrize("field", ["expected", "profit_flip", "mechanism"])
def test_unsupported_tenth_is_rejected_even_after_a_zero_threshold(field):
    row = {"evidence_ids": [], field: "> 0 美元時成立；毛利率將提高一成。"}
    assert rejection(row, data()) == BLOCKED


def test_tenth_matches_a_disclosed_percentage():
    row = {"evidence_ids": [], "mechanism": "公告稱毛利率提高一成。"}
    assert rejection(row, data("公司公告毛利率提高 10%。")) is None
    assert rejection(row, data("公司公告毛利率提高一成。")) is None
    assert rejection(row, data("公司公告毛利率提高 12%。")) == BLOCKED


def test_counts_with_classifiers_remain_outside_amount_and_ratio_checks():
    # Known limit, unchanged from before: only amounts and ratios are grounded.
    row = {"evidence_ids": [], "expected": "> 0 美元（交易後增量），每店多賣七箱。"}
    assert rejection(row, data()) is None


# ---------------------------------------------------------------- Q10: currency scale


Q10_QUOTE = "for $132.00 per share in cash for a total equity value of approximately $14.6 billion."


def test_q10_saved_candidates_are_no_longer_rejected():
    batch, packet = saved("research/hypogen2/goal_three_arm/Q10_new.json")
    timing, financing = batch["candidates"]
    assert "146 億美元" in financing["profit_flip"]
    assert rejection(timing, packet) is None
    assert rejection(financing, packet) is None
    assert currency_notes(timing, packet) == []
    notes = currency_notes(financing, packet)
    assert len(notes) == 1 and "幣別" in notes[0]


def test_q10_saved_response_now_yields_a_card():
    batch, packet = saved("research/hypogen2/goal_three_arm/Q10_new.json")
    compiled = aq.compile_batch(aq.AutoBatch.model_validate(batch), packet, 1)
    assert len(compiled["selected"]) == 1
    assert not [r for r in compiled["rejected"] if r["reason"] == BLOCKED]


@pytest.mark.parametrize("quote,amount,note", [
    ("total equity value of approximately $14.6 billion.", "146 億美元", True),
    ("total equity value of approximately US$14.6 billion.", "146 億美元", False),
    ("approximately $14.6 billion, stated in U.S. dollars.", "146 億美元", False),
    ("brand for $700 million at closing", "7 億美元", True),
    ("a $50 million convertible preferred equity investment", "5,000 萬美元", True),
    ("a $50 million convertible preferred equity investment", "0.5 億美元", True),
    ("upfront payment of US$100 million.", "1 億美元", False),
    ("trucks and equipment for £120 million", "1.2 億英鎊", False),
    ("an investment of €2 billion", "20 億歐元", False),
    ("consideration of NT$3 億", "3 億新台幣", False),
    ("total equity value of approximately $14.6 billion.", "$14.6 billion", False),
])
def test_same_amount_in_another_scale_unit_is_supported(quote, amount, note):
    row = {"evidence_ids": ["E1"], "baseline": f"交易對價約 {amount}。"}
    packet = cited(quote)
    assert rejection(row, packet) is None
    assert bool(currency_notes(dict(row, question="對價是否足夠？"), packet)) is note


@pytest.mark.parametrize("quote,amount", [
    ("total equity value of approximately $14.6 million.", "146 億美元"),   # wrong scale
    ("total equity value of approximately $14.6 billion.", "150 億美元"),   # rounded
    ("total equity value of approximately $14.6 billion.", "146 億歐元"),   # other currency
    ("total equity value of approximately $14.6 billion.", "146 億英鎊"),
    ("total equity value of approximately C$14.6 billion.", "146 億美元"),  # Canadian dollars
    ("approximately $14.6 billion (all figures in Canadian dollars).", "146 億美元"),
    ("approximately A$14.6 billion.", "146 億美元"),
    ("a total of 14.6 billion shares outstanding.", "146 億美元"),          # not money
    ("trucks and equipment for £120 million", "1.2 億美元"),
    ("an investment of €2 billion", "20 億美元"),
    ("total equity value of approximately $14.6 billion.", "146 億元"),     # bare 元 is not a dollar
])
def test_different_amount_or_currency_is_still_rejected(quote, amount):
    row = {"evidence_ids": ["E1"], "baseline": f"交易對價約 {amount}。"}
    assert rejection(row, cited(quote)) == BLOCKED


def test_another_dollar_named_in_any_visible_excerpt_blocks_the_usd_assumption():
    packet = data(evidence=[
        dict(id="E1", quote="total equity value of approximately $14.6 billion."),
        dict(id="E2", quote="All amounts are in Canadian dollars unless otherwise noted."),
    ])
    row = {"evidence_ids": ["E1"], "baseline": "交易對價約 146 億美元。"}
    assert rejection(row, packet) == BLOCKED


def test_declared_row_currency_decides_a_bare_dollar():
    row = {"evidence_ids": ["E1"], "baseline": "交易對價約 146 億美元。", "question": "對價是否足夠？"}
    usd = cited("approximately $14.6 billion.", currency="USD")
    assert rejection(row, usd) is None and currency_notes(row, usd) == []
    cad = cited("approximately $14.6 billion.", currency="CAD")
    assert rejection(row, cad) == BLOCKED
    assert rejection(dict(row, baseline="交易對價約 146 億加元。"), cad) is None


def test_usd_assumption_can_be_switched_off(monkeypatch):
    monkeypatch.setattr(money_units, "ASSUME_USD_FOR_BARE_DOLLAR", False)
    row = {"evidence_ids": ["E1"], "baseline": "交易對價約 146 億美元。"}
    assert rejection(row, cited("approximately $14.6 billion.")) == BLOCKED
    assert rejection(row, cited("approximately US$14.6 billion.")) is None


def test_event_text_is_the_basis_when_no_evidence_is_visible():
    row = {"evidence_ids": [], "mechanism": "若以 5,000 萬美元特別股支應 3,850 萬美元現金對價。"}
    event = "agreed to acquire Navitas for $38.5 million in cash, financed with a $50 million preferred investment."
    assert rejection(row, data(event)) is None
    assert rejection(dict(row, mechanism=row["mechanism"] + "差額為 1,150 萬美元。"), data(event)) == BLOCKED


def test_sign_is_compared_together_with_the_amount():
    packet = cited("公司公告營收減少 5,000 萬美元。")
    assert rejection({"evidence_ids": ["E1"], "mechanism": "營收減少 0.5 億美元。"}, packet) is None
    # The same magnitude stated as a positive amount is a different signed quantity.
    assert rejection({"evidence_ids": ["E1"], "mechanism": "營收增加了 0.5 億美元。"}, packet) == BLOCKED


@pytest.mark.parametrize("value,unit,expected", [
    ("14.6", "$billion", (14_600_000_000, "$")),
    ("146", "億美元", (14_600_000_000, "USD")),
    ("146", "億 美元", (14_600_000_000, "USD")),
    ("5000", "萬美元", (50_000_000, "USD")),
    ("100", "us$million", (100_000_000, "USD")),
    ("120", "£million", (120_000_000, "GBP")),
    ("1.2", "億英鎊", (120_000_000, "GBP")),
    ("3", "百萬歐元", (3_000_000, "EUR")),
    ("2", "兆日圓", (2_000_000_000_000, "JPY")),
    ("7", "元", (7, "元")),
])
def test_money_key_reads_scale_and_currency(value, unit, expected):
    from decimal import Decimal
    assert money_units.money_key(Decimal(value), unit) == expected


@pytest.mark.parametrize("unit", ["%", "billion", "億", "億戶", "倍", "bps", "個百分點", "invalid fraction"])
def test_money_key_ignores_units_without_a_currency(unit):
    from decimal import Decimal
    assert money_units.money_key(Decimal("5"), unit) is None


def test_new_currency_names_are_parsed_as_amounts():
    assert ("1.2", "億英鎊") in {(str(v), u) for v, u in quantities("對價約 1.2 億英鎊")}
    assert ("120", "£million") in {(str(v), u) for v, u in quantities("for £120 million", basis=True)}
    # ISO codes are prefixes only, so ordinary English words are not currencies.
    assert not [u for _, u in quantities("3 audio streams and 5 CAD seats", basis=True) if u in ("aud", "cad")]
