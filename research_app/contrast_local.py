"""Local P3 proposals for one signed comparison. No current or historical outcomes.

These are conditional drafts. A source is a place to check, not an assertion of
availability. Computed contrasts need *all* their inputs on the stated basis.
"""

import re
from unicodedata import normalize

_MONEY = "報表原幣元"
_YEAR = "上年同期，同一範圍及會計口徑，金額採相同報表幣別。"


def _pair(
    metric,
    upper,
    upper_reason,
    lower,
    lower_reason,
    source,
    assumption,
    confounder,
    *,
    unit=_MONEY,
    baseline=_YEAR,
):
    return {
        "metric": metric,
        "unit": unit,
        "baseline": baseline,
        "upper_mechanism": upper,
        "upper_reason": upper_reason,
        "lower_mechanism": lower,
        "lower_reason": lower_reason,
        "source": source,
        "assumption": assumption,
        "confounder": confounder,
    }


# For volume, hold the old unit contribution fixed. Price and unit cost
# receive their interactions with volume. Cost savings enter positively.
_PAIRS = {
    "price": _pair(
        "淨售價與組合貢獻＝本期認列量 ×（本期平均淨售價 − 上年同期平均淨售價）",
        "客戶升級或續約提價主導",
        "高價品占比或續約單價提升，足以讓平均實收單價高於基期。",
        "客戶轉買低階品或大單折讓主導",
        "簡配與折讓的影響超過升級收益，平均實收單價低於基期。",
        "查兩期產品別淨營收與認列量，兩者相除得平均淨售價。只有牌價時保留缺口。",
        "銷售單位可比，認列量為正，兩期均已扣除退貨與折讓。",
        "組合與單品價格可能反向變動，淨效果無法分離各自貢獻。",
    ),
    "volume": _pair(
        "銷量貢獻＝（本期銷量 − 上年同期銷量）× 上年同期單位貢獻毛利，兩期均剔除跨期交付",
        "終端新增需求轉成淨新訂單",
        "新客戶與追加採購超過舊單流失，常態銷量增加。",
        "客戶消化庫存或取消舊單",
        "既有訂單縮減超過新單承接，常態銷量下滑。",
        "查公司損益變動表的數量項，或以兩期銷量、跨期調節與基期單位貢獻毛利重算。單有接單金額不足。",
        "基期單位貢獻毛利為正，兩期產品計量單位相同且跨期調節完整。",
        "搶先備貨與供應限制也會改變銷量，不能直接推得終端需求。",
    ),
    "parts": _pair(
        "零件單位成本貢獻＝本期認列量 ×（上年同期每件耗用零件成本 − 本期每件耗用零件成本）",
        "採購折扣或替代料開始入帳",
        "低價批次已進入銷貨成本，節省超過其他材料漲幅。",
        "短缺溢價或高價舊料主導",
        "加急採購或先前高價批次使每件耗料成本高於基期。",
        "查產品別材料成本調節，須有本期認列量及兩期每件耗用成本。採購報價無法代替入帳值。",
        "同規格且認列量為正，兩期耗料率與成本分攤方式可比。",
        "良率、規格變更與庫存計價也會改變每件成本。",
    ),
    "timing": _pair(
        "跨期驗收對營業利益的年差＝本期淨移入貢獻 − 上年同期淨移入貢獻",
        "前期積壓訂單集中完成驗收",
        "先前遞延的認列貢獻大於新增延誤，使淨移入額高於基期。",
        "本期交付集中延至下一期",
        "新增延誤抵銷舊單補交後，淨移入額低於基期。",
        "查公司對原定交期及實際驗收的損益調節。各期淨移入為從別期移入的貢獻扣掉移出的貢獻，只有合約負債不足。",
        "原排程在兩期都已固定，移入及移出按同一單位貢獻計算。",
        "取消訂單或合約認列條件變更可能被誤列為遞延。",
    ),
    "fixed": _pair(
        "固定費用及研發貢獻＝上年同期費用合計 − 本期費用合計，兩項重疊部分只計一次",
        "專案結束後撤出外包及租賃",
        "終止的固定支出超過新投入，當期費用合計低於基期。",
        "新設據點或新案開發投入主導",
        "起租、人員與研發新增開銷超過舊案節省，費用合計高於基期。",
        "查兩期固定營運費用與研發費用明細及重疊調節。只有營業費用總額時無法拆分。",
        "兩期資本化政策及費用歸屬一致，已排除重複列計。",
        "支出遞延入帳或研發資本化會形成表面節流。",
    ),
    "cost": _pair(
        "營業費用節省額＝上年同期營業費用 − 本期營業費用",
        "流程整併帶來持續節流",
        "重複職能與外部服務減少，節省足以覆蓋新增開銷。",
        "擴張期新增人力與行銷投入主導",
        "擴編及推廣支出超過整併節省，當期營業費用增加。",
        "查兩期同口徑損益表的營業費用總額。若只有合併數，不可推算特定產品的費用。",
        "費用分類及業務邊界相同，未將銷貨成本併入營業費用。",
        "重組費用或一次性沖回也能改變總額。",
    ),
    "gross_profit": _pair(
        "毛利年差＝本期毛利 − 上年同期毛利",
        "高貢獻訂單擴張",
        "需求增長的貢獻足以覆蓋折讓與新增製造成本，毛利總額超過基期。",
        "客戶砍價或單位成本攀升主導",
        "單位利差收窄的影響超過增量訂單帶來的貢獻，使總毛利低於基期。",
        "查兩期損益表毛利，或以營收減銷貨成本重算。毛利率缺少營收時無法換算。",
        "兩期合併範圍與銷貨成本分類一致，沒有重大一次性調整。",
        "業務組合與庫存減值也會改變毛利，無法單獨識別量價來源。",
    ),
    "margin": _pair(
        "毛利率年差＝本期毛利率 − 上年同期毛利率",
        "產能利用提升攤薄製造費用",
        "每件分攤的固定製造費用下降，超過淨價讓步的影響。",
        "競爭降價或投入成本上漲主導",
        "售價讓步或單位成本增加，超過利用率改善所省的成本。",
        "查兩期損益表毛利率，或以各期毛利除以同口徑淨營收再比較。",
        "兩期淨營收為正，產品結構與成本分類可比。",
        "存貨跌價、組合變動也會改變毛利率，單一比率不能證明產能因果。",
        unit="百分點",
    ),
    "channel": _pair(
        "通路淨補庫量年差＝本期淨補庫量 − 上年同期淨補庫量",
        "經銷商提早備貨",
        "進貨相對終端銷量增加，通路累積的庫存超過基期。",
        "經銷商以既有庫存滿足銷售",
        "進貨放緩而終端去化延續，通路累積量低於基期。",
        "查同款同區通路報告，每期以淨進貨減終端淨銷量並調整調撥。只有原廠出貨時無法判讀。",
        "樣本門市及計量單位穩定，已扣除退貨及跨區調撥。",
        "缺貨或門市擴張會使通路庫存改變，不能單靠原廠營收驗證。",
        unit="件",
    ),
    "substitution": _pair(
        "研究標的在同一買方可替代採購量中的份額年差＝本期份額 − 上年同期份額",
        "替代規格通過驗證，標的取得競品配額",
        "同用途實際分單向標的集中，份額高於基期。",
        "買方改採競品或第二來源",
        "同用途原配額流向其他供應者，標的份額低於基期。",
        "查買方披露的兩期同用途驗收量及供應商分配，份額為標的驗收量除以總驗收量。僅有供應商名單不足。",
        "標的為被比較的供應商，兩期總驗收量為正且不同來源確實可以替代。",
        "某廠暫時停產或排程錯開也會改變當季份額。",
        unit="百分點",
    ),
    "air_yield": _pair(
        "客運單位收益貢獻＝本期收益旅客英里 ×（本期每收益旅客英里收入 − 上年同期每收益旅客英里收入）",
        "商務及高票價旅客回流",
        "高票價組合或較強定價使每收益旅客英里收入提升。",
        "促銷填補新增座位",
        "低票價座位占比擴大，拉低每收益旅客英里收入。",
        "查兩期營運統計及客運收入，以客運收入除以收益旅客英里取得單位收益。不可用每可用座位英里收入替代。",
        "兩期收益旅客英里均為正，客運收入及旅客里程採同一航網口徑。",
        "平均航距、附加費分類或航線組合改變也會影響單位收益。",
    ),
    "air_volume": _pair(
        "客運量貢獻＝（本期收益旅客英里 − 上年同期收益旅客英里）× 上年同期每收益旅客英里收入",
        "增加班次吸收新增旅客",
        "新增客流超過舊航線流失，付費旅客里程增加。",
        "削班或旅客轉向其他業者",
        "流失的客流超過新增載運量，付費旅客里程減少。",
        "查公司兩期收益旅客英里與基期客運收入。基期每英里收益為該期客運收入除以收益旅客英里。",
        "基期客運收入與里程均為正，合併範圍與航距結構穩定。",
        "只靠航程拉長也能推升旅客里程，不能等同旅客人次成長。",
    ),
    "air_fuel": _pair(
        "燃油費用貢獻＝上年同期燃油費用 − 本期燃油費用",
        "採購價格回落或機隊節油",
        "每單位運能油耗或油價降幅足以抵銷運能擴張，燃油支出減少。",
        "增班耗油或油價反彈",
        "新增油耗或採購漲價超過效率改善，燃油支出增加。",
        "查兩期損益表及燃油附註，使用同口徑已入帳燃油費用。市價不能代替實際費用。",
        "避險及煉油業務處理一致，燃油費用涵蓋相同航網。",
        "避險結算損益可能掩蓋油價與耗油量的實際影響。",
    ),
    "air_nonfuel": _pair(
        "非燃油營業費用貢獻＝上年同期非燃油營業費用 − 本期非燃油營業費用",
        "簡化班表與退租降低固定支出",
        "節省的租賃、人事及維修支出超過新增成本，非燃油費用下降。",
        "人力調薪與維修週期支出集中",
        "工資和維修費增加超過班表節省，非燃油費用上升。",
        "查航空公司兩期損益表，各期以營業費用合計扣除同口徑燃油費用，不能以單位成本取代總額。",
        "兩期營業費用合計均包含相同範圍的燃油項目。",
        "合併交易與一次性重組費用也會推高非燃油支出。",
    ),
    "air_other": _pair(
        "非客運收入貢獻＝本期非客運收入 − 上年同期非客運收入",
        "貨運承攬或會員合作擴大",
        "新增貨運及合作收入超過舊合約流失，非客運收入增加。",
        "貨運報價疲弱或合作合約流失",
        "貨運及合作收入缺口超過新增業務，非客運收入減少。",
        "查公司兩期營收分類，各期以合併營收扣除客運收入，收入重分類時須先重列。",
        "兩期客運及合併營收範圍相同，分類政策不變。",
        "非航空業務的合併範圍改變也會影響此差額。",
    ),
}

