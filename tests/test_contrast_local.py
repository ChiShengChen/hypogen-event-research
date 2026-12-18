"""Check signed, local-only proposals on single-factor and ambiguous questions."""

import pytest

from research.hypogen2.p2.design import LABELS, UNITS
from research_app.contrast_local import propose
from research_app.forecast_translation import question_card

FIELDS = {
    "metric",
    "unit",
    "baseline",
    "upper_mechanism",
    "upper_reason",
    "lower_mechanism",
    "lower_reason",
    "source",
    "assumption",
    "confounder",
}


@pytest.mark.parametrize(
    ("family", "code", "metric"),
    [
        ("S", "Q", "銷量貢獻"),
        ("S", "P", "淨售價與組合貢獻"),
        ("S", "C", "零件單位成本貢獻"),
        ("S", "D", "跨期驗收對營業利益"),
        ("S", "F", "固定費用及研發貢獻"),
        ("A", "Q", "客運量貢獻"),
        ("A", "P", "客運單位收益貢獻"),
        ("A", "C", "燃油費用貢獻"),
        ("A", "D", "非客運收入貢獻"),
        ("A", "F", "非燃油營業費用貢獻"),
    ],
)
def test_stated_observable_wins_over_incidental_drivers(family, code, metric):
    # Only the names and units of the observables are needed, never outcomes.
    label = LABELS[family][code]
    card = question_card(
        "selected",
        {
            "question": label
            + "：這項影響足以抵銷非燃油費用、跨期驗收和單位成本的變動嗎？",
            "mechanism": "供應商轉單及售價變化可能改變毛利率。",
        },
    )
    result = propose({**card, "unit": UNITS[family]})
    assert result["metric"].startswith(metric)
    assert result["unit"] == UNITS[family]
    assert set(result) == FIELDS
    assert all(
        isinstance(s, str) and 0 < len(s.strip()) <= 320 for s in result.values()
    )
    assert "上年同期" in result["baseline"]
    assert result["upper_mechanism"] != result["lower_mechanism"]
    assert result["upper_reason"] != result["lower_reason"]
    assert not any(c.isdigit() for s in result.values() for c in s)


@pytest.mark.parametrize(
    ("question", "metric", "unit"),
    [
        ("第二來源獲得原供應商的轉單嗎？", "研究標的在同一買方", "百分點"),
        ("通路庫存及毛利率會怎麼變化？", "通路淨補庫量", "件"),
        ("公司的毛利率有沒有改善？", "毛利率年差", "百分點"),
        ("合併毛利", "毛利年差", "USD"),
        ("營業費用節省了多少？", "營業費用節省額", "USD"),
        ("NON-FUEL operating expenses", "非燃油營業費用", "USD"),
        ("每 ＲＰＭ 收入是否下滑？", "客運單位收益", "USD"),
        ("銷量剔除跨季後增加了嗎？", "銷量貢獻", "USD"),
        ("price mix contribution", "淨售價與組合", "USD"),
    ],
)
def test_specific_metric_overrides_mechanism_and_preserves_dimensions(
    question, metric, unit
):
    card = {
        "question": question,
        "mechanism": "檢查零件成本。",
        "driver": "volume",
        "currency": "USD",
    }
    result = propose(card)
    assert result["metric"].startswith(metric)
    assert result["unit"] == unit


def test_expenses_enter_as_savings_and_volume_takes_base_weight():
    fuel = propose({"question": "燃油費用"})
    assert "上年同期燃油費用 − 本期燃油費用" in fuel["metric"]
    assert "支出減少" in fuel["upper_reason"]
    assert "支出增加" in fuel["lower_reason"]
    rpm = propose({"question": "收益旅客英里"})
    assert "× 上年同期" in rpm["metric"]
    assert "本期收益旅客英里 ×" in propose({"question": "客運單位收益"})["metric"]


def test_fallback_and_repeated_calls_are_independent():
    card = {
        "question": "這項改變有多大？",
        "mechanism": "收入隨實收單價變化。",
        "driver": "cost",
    }
    a = propose(card)
    assert "淨售價" in a["metric"]
    a["metric"] = "edited"
    assert a != propose(card)
    assert "營業費用" in propose({**card, "mechanism": None})["metric"]
    assert "metric" not in card


@pytest.mark.parametrize(
    "card",
    [
        {},
        {"question": "", "driver": "volume"},
        {
            "question": "是否應該關注？",
            "mechanism": "需要進一步說明",
            "driver": "other",
        },
        {"question": "氣溫會上升嗎？", "mechanism": "夏季陽光較強"},
    ],
)
def test_unidentified_driver_abstains(card):
    assert propose(card) is None
