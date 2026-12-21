"""Counterfactual checks for displacement and substitution mechanisms.

A positive count in a new product/channel can also arise when existing activity
moves. Neither this heuristic nor the recommended comparison establishes causality;
it only makes a potentially missing observation visible to the researcher.
"""
from __future__ import annotations

import re

GUIDANCE = (
    " 若新渠道、新產品或新客戶可能取代原有業務，區分新項目增加與公司整體淨新增："
    "提出同一群體、期間、口徑的新舊總量及可比未受事件影響的基準，"
    "並寫出來源未公開、同一觀察兼容兩種解釋時如何暫停因果判斷。"
    "不能把新增渠道的正值或事前事後差額直接說成事件造成的增量。"
)

_DISPLACEMENT = re.compile(
    r"轉單|轉移|移轉|改道|挪移|挪用|蠶食|替代|取代|排擠|分流|"
    r"cannibali[sz]|displac|substitut|switch(?:ing)?|divert",
    re.IGNORECASE,
)


def notes(row):
    """Flag a stated displacement rival as a review lead, without rejecting.

    Only the explicitly supplied rival or substitution axis triggers a note.
    This avoids interpreting the generic phrase '競爭解釋' as a displacement.
    A matching source description is not evidence that a counterfactual or
    public data exists, and absence of a match is not evidence of no risk.
    """
    if row.get("axis") != "substitution" and not _DISPLACEMENT.search(row.get("rival", "")):
        return []
    question = row.get("question", "此問題")
    return [
        f"「{question}」須區分整體新增與既有活動轉移：新渠道或產品增加本身仍可能只是替代。"
        "查同一群體與期間的新舊活動合計，並尋找可比的未受事件影響基準；"
        "若資料未公開或基準不可信，兩種解釋仍可能同時成立，前後差異不能直接視為因果效果。"
    ]
