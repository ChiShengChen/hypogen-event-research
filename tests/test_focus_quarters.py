"""Synthetic cases for the offline calendar-quarter rewrite."""

from copy import deepcopy

import pytest

from research.hypogen2.focus.quarters import rewrite

CONTEXT = {"issuer": "甲", "period": "2025年第一季", "event": "來客數年增，收入季減。"}


def test_only_two_fields_are_edited_once_per_occurrence():
    proposal = {
        "metric": "2025Q1按店別彙總，2025Q1逐日比較，2025Q1同店收入",
        "baseline": "2025Q1入廠至2025Q1改制起",
        "clue": "2025Q1",
        "alternative_metric": "2024Q1",
        "source": "2024Q4",
    }
    saved = deepcopy((CONTEXT, proposal))
    result, edits = rewrite(CONTEXT, proposal)
    assert (CONTEXT, proposal) == saved
    assert result is not proposal
    assert result == proposal | {
        "metric": "2025年第一季按店別彙總，2025年第一季逐日比較，2025年第一季同店收入",
        "baseline": "2025年第一季入廠至2025年第一季改制起",
    }
    assert edits == [
        {"field": field, "kind": "period", "before": "2025Q1", "after": "2025年第一季"}
        for field in ["metric"] * 3 + ["baseline"] * 2
    ]
    assert rewrite(CONTEXT, result) == (result, [])


def test_only_exact_offsets_including_year_rollover():
    proposal = {"baseline": "2025年1季對2024Q4、2024年第一季、2023Q1、2024Q2、2025Q2"}
    result, edits = rewrite(CONTEXT | {"period": "2025Q1"}, proposal)
    assert result == {"baseline": "2025Q1對上季、去年同季、2023Q1、2024Q2、2025Q2"}
    assert [e["before"] for e in edits] == ["2025年1季", "2024Q4", "2024年第一季"]
    assert [e["after"] for e in edits] == ["2025Q1", "上季", "去年同季"]


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        ("較去年同期成長", "去年同季與2026Q2"),
        ("訂單年減", "去年同季與2026Q2"),
        ("去年同季已停產", "去年同季與2026Q2"),
        ("與上季持平", "2025Q3與上季"),
        ("出貨季增", "2025Q3與上季"),
        ("較前一季略低", "2025Q3與上季"),
        ("YoY 持平，QoQ 下滑", "去年同季與上季"),
        ("本季減少，今年增加", "2025Q3與2026Q2"),
        ("去年及同期數字不齊", "2025Q3與2026Q2"),
        ("各店採相同比例，上上季曾調整", "2025Q3與2026Q2"),
        ("無去年同期資料，不與上季比較", "2025Q3與2026Q2"),
        ("未提供年增率。是否季減？", "2025Q3與2026Q2"),
        ("", "2025Q3與2026Q2"),
        (None, "2025Q3與2026Q2"),
    ],
)
def test_relative_labels_need_independent_event_evidence(event, expected):
    context = {"issuer": "去年同期", "period": "2026年3季", "event": event}
    proposal = {"metric": "年增、季減", "baseline": "2025Q3與2026Q2"}
    result, _ = rewrite(context, proposal)
    assert result == proposal | {"baseline": expected}


@pytest.mark.parametrize(
    "period",
    [
        None,
        2025,
        "",
        "2025",
        "2025年初",
        "2025年上半年",
        "民國114年第一季",
        "FY2025Q1",
        "2025Q1起",
        "2025Q1-2025Q2",
        "2025Q1 ",
        "2025Q10",
        "2025年一至三季",
        "2025Q5",
        "2025Q1.1",
    ],
)
def test_only_a_whole_calendar_quarter_is_an_anchor(period):
    proposal = {"metric": "2025Q1逐日計", "baseline": "2024Q1與2024Q4"}
    result, edits = rewrite(CONTEXT | {"period": period}, proposal)
    assert result == proposal and result is not proposal and not edits


@pytest.mark.parametrize(
    "value",
    [
        "2025Q1.5",
        ".2025Q1",
        "2025Q1，000",
        "1,2025Q1",
        "2025Q1％",
        "2025Q1 %",
        "2025Q1個百分點",
        "百分之2025Q1",
        "2025Q1萬元",
        "2025Q1 美元",
        "$ 2025Q1",
        "2025Q1元",
        "12025Q1",
        "2025Q10",
        "2025Q1２",
        "2025Q1二",
        "2025Q1-2",
        "2025Q1A",
        "A2025Q1",
        "Ｂ 2025Q1",
        "2025Q1_1",
        "型號為2025Q1",
        "代號：2025Q1",
        "SKU：2025Q1",
        "ID:2025Q1",
        "FY: 2025Q1",
        "2025Q1型",
        "2025Q1系列",
        "民國2025Q1",
        "財年2025Q1",
        "FY2025Q1",
        "2024Q4.5",
        "2024Q1%",
        "2024年第一季萬",
        "2025Q1/2",
    ],
)
def test_no_partial_quantity_or_identifier(value):
    proposal = {"metric": value, "baseline": value}
    assert rewrite(CONTEXT, proposal) == (proposal, [])


def test_ambiguous_occurrence_does_not_block_a_separate_clear_date():
    proposal = {"metric": "2025Q1.5，2025Q1按日計", "baseline": None}
    result, edits = rewrite(CONTEXT, proposal)
    assert result == {"metric": "2025Q1.5，2025年第一季按日計", "baseline": None}
    assert len(edits) == 1


def test_comma_between_dates_is_not_a_grouped_number():
    proposal = {"metric": "2025Q1, 2024Q1，2024Q4"}
    result, edits = rewrite(CONTEXT, proposal)
    assert result == {"metric": "2025年第一季, 去年同季，上季"}
    assert len(edits) == 3
