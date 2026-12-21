"""Two narrow allowances in the numeric screen: zero conditions and restated amounts.

Both were added for saved false rejections: P05 (Etsy, PR #236), Q10 (Johnson &
Johnson, PR #237) and several candidates of the Claude three-arm run. Both fail
closed: whatever they do not recognise is judged exactly as before.
"""
import json
from fractions import Fraction
from pathlib import Path

import pytest

from research_app import auto_questions as aq
from research_app import money_units
from research_app.auto_questions import currency_notes, quantities, rejection

ROOT = Path(__file__).resolve().parents[1]
BLOCKED = "金額或比例未能對應引文或試算"
B = "Nxera will receive an upfront payment of US$100 million."


def data(event="公司公告收購。", evidence=()):
    return {"evidence": list(evidence), "event_text": event, "finance": {"calculations": []}}


def cited(quote, **extra):
    return data(evidence=[dict(id="E1", quote=quote, **extra)])


def saved(path, index=None):
    record = json.loads((ROOT / path).read_text(encoding="utf-8"))
    batch = json.loads(record["model_messages"][-1])
    return (batch if index is None else batch["candidates"][index]), record["packet"]


def noticed(row, packet):
    return bool(currency_notes(dict(row, question="對價是否足夠？"), packet))


# ------------------------------------------------------------- saved candidates


def test_p05_saved_candidates_are_no_longer_rejected():
    batch, packet = saved("research/hypogen2/goal_budgeted_blind/P05_hypogen.json")
    assert len(batch["candidates"]) == 2
    for row in batch["candidates"]:
        assert row["profit_flip"].startswith("> 0 美元")
        assert rejection(row, packet) is None
    compiled = aq.compile_batch(aq.AutoBatch.model_validate(batch), packet, 1)
    assert len(compiled["selected"]) == 1 and compiled["action"] == "research"


def test_q10_saved_candidates_are_no_longer_rejected_and_the_assumption_is_flagged():
    batch, packet = saved("research/hypogen2/goal_three_arm/Q10_new.json")
    first, second = batch["candidates"]
    assert "146 億美元" in second["profit_flip"] and "$14.6 billion" in packet["evidence"][0]["quote"]
    assert rejection(first, packet) is None and rejection(second, packet) is None
    assert not currency_notes(first, packet) and len(currency_notes(second, packet)) == 1
    compiled = aq.compile_batch(aq.AutoBatch.model_validate(batch), packet, 1)
    assert len(compiled["selected"]) == 1


@pytest.mark.parametrize("name,index,fragment", [
    ("C03_new", 2, "<= 0 個百分點"),      # zero condition written after its label
    ("C12_old", 0, ">0 個百分點"),
    ("C08_new", 1, "< 0 個百分點"),
    ("C04_old", 0, "US$100百萬"),         # US$100 million with a Chinese scale
    ("C07_old", 0, "1.2億英鎊"),          # £120 million
    ("C10_new", 0, "10.55億美元"),        # $1.055 billion
])
def test_saved_candidates_of_the_claude_run_pass(name, index, fragment):
    row, packet = saved(f"research/hypogen2/claude_three_arm/{name}.json", index)
    assert any(fragment in v for v in row.values() if isinstance(v, str))
    assert rejection(row, packet) is None


@pytest.mark.parametrize("name,index,fragment", [
    ("C05_new", 1, "$25百萬"),            # a bare "$" in the card must name its currency
    ("C12_old", 1, "20%"),                # thresholds chosen by the model stay unsupported
    ("C11_old", 1, "50%"),
    ("C10_old", 0, "10 倍"),
    ("C11_old", 0, ">0%"),                # zero in the question, equality elsewhere
])
def test_saved_candidates_that_stay_rejected(name, index, fragment):
    row, packet = saved(f"research/hypogen2/claude_three_arm/{name}.json", index)
    assert any(fragment in v for v in row.values() if isinstance(v, str))
    assert rejection(row, packet) == BLOCKED


# ------------------------------------------------------------- zero conditions


