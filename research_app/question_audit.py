"""Conservative checks for gaps in the observable needed by a question.

These checks identify possible missing steps, not the truth, economic value, or
public availability of an answer. They must never turn a candidate into a reject.
"""
from __future__ import annotations

import re

# Only an explicit uppercase symbolic comparator is considered. Numeric
# thresholds, named metrics and narrative comparisons require human review.
_BOUND_SYMBOL = re.compile(r"^\s*(?:<=|>=|<|>|≤|≥|=|!=)\s*([A-Z][A-Z0-9_]*)\b")


def missing_comparison_operand(row):
    """Flag a symbolic comparison where the lookup does not mention its operand.

    A source may describe the operand without its symbolic name. In that case
    this is a review prompt, not a finding that the information is absent.
    """
    symbols = set()
    for key in ("expected", "alternative"):
        match = _BOUND_SYMBOL.match(row.get(key, ""))
        if match:
            symbols.add(match.group(1))
    source = row.get("source", "")
    return sorted(s for s in symbols if not re.search(r"(?<![A-Za-z0-9_])" + re.escape(s) + r"(?![A-Za-z0-9_])", source))


def comparison_notes(row):
    symbols = missing_comparison_operand(row)
    if not symbols:
        return []
    name = "、".join(symbols)
    return [f"「{row['question']}」的判斷需要 {name}；查核步驟未明示如何取得此變數。請確認來源是否涵蓋該變數，缺資料時暫不判定。"]

# A plan naming a filing does not establish that the filing contains its requested
# client-level numbers, private contracts, or the counterfactual plan. These are
# deliberately high-recall *review* prompts; matches never establish unavailability.
_PUBLIC_RISK = (
    ("客戶及個案明細", re.compile(r"(?:個別|單一|同一|具名|單筆|逐筆|逐客戶|個案|客戶級|客戶層級).{0,24}(?:客戶|訂單|價格|收費|營收|毛利|利潤|費用|成本|計畫|採購|預算)|(?:客戶|門市).{0,12}(?:原定|原有|原先|既定).{0,12}(?:採購|訂單|計畫|預算|上線)")),
    ("未成交情境與內部計畫", re.compile(r"(?:無事件|無交易|無合作|不收購|未收購|未合作|未推出|沒有合作|未發生).{0,24}(?:基準|情境|訂單|營收|費用|成本|計畫|預算)|(?:原定|原先|既定|被取代|替代).{0,15}(?:支出|預算|計畫|採購|上線)")),
    ("專案或合約細項", re.compile(r"(?:單位|單筆|每筆|項目|專案|分項|合約|協議|合作案).{0,16}(?:毛利|利潤|營業利益|收入|營收|成本|費率|對價|收費|佣金|資金|費用)")),
)

PUBLIC_LOOKUP_PROMPT = """
選題要優先使用具名公開來源可能提供、與事件直接相關且可區分主要競爭機制的觀察，說明指標、口徑、時點與來源。先核對目前輸入是否真的包含每個所需變數；只因來源是公告、法說或合約，不代表其公開了個別客戶交易、項目毛利、逐筆成本或未發生情境的計畫。缺項時不要假裝已可計算結果：優先改問能在公開公告、產品資訊、公開紀錄或財報觀察的相關代理指標，說明它無法排除的混淆；若連代理都無法定位，清楚列待核或等待，不用「公開可查」保證。避免把門市上線、客戶存在、服務發布等本身當成足以證明營收增量或利潤的答案。來源仍必須實際核對才能確認可取得。"""


def public_lookup_review(row):
    """Identify possible data-access gaps without claiming that data is private.

    A literal evidence citation can establish an event but not, by itself, the
    availability of an entire proposed future lookup. Real retrieval is outside
    this rule's scope. Its status remains unverified even when an issuer filing or
    a currently visible event quote is present; nor does a risk prohibit a lookup.
    """
    text = " ".join(str(row.get(k) or "") for k in ("question", "scope", "metric", "source", "baseline"))
    risks = [name for name, pattern in _PUBLIC_RISK if pattern.search(text)]
    return {"status": "unverified", "risks": risks,
            "notice": "查核來源及所需指標是否公開尚未核實；事件引文本身不代表已披露查核所需數據。"}
