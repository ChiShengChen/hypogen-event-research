"""An occurrence-only lookup is a review cue and a last tie-break, never a rejection."""
import json
from pathlib import Path

import pytest

from research_app import auto_questions as aq
from research_app.auto_select import select
from research_app.question_audit import CHECK_DESIGN_PROMPT, thin_observable, thin_observable_notes

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("metric", [
    "公告後一年內可合併 FBM 損益的日數，以控制權取得日及一年期末計算",
    "2026-05-06 減去本案首批服務實際接管日的日數",
    "新增相容的既有設備型號數（個）",
    "計畫完成後的設計產能（噸／年）",
    "交易是否已完成交割",
])
def test_occurrence_timing_or_count_only_is_flagged(metric):
    row = {"question": "首年營收是否增加？", "metric": metric, "scope": "本次交易"}
    assert thin_observable(row)
    assert len(thin_observable_notes(row)) == 1


@pytest.mark.parametrize("metric,scope", [
    ("同產品新線設計產能扣除配套退出產能後的淨變動", "北美新舊產線"),
    ("導入與未導入門市的終端銷量前後變化", "同一零售商"),
    ("同批客戶新舊合約合計金額", "收購前既有客戶"),
    ("公告後完整財季售出雙數的年增率", "全通路"),
    ("交割日的日數", "與可比交易對照"),
])
def test_comparison_design_or_outcome_metric_is_not_flagged(metric, scope):
    row = {"question": "首年營收是否增加？", "metric": metric, "scope": scope}
    assert not thin_observable(row)
    assert thin_observable_notes(row) == []


def test_saved_cards_the_judges_called_uninformative_are_flagged():
    flagged = {}
    for case in ("Q01", "Q11", "Q12"):
        record = json.loads((ROOT / f"research/hypogen2/goal_three_arm/{case}_new.json").read_text(encoding="utf-8"))
        flagged[case] = thin_observable(record["compiled"]["selected"][0])
    assert flagged == {"Q01": True, "Q11": True, "Q12": True}


def _row(question, metric, **extra):
    base = dict(stance="觀察", axis="timing", driver=question, metric=metric, scope="本案", period="公告後一年",
                source="Form 10-Q 附註", baseline="無事件基準", question=question,
                counter_question="反問：" + question, mechanism="機制：" + question, rival="競爭解釋：" + question,
                expected="上升", alternative="下降", update="上修", alternative_update="下修",
                profit_flip="差額為正才增利", action="ask", evidence_ids=[], proxy=True, effort="low", impact="high")
    return dict(base, **extra)


def test_thin_observable_only_breaks_ties_and_never_rejects():
    thin = _row("A 交割是否完成並帶動營收？", "交割日至期末的日數", axis="timing")
    rich = _row("B 同批客戶合約金額是否增加？", "同批客戶新舊合約合計金額", axis="volume")
    result = select([thin, rich], 1)
    assert [r["question"] for r in result["selected"]] == [rich["question"]]
    assert result["rejected"][0]["reason"] in ("同分超出顯示上限", "超出顯示上限")
    alone = select([thin], 1)
    assert len(alone["selected"]) == 1 and "只確認事件發生" in alone["selected"][0]["rationale"]
    # A higher score still wins over the tie-break.
    strong_thin = dict(thin, effort="low", impact="high")
    weak_rich = dict(rich, impact="low")
    assert select([strong_thin, weak_rich], 1)["selected"][0]["question"] == thin["question"]


def test_check_design_guidance_is_part_of_the_generation_prompt():
    assert CHECK_DESIGN_PROMPT.strip() in aq.PROMPT
    assert "主問必須仍是營運或財務判斷" in aq.PROMPT