# Match specific observables before broad cost/price/volume keywords.
# The historical driver can be inferred from the entire mechanism, including
# an incidental word. Give an explicit metric in the question precedence.
_RULES = (
    (
        "volume",
        r"(?:銷量|出貨量).{0,5}(?:排除|剔除)|(?:排除|剔除).{0,9}跨[季期].{0,10}(?:銷量|出貨量)",
    ),
    ("air_nonfuel", r"非燃油|不含燃油|扣除燃油|non[ -]?fuel|ex[ -]?fuel"),
    ("air_other", r"非客運收入|非客運營收|non[ -]?passenger revenue"),
    (
        "air_yield",
        r"客運(?:單位收益|收益率)|每\s*(?:收益旅客英里|rpm|英里|里程)\s*(?:客運)?(?:收入|收益)|passenger yield",
    ),
    (
        "air_volume",
        r"客運量|收益旅客英里|付費旅客里程|載客里程|\brpms?\b|revenue passenger miles?",
    ),
    ("air_fuel", r"燃油(?:成本|費用|支出|開支)|航油|fuel (?:expense|cost)"),
    (
        "channel",
        r"通路庫存|經銷商庫存|通路.{0,30}(?:進貨|終端|補庫)|sell[ -]?through|channel inventory",
    ),
    (
        "substitution",
        r"轉單|分單|訂單移轉|第二來源|第二供應商|改配|可替代|替代供應|採購份額|訂單份額|分配比例|分單比例|supplier share",
    ),
    (
        "parts",
        r"(?:原料|零件|材料|單位|每件)(?:單位|採購|耗用)?成本|unit (?:input )?cost|component cost",
    ),
    (
        "fixed",
        r"固定(?:費用|成本|開銷)|研發(?:費用|支出|開支|投入)?|fixed (?:cost|expense)|r&d",
    ),
    ("margin", r"毛利率|gross (?:profit )?margin"),
    (
        "gross_profit",
        r"毛利(?:額|總額|年差|變化|年增|年減)|(?:^|合併)毛利$|gross profit",
    ),
    (
        "timing",
        r"跨季|跨期|驗收|延後交付|遞延認列|delivery tim(?:e|ing)|acceptance tim(?:e|ing)",
    ),
    (
        "price",
        r"淨價|售價|單價|品項組合|產品組合|降價|漲價|折讓|牌價|\basp\b|price[ /-]mix|selling price",
    ),
    ("cost", r"營業費用|營運費用|營運成本|營業支出|operating expense|\bopex\b"),
    (
        "volume",
        r"銷量|銷售量|出貨量|出貨台數|認列量|交貨量|銷貨量|sales volume|unit sales",
    ),
    ("cargo", r"(?:貨運|貨載|貨郵|cargo|freight).{0,8}(?:載運量|運量|噸|量|volume|tonnage)"),
)


def _match(text):
    for key, pattern in _RULES:
        if re.search(pattern, text, re.IGNORECASE):
            return key
    return None


def propose(card):
    """Return a fresh proposal or abstain when no concrete economic driver is known."""
    question = normalize("NFKC", card.get("question") or "").strip()
    if not question:
        return None
    mechanism = normalize("NFKC", card.get("mechanism") or "")
    # An explicitly named observable before a colon takes precedence over
    # other possible checks raised later in the question.
    lead, sep, _ = question.partition(":")
    key = (
        (_match(lead) if sep else None)
        or _match(question)
        or _match(mechanism)
        or card.get("driver")
    )
    if key not in _PAIRS:
        return None
    result = _PAIRS[key].copy()
    unit = card.get("unit") or card.get("currency")
    if (
        result["unit"] == _MONEY
        and isinstance(unit, str)
        and re.fullmatch(
            r"(?:千|萬|百萬|億)?(?:[A-Z]{3}|美元|新台幣|新臺幣|歐元|日圓|人民幣|英鎊|港元)",
            unit,
        )
    ):
        result["unit"] = unit
    return result
