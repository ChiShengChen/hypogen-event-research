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
    " 同一公司、同一時間若沒有發生事件的結果不可直接觀察；若問題需要該值，"
    "不要寫成查詢即可取得的真實數字，而應說明可比對照、估算假設及無法識別時的結論。"
)

_DISPLACEMENT = re.compile(
    r"轉單|轉移|移轉|改道|挪移|挪用|蠶食|替代|取代|排擠|分流|"
    r"cannibali[sz]|displac|substitut|switch(?:ing)?|divert",
    re.IGNORECASE,
)


# Narrowly recognize explicit demands for an unrealized event outcome in the
# question. We do not look at the baseline or mechanism: an explicit scenario
# assumption in those fields is useful and need not itself generate a warning.
_NO_EVENT_QUESTION = re.compile(
    r"(?:若無|若沒有|若未|沒有|無|若不|(?:不|未)(?=合作|交易|事件|併購|收購|合資|措施|活動|新方案|推出))"
    r"[^。；;！？!?]{0,22}(?:合作|交易|事件|併購|收購|合資|措施|活動|新方案|推出|事件)"
    r"[^。；;！？!?]{0,40}(?:原本|本來|原先|原定|會|將|多少|幾|數量|金額|營收|訂單|利潤|天數|店日|銷量)|"
    r"(?:原本|本來|原先|原定)(?:就|也|已)?(?:會|將)[^。；;！？!?]{0,25}(?:多少|幾|數量|金額|營收|訂單|利潤|天數|店日|銷量)",
    re.I,
)

def notes(row):
    """Flag possible counterfactual gaps as review leads, without rejecting.

    For displacement, only the explicitly supplied rival or substitution axis triggers a note.
    This avoids interpreting the generic phrase '競爭解釋' as a displacement.
    A matching source description is not evidence that a counterfactual or
    public data exists, and absence of a match is not evidence of no risk.
    """
    question = row.get("question", "此問題")
    result = []
    if row.get("axis") == "substitution" or _DISPLACEMENT.search(row.get("rival", "")):
        result.append(
            f"「{question}」須區分整體新增與既有活動轉移：新渠道或產品增加本身仍可能只是替代。"
            "查同一群體與期間的新舊活動合計，並尋找可比的未受事件影響基準；"
            "若資料未公開或基準不可信，兩種解釋仍可能同時成立，前後差異不能直接視為因果效果。"
        )
    if _NO_EVENT_QUESTION.search(question):
        result.append(
            f"「{question}」要求同一對象未發生事件的結果；該結果無法直接觀察。"
            "可先查實際公開紀錄，尋找可比的未受影響對照或已披露的事前計畫，"
            "並說明對照可比性、事前計畫未必實現等假設；沒有可信對照時應保留未知。"
        )
    return result