@pytest.mark.parametrize("field", ["expected", "alternative", "profit_flip"])
@pytest.mark.parametrize("text", [
    "> 0 美元時，差額使營業利益高於未出售基準。等於零為損益兩平，小於零則稀釋獲利。",
    "利差 > 0 個百分點",
    "逾放比相對同業差距 <= 0 個百分點",
    "披露的 Torii 非 GAAP 利潤率影響 < 0 個百分點",
    "毛利率變動 ≥ 0%，且營收年增 > 0%",
    "增量毛利減新增固定成本 ＞ 0 美元",
    "公告後十二個月內利差 ≧ 0 個百分點",
    "年度營業利益−攤銷−資金成本 >£0",
    "每股盈餘變動 > 0 元／股。",
    "> 0 美元才有首年增益。須滿足 P－Σ（本金 × 年利率）> 0。",
])
def test_a_pure_zero_condition_is_a_sign_boundary(field, text):
    assert rejection({"evidence_ids": [], field: text}, data()) is None


@pytest.mark.parametrize("field", ["profit_flip", "expected"])
@pytest.mark.parametrize("text", [
    "差額 = 0 美元，本次處分不影響獲利。",                 # equality states a fact
    "移轉占比 > 0%，或移轉占比 = 0%",
    "公司處分損益為 0 美元，故不影響獲利。",               # a zero without an operator
    "利差 > 0 個百分點；實際利差為 0 個百分點",
    "差額 > 0 美元時成立，但公司已認列損失 500 萬美元。",   # another amount, unsupported
    "差額 > 0 美元時成立；毛利率將提高 12%。",
    "差額 > 0 美元時成立；毛利率將提高一成。",             # a figure the screen does not read
    "差額 > 0 美元時成立，每店多賣七箱。",
    "差額 > 5 美元時才增利。",                            # a threshold that is not zero
    "占比 < 20%",
    "毛利率變動 > 0.5%",
    "利差 2.1 > 0 個百分點",                              # 2.1 would borrow the unit
    "利差 > 0 個百分點（實際為 2.5）",
    "利差 > 0 個百分點，營業利益為零",
    "毛利率 ≥ 0% 且 ≤ 0%",                               # together: exactly zero
    "毛利率 -> 0%",                                      # an arrow
    "＜營業利益＞ 0 元",                                  # brackets, not operators
])
def test_anything_else_in_the_field_keeps_it_rejected(field, text):
    assert rejection({"evidence_ids": [], field: text}, data()) == BLOCKED


@pytest.mark.parametrize("field", ["mechanism", "baseline", "question", "rival", "metric", "source", "update"])
def test_zero_conditions_outside_condition_fields_still_need_evidence(field):
    assert rejection({"evidence_ids": [], field: "利差 > 0 個百分點"}, data()) == BLOCKED


def test_leading_comparison_in_outcome_fields_is_unchanged():
    # The older rule for the head of expected/alternative, including equality.
    assert rejection({"evidence_ids": [], "alternative": "= 0 天。交易紀錄確認仍未取得控制。"}, data()) is None
    assert rejection({"evidence_ids": [], "profit_flip": "= 0 美元，本次處分不影響獲利。"}, data()) == BLOCKED


def test_disclosed_zero_still_supports_a_zero_statement():
    packet = cited("公司公告處分損益為 0 美元。")
    assert rejection({"evidence_ids": ["E1"], "mechanism": "公司處分損益為 0 美元。"}, packet) is None


# ------------------------------------------------------------- restated amounts


Q10_QUOTE = "for $132.00 per share in cash for a total equity value of approximately $14.6 billion."


