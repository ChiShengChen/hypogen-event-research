"""Surface monetization assumptions without inferring a company's actual model.

This is a narrow textual review heuristic, not factual verification. A word
match, even in a cited quote, cannot establish the payer, contract, scope,
price or causal relationship. Preserve candidates and mark claims as conditional.
"""
import re

GUIDANCE = """
不能把產品發布、合作、導流、使用增加或免費服務直接當成有新收費、提價、交易佣金或營收分成。先辨識誰提供服務、誰付給誰、付費的條件、口徑及期間；只有可見原文確實明示時才能當作已披露事實。未明示時，即使這種獲利模式合理，也以「若確實向某方收費／若合約確有分成」列為待核的條件假設，不可當成已知機制。若公告寫免費，仍須區分哪一方免費、是否另有第三方付款；缺乏證據時不能自行斷言任何一方付費或都不付費。優先查原文、公開價格與合約披露；若查不到，保留未知，改用不依賴該收費假設的可觀察問題。"""

# Deliberately limited phrase recognition. These patterns are not an exhaustive
# ontology and do not establish whether a statement is factual or hypothetical.
_NEGATED = re.compile(
    r"(?:不再|並不|不|未|免|無須|无需)(?:向|對)?[^。；;，,]{0,12}?(?:收取|收費|付費|支付)(?:費用|款項|手續費)?|免費|no\s+(?:charge|fee)|free\s+of\s+charge",
    re.I,
)
_PATTERNS = (
    ("直接收費或付款", re.compile(r"收費|收取(?:.{0,8})(?:費用|款項|佣金|手續費|服務費)|付費|支付(?:.{0,8})(?:費用|款項|佣金|手續費|服務費)|(?:charge|pay(?:s|ing|ment)?)(?:\s+\w+){0,3}\s+(?:fee|charge|subscription)", re.I)),
    ("加價或提高價格", re.compile(r"加價|漲價|提價|調漲|提高(?:.{0,6})(?:價格|價錢|售價|票價|費率)|(?:價格|售價|票價|單價|費率)(?:.{0,4})(?:提高|上漲|上升|增加)|rais(?:e|es|ing)\s+(?:its\s+)?prices?", re.I)),
    ("佣金或營收分成", re.compile(r"抽成|佣金|手續費|分潤|營收分成|收入分成|交易費率|revenue\s+shar(?:e|ing)|commission|transaction\s+fee", re.I)),
    ("訂閱或持續性收費", re.compile(r"訂閱費|訂閱收入|訂閱收費|月費|年費|續訂收入|subscription\s+(?:fee|revenue)|recurring\s+(?:fee|revenue)", re.I)),
)
_FIELDS = ("question", "counter_question", "baseline", "driver", "metric", "mechanism", "rival", "expected", "alternative", "update", "alternative_update", "profit_flip")
_FREE_QUOTE = re.compile(r"(?<![不非])免費|不(?:向.{0,12})?收費|免(?:收|除)費用|free\s+of\s+charge|no\s+(?:charge|fee)", re.I)


def review(row, data):
    """Mark monetization language as conditional; never make an evidence verdict.

    Only selected/cited evidence excerpts are considered for an additional
    'free' caveat. Event text, unselected documents and model hypotheses are not
    evidence. A literal free mention may refer to a different payer or period.
    """
    candidate = " ".join(row.get(k, "") for k in _FIELDS if isinstance(row.get(k), str))
    candidate = _NEGATED.sub(" ", candidate)
    labels = [name for name, pattern in _PATTERNS if pattern.search(candidate)]
    if not labels:
        return None
    cited = set(row.get("evidence_ids", []))
    sources = [r for r in data.get("evidence", [])
               if r.get("id") in cited and r.get("synthetic") is not True
               and r.get("kind", "disclosure") == "disclosure"]
    quotes = [r.get("quote", "") for r in sources]
    free_mentioned = any(_FREE_QUOTE.search(q) for q in quotes if isinstance(q, str))
    leads = []
    for record in sources:
        quote = record.get("quote", "")
        if not isinstance(quote, str):
            continue
        cleaned = _NEGATED.sub(" ", quote)
        for label, pattern in _PATTERNS:
            if label not in labels:
                continue
            if match := pattern.search(cleaned):
                # The quoted literal must occur in the original, not merely be
                # created by blanking a negated span; it is not entailment.
                literal = match.group(0)
                if literal not in quote:
                    continue
                leads.append({"evidence_id": record["id"], "topic": label,
                              "literal": literal})
                if len(leads) == 6:
                    break
        if len(leads) == 6:
            break
    notice = ("下列可能的獲利路徑屬待核條件，不代表已確認實際收費、付款方或價格："
              + "、".join(labels) + "。請核對誰付給誰、適用條款及期間；資料不足時保留未知。")
    if leads:
        notice += "所引用的文字中出現相關詞句，僅作檢查線索，不能單憑字面認定付費方、服務及期間相符。"
    if free_mentioned:
        notice += "引用文字提及免費或不收費；須確認免費對象、服務範圍及期間，不能推斷其他方必然付費。"
    return {"status": "conditional", "topics": labels, "notice": notice,
            "cited_text_mentions_free": free_mentioned, "cited_literal_leads": leads}
