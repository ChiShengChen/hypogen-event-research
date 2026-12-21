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
選題要優先使用具名公開來源可能提供、與事件直接相關且可區分主要競爭機制的觀察，說明指標、口徑、時點與來源。先核對目前輸入是否真的包含每個所需變數；只因來源是公告、法說或合約，不代表其公開了個別客戶交易、項目毛利、逐筆成本或未發生情境的計畫。缺項時不要假裝已可計算結果：優先改問能在公開公告、產品資訊、公開紀錄或財報觀察的相關代理指標，說明它無法排除的混淆；若連代理都無法定位，清楚列待核或等待，不用「公開可查」保證。避免把門市上線、客戶存在、服務發布等本身當成足以證明營收增量或利潤的答案。主問及兩種觀察結果要和預定查核所能提供的資料對齊：若查核只能取得日期或活動量，不能同時要求算出未揭露的成本、貢獻或回本；先問可觀察且有助區分機制的指標，成本或利潤的條件門檻保留為後續待查，不得把代理值當作已完成的財務驗證。若連能區分解釋的指標都無法定位，明確保留缺口，不以事件是否發生冒充財務結論。來源仍必須實際核對才能確認可取得。"""


CHECK_DESIGN_PROMPT = """
查核設計要同時可查又有鑑別力。主問必須仍是營運或財務判斷，例如需求是否淨增、供給何時實際增加、成本能否回收；不要把主問寫成只查某個日期、數量或條款是否存在，那是 metric 與 source 的工作。所選觀察須出自具名且通常會公開的紀錄，例如申報文件的固定附註或欄位、主管機關的核准文件或標籤、公開招標與授標紀錄、公司公開的價目或條款、交易完成公告，而且在兩種解釋下會得到不同結果。只能確認事件是否發生、完成日、經過日數、設計產能或品項數量的指標，不足以單獨回答營收、需求或利潤的主問；可把它當第一步，再搭配一項能區分新增與替代、續約或移轉的公開觀察，例如前後期文件對照、新舊合計、新增扣除退出。metric 可列至多三項需要一起比較的觀察，scope 與 period 要對齊。若公開紀錄通常只揭露其中一部分，在 source 寫明缺哪一項，以及缺了之後哪個判斷無法下。"""

# An observable that only records that the event happened, when, or how many
# items it covers. It can be looked up, but by itself it does not answer a
# question about revenue, demand or profit. Lexical review cue only.
_OCCURRENCE_ONLY = re.compile(
    r"日數|天數|生效日|完成日|交割日|上線日|啟用日|開業日|是否(?:已)?(?:完成|生效|上線|交割|取得|簽署|開始)"
    r"|設計產能|型號數|課程數|語言組合數|品項數|門市數|據點數|場站數"
)
_COMPARISON_DESIGN = re.compile(
    r"前後|新舊|合計|扣除|對照|可比|同批|同一(?:批|群|客群|地區|期間)|未導入|未受影響|淨新增|淨增|較(?:上年|去年|前期|公告前)"
)


def thin_observable(row):
    """True when the lookup records only occurrence, timing or item counts.

    The cue fires only if the metric and scope name no comparison (before/after,
    old plus new, net of retirements, a comparable group). It cannot tell whether
    a richer public observation exists, and a match is not a finding that the
    check is useless: a date can be the deciding fact for a timing question.
    """
    metric = str(row.get("metric") or "")
    design = metric + " " + str(row.get("scope") or "")
    return bool(_OCCURRENCE_ONLY.search(metric) and not _COMPARISON_DESIGN.search(design))


def thin_observable_notes(row):
    if not thin_observable(row):
        return []
    return [f"「{row.get('question', '此問題')}」的查核指標只確認事件是否發生、時點或數量，"
            "單憑它無法判斷營收、需求或利潤的變化；請搭配能區分新增與替代的公開觀察。"
            "字面檢查可能誤判，不能據此認定查核無用。"]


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

# Detect a missing *description* of a major ingredient needed by the literal
# main question. This is not a source-availability or semantic-completeness
# verifier. Narrow category patterns intentionally leave many questions unknown.
_LOOKUP_COMPONENTS = (
    ('成本或費用', re.compile(r'成本|開辦費|營業費用|營運費用|投入費用|重組費用|costs?|expenses?|opex', re.I)),
    ('利潤或貢獻', re.compile(r'毛利|利潤|營業利益|貢獻(?:須|需|要|多高|利潤|金額|額)|單位貢獻|稅前獲利|gross\s+profit|operating\s+income|contribution\s+(?:margin|profit)', re.I)),
    ('價格或收費', re.compile(r'售價|單價|報價|價差|運費|價格|收費|費率|price|fee|shipping', re.I)),
    ('營收或收入', re.compile(r'營收|營業收入|營業額|合作收入|銷售收入|銷售額|revenue|sales\s+(?:income|amount)', re.I)),
)
_UNAVAILABLE_PHRASES = re.compile(
    r"未披露|未揭露|未公開|不公開|不可得|不能取得|無法取得|無資料|缺少|缺乏|若缺|如果缺|沒有披露",
    re.I,
)


def missing_lookup_components(row):
    """Find components named in the question but not in its lookup description.

    Negative/missing-data wording does not count as an acquisition plan. A
    detected mention merely suppresses a warning; it never verifies the source,
    actual availability, comparable scope, period or computation. Conversely,
    absence may reflect synonyms or an implicit method and is not proof the
    information is unavailable. Use only as a low-confidence ranking signal.
    """
    question = str(row.get('question') or '')
    source = str(row.get('source') or '')
    # Strip clauses that merely acknowledge non-disclosure, without erasing a
    # separate positive source phrase after a full stop or semicolon.
    described = ' '.join(clause for clause in re.split(r'[，,。；;！？!?]', source)
                         if not _UNAVAILABLE_PHRASES.search(clause))
    return [name for name, pattern in _LOOKUP_COMPONENTS
            if pattern.search(question) and not pattern.search(described)]


def lookup_component_notes(row):
    missing = missing_lookup_components(row)
    if not missing:
        return []
    return [f"「{row.get('question', '此問題')}」涉及{'、'.join(missing)}，查核步驟未明示如何取得；"
            "先補具名來源、口徑及時間。字面檢查可能漏掉同義表達，不能據此判定資料不存在。"]