@pytest.mark.parametrize("quote,amount,note", [
    (Q10_QUOTE, "146 億美元", True),                      # a bare "$" taken as US dollars: flagged
    ("brand for $700 million at closing", "7 億美元", True),
    ("a $50 million convertible preferred equity investment", "5,000 萬美元", True),
    ("a $50 million convertible preferred equity investment", "0.5 億美元", True),
    ("total equity value of approximately US$14.6 billion.", "146 億美元", False),
    (B, "1 億美元", False),
    (B, "US$100百萬", False),
    (B, "US$1億", False),
    ("trucks and equipment for £120 million", "1.2 億英鎊", False),
    ("an investment of €2 billion", "20 億歐元", False),
    ("The facility totals US$0.5bn.", "5 億美元", False),
    ("The market is worth US$14.6 trillion.", "14.6 兆美元", False),
    ("總對價為 1.2 億美元。", "US$120 million", False),
])
def test_a_plainly_restated_amount_is_supported(quote, amount, note):
    row = {"evidence_ids": ["E1"], "baseline": f"交易對價約 {amount}。"}
    assert rejection(row, cited(quote)) is None
    assert noticed(row, cited(quote)) is note


@pytest.mark.parametrize("quote,amount", [
    ("total equity value of approximately $14.6 million.", "146 億美元"),   # wrong scale
    (Q10_QUOTE, "150 億美元"),                                             # rounded
    (Q10_QUOTE, "146 億歐元"),                                             # another currency
    (Q10_QUOTE, "146 億元"),                                               # 元 is not a dollar
    ("total equity value of approximately C$14.6 billion.", "146 億美元"),
    ("approximately $14.6 billion (all figures in Canadian dollars).", "146 億美元"),
    ("a total of 14.6 billion shares outstanding.", "146 億美元"),          # not money
    ("trucks and equipment for £120 million", "1.2 億美元"),
    (B, "US$100億"),
    (B, "約 1 億"),                                                        # no currency
    (B, "US$1億，另發行1億股"),                                             # another quantity beside it
    (B, "1 億 5000 萬美元"),                                               # not one plain amount
    (B, "US$1億五千萬"),
    (B, "1 億美元以上的 3 億美元"),
])
def test_a_different_amount_or_currency_is_still_rejected(quote, amount):
    row = {"evidence_ids": ["E1"], "baseline": f"交易對價約 {amount}。"}
    assert rejection(row, cited(quote)) == BLOCKED


@pytest.mark.parametrize("quote,card", [
    ("Net loss was US$500 million.", "獲利5億美元"),
    ("Net loss was US$500 million.", "淨損5億美元"),                # even the right direction: not offered
    ("Revenue decreased by US$500 million.", "營收增加5億美元"),
    ("Free cash flow was negative US$500 million.", "自由現金流為5億美元"),
    ("The purchase price is US$500 million.", "虧損5億美元"),
    ("The purchase price is US$500 million.", "營收減少5億美元"),
])
def test_amounts_of_change_or_result_are_not_restated(quote, card):
    assert rejection({"evidence_ids": ["E1"], "mechanism": card}, cited(quote)) == BLOCKED


def test_another_currency_in_sight_blocks_the_usd_assumption():
    row = {"evidence_ids": ["E1"], "baseline": "交易對價約 146 億美元。"}
    packet = data(evidence=[
        dict(id="E1", quote="total equity value of approximately $14.6 billion."),
        dict(id="E2", quote="All amounts are in Canadian dollars unless otherwise noted."),
    ])
    assert rejection(row, packet) == BLOCKED
    assert rejection(row, data("加拿大公司公告。", [dict(id="E1", quote="approximately $14.6 billion.")])) == BLOCKED
    assert rejection(row, cited("approximately $14.6 billion. Shares trade on the TSX.")) == BLOCKED
    assert rejection(row, cited("approximately $14.6 billion at an exchange rate of 1.35.")) == BLOCKED
    # "a $…" is an article, not Australian dollars.
    assert rejection(row, cited("a $14.6 billion transaction")) is None


def test_declared_row_currency_decides_a_bare_dollar():
    row = {"evidence_ids": ["E1"], "baseline": "交易對價約 146 億美元。"}
    usd = cited("approximately $14.6 billion.", currency="USD")
    assert rejection(row, usd) is None and noticed(row, usd)
    cad = cited("approximately $14.6 billion.", currency="CAD")
    assert rejection(row, cad) == BLOCKED
    # Declared metadata only withholds the assumption; it never supports a restatement by itself.
    assert rejection(dict(row, baseline="交易對價約 146 億加元。"), cad) == BLOCKED
    contradicted = cited("approximately $14.6 billion, in Canadian dollars.", currency="USD")
    assert rejection(row, contradicted) == BLOCKED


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


