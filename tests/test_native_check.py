"""The advisory checker behind the native-first run."""
import json
from pathlib import Path

import pytest

from research_app import native_check as nc

ROOT = Path(__file__).resolve().parents[1]
PACKET = {"event_text": "Acme Reports Third Quarter Results", "evidence": [
    {"id": "E1", "quote": "Revenue was $1,250.4 million, compared with $1,100.2 million in the prior year."},
    {"id": "E2", "quote": "Gross margin was 41.2% versus 39.7%. Net loss was $0.45 per share. Debt was $2.1 billion."}]}


def found(text, field="mechanism"):
    return [(f["kind"], f["text"]) for f in nc.check({field: text}, PACKET)]


@pytest.mark.parametrize("text", [
    "營收 12.504 億美元（E1）", "營收約 12.5 億美元", "營收 1,250.4 百萬美元", "負債 21 億美元", "負債 US$2.1bn",
    "毛利率 41.2%", "每股虧損 0.45 美元", "2026 年第三季起 12 個月內", "查 10-K、8-K 與 20-F", "分四季觀察 3 項指標",
    "詳見 https://example.com/2026/11/5%20million", "原文 \"Revenue was $1,250.4 million, compared with\"",
])
def test_supported_or_non_financial_text_gives_no_finding(text):
    assert found(text) == []


@pytest.mark.parametrize("text,kind", [
    ("毛利率 42.1%", "figure"), ("營收年增 15%", "figure"), ("營收 125 億美元", "figure"), ("負債 2.1 百萬美元", "figure"),
    ("營收年增 13.7%", "derived"), ("毛利率提高 1.5 個百分點", "derived"), ("毛利率提高 150 個基點", "derived"),
    ("營收增加 1.502 億美元", "derived"), ("負債為營收 1.7 倍", "derived"), ("見 E3", "citation"),
    ("公司稱「Revenue grew strongly in every region」", "quotation"),
])
def test_unsupported_items_are_listed(text, kind):
    assert [k for k, _ in found(text)] == [kind]


@pytest.mark.parametrize("quote", ["第三季 10-Q（千美元）：應收帳款淨額 9,467 對 4,796", "(In thousands) Accounts receivable 9,467 4,796", "單位：千元 應收帳款 9,467"])
def test_numbers_under_a_table_heading_carry_its_scale(quote):
    packet = {"evidence": [{"id": "E1", "quote": quote}]}
    assert nc.check({"check": "應收帳款 946.7 萬美元"}, packet) == []
    assert [f["kind"] for f in nc.check({"check": "應收帳款 9,467 萬美元"}, packet)] == ["figure"]


ELSEWHERE = {"evidence": [{"id": "E1", "quote": "營業淨流出 1,585.0 對 1,766.5 億元；存貨 8,338,045（2025 年底 3,350,889）。2020年營業利益736百万円。"
                                                "採購義務 840,406 千美元：1 年內 151,602、1–3 年 578,285。借款 3 兆 8,670 億韓元。"}]}


@pytest.mark.parametrize("text", ["流出 1,585 億元", "存貨 834 萬美元", "營業利益 7.36 億日圓", "1 年內 1.516 億美元", "借款 38,670 億韓元", "借款 3 兆 8,670 億韓元"])
def test_a_figure_is_found_when_its_unit_is_printed_elsewhere_or_in_another_script(text):
    assert nc.check({"check": text}, ELSEWHERE) == []


@pytest.mark.parametrize("text", ["流出 1,585 萬元", "存貨 834 億美元", "營業利益 736 億日圓", "1 年內 1.516 萬美元", "借款 8,670 億韓元", "借款 3 兆韓元"])
def test_the_same_digits_in_the_wrong_unit_or_half_of_a_number_are_listed(text):
    assert len(nc.check({"check": text}, ELSEWHERE)) == 1


def test_findings_become_instructions_and_nothing_is_edited():
    card = {"mechanism": "毛利率 42.1%", "check": "見 E9"}
    before = dict(card)
    lines = nc.report(nc.check(card, PACKET))
    assert card == before and len(lines) == 2
    assert lines[0].startswith("[mechanism]") and "42.1%" in lines[0] and "E9" in lines[1]


def test_saved_native_cards_give_only_two_findings():
    total = []
    for p in sorted((ROOT / "research/hypogen2").rglob("*_native.json")):
        if p.parent.name not in ("claude_three_arm", "fresh_event_followup", "goal_fresh_blind", "goal_budgeted_blind", "goal_three_arm"):
            continue
        r = json.loads(p.read_text(encoding="utf-8"))
        if "card" in r and "packet" in r:
            total += [(p.stem, f["text"]) for f in nc.check(r["card"], r["packet"])]
    assert total == [("C12_native", "123 美元"), ("C12_native", "25%")]


def test_a_derived_change_names_the_same_excerpt_first_and_its_direction():
    line = nc.report(nc.check({"mechanism": "營收減少 13.7%"}, PACKET))[0]
    assert "（E1）" in line and "由 $1100.2 million" in line and "即增加" in line


def test_midpoint_of_a_range_is_a_calculation():
    packet = {"evidence": [{"id": "E1", "quote": "Outlook: $44.0 million to $52.0 million in Q4 2026"}]}
    assert nc.check({"expected": "中點 4,800 萬美元"}, packet)[0]["kind"] == "derived"


def test_a_loss_in_brackets_keeps_its_scale():
    packet = {"evidence": [{"id": "E1", "quote": "Other income and expense outlook, net: ($27) million"}]}
    assert nc.check({"check": "業外 2,700 萬美元"}, packet) == []
    assert [f["kind"] for f in nc.check({"check": "業外 27 美元"}, packet)] == ["figure"]