def test_a_table_scale_stated_elsewhere_disqualifies_the_excerpt():
    row = {"evidence_ids": ["E1"], "baseline": "營收 1,234 美元"}
    assert rejection(row, cited("(in millions) Revenue $ 1,234 Cost $ 800")) == BLOCKED
    assert rejection(row, cited("(US$ in millions) Revenue US$1,234")) == BLOCKED


# ------------------------------------------------------------- the amount reader


def read(text, card=False):
    return [(amount, code) for _, _, amount, code in money_units.amounts(money_units._clean(text), card=card)]


@pytest.mark.parametrize("text,expected", [
    ("approximately $14.6 billion.", [(Fraction(14_600_000_000), "$")]),
    ("an upfront payment of US$100 million.", [(Fraction(100_000_000), "USD")]),
    ("for £120 million", [(Fraction(120_000_000), "GBP")]),
    ("A US$2.5-billion project.", [(Fraction(2_500_000_000), "USD")]),
    ("A US$500 million (€460 million) deal.", [(Fraction(500_000_000), "USD")]),
    ("$115 million, made up of a $25 million revolving line of credit and a $90 million term loan.",
     [(Fraction(115_000_000), "$"), (Fraction(25_000_000), "$"), (Fraction(90_000_000), "$")]),
    ("總對價為 1.2 億美元。", [(Fraction(120_000_000), "USD")]),
])
def test_plain_amounts_are_read(text, expected):
    assert read(text) == expected


@pytest.mark.parametrize("text", [
    "Average contract value was $500k.", "Revenue was $14.6M.", "Revenue was €500 Mio.", "US$5 hundred million",
    "€5 thousand million", "Revenue was US$14,6 million.", "Capex of US$3 to US$5 billion.", "US$3, or US$4, billion",
    "A US$3-to-US$5 billion plan.", "between US$3 and US$5 billion", "Revenue was $5½ million.",
    "Revenue was US$14 600 million.", "Net income was (US$500 million).", "市場規模US$1萬億。", "投資US$3億五千萬。",
    "投資 3 億 5000 萬美元。", "投資US$3亿五千万。", "It paid US$5 billion CAD.", "It costs $300 million AU.",
    "Series A$500 million round.", "Circle minted 500 million USDC in March.",
    "The app has 3 million European users.", "In CAD 18 million adults are treated.", "3日元大證券",
])
def test_amounts_that_are_not_plain_or_not_neutral_are_left_alone(text):
    assert read(text) == []


@pytest.mark.parametrize("quote", [
    "Net loss was US$500 million.", "Revenue fell by US$500 million.", "Operating income of US$500 million.",
    "It will invest up to US$500 million.", "The plan costs US$3 to US$500 million.",
])
def test_an_excerpt_about_a_change_a_result_or_a_bound_supports_no_restatement(quote):
    assert rejection({"evidence_ids": ["E1"], "baseline": "金額 5 億美元"}, cited(quote)) == BLOCKED


@pytest.mark.parametrize("text", [
    "同一成 > 0 元", "一年內三成 > 0 元", "第一百 > 0 元", "三年五成 > 0 元",
    "利益 ≥ 0 元且不大於零", "兩者之一倍 > 0 元", "五年二十 > 0 元", "一次性三億 > 0 元", "一年一百萬 > 0 元",
])
@pytest.mark.parametrize("field", ["expected", "profit_flip"])
def test_listed_words_do_not_hide_a_figure(field, text):
    assert rejection({"evidence_ids": ["E1"], field: text}, cited(B)) == BLOCKED


def test_the_shared_number_parser_is_unchanged():
    # The allowances sit beside the parser; they do not alter what it returns.
    assert {u for _, u in quantities("US$100百萬")} == {"us$", "百萬"}
    assert {u for _, u in quantities("for £120 million", basis=True)} == {"£million", "million"}
    assert quantities("毛利率提高一成") == set()
