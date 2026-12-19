"""Optional local contract contrasts. Only literal event clauses select a rule.

A clause binds the settlement unit or incidence. The denominator, comparison
and causal hypotheses are research choices, never quoted as contract facts.
"""

import re

from . import adaptive_selection, contrast, mechanism_discovery, unified_pool
from .earnings import EarningsError
from .enrichment import digest
from .quantity_proofs import _chinese
from .schema import Schema


class Generate(Schema):
    """No client hints, previous answers or supplied rule identifiers."""


_DURATION = r"([1-9][0-9]{0,2}|[一二三四五六七八九十百零兩]{1,5})"
_VALUES = {_chinese(i): i for i in range(1, 1000)} | {"兩": 2}
# Do not guess the operative version of a conditional, revised or mixed contract.
_UNCLEAR = re.compile(
    r"[?？若否]|假如|假設|可能|預估|擬採|預計|待定|未定|未確認|尚未(?!收)|未生效|未執行|待核實|未獲證實|並非|不是|未採|"
    r"不再|不按|不依|不以|未依|並不|未以|不適用|不收取|取消|改為|改成|原本|原先|舊約|曾按|並未|未按|無須|不實|謠傳"
)
# Each tuple requires one match per expression. The last is the switching clause.
_RULES = {
    "peak": (
        r"(?:用電|耗電|電費)",
        r"(?:產量|產出|合格品|良品)",
        rf"(?:按|依|以)每月最高的?{_DURATION}分鐘平均(?:用電)?(?:功率|負載)(?:計費|收費)",
    ),
    "energy": (
        r"(?:產量|產出|合格品|良品)",
        r"(?:按|依|以)各時段(?:實際)?(?:用電)?度數(?:及|乘以?)(?:對應)?費率(?:計費|收費)",
    ),
    "monthly": (
        r"(?:備援電|補購電力|另購電力)",
        r"(?:多餘|餘電)[^。；，,]{0,8}不計價",
        r"(?:供需|用電與供電)(?:按|依|以)?每月總(?:度數|電量)互抵",
    ),
    "interval": (
        r"(?:備援電|補購電力|另購電力)",
        r"(?:多餘|餘電)[^。；，,]{0,8}不計價",
        rf"(?:供需|用電與供電)每{_DURATION}分鐘(?:結清|結算)(?:一次)?[，,](?:不能|不得|不可)跨時段互抵",
    ),
}
_RETURNS = (
    rf"退貨(?:期限|期)[^。，,；]{{0,16}}(?:延至|延長至){_DURATION}天",
    r"(?:其餘|其他)[^。，,；]{0,8}櫃(?:照舊|維持不變)",
    r"試行櫃",
    r"(?:百貨|商場)按扣退後(?:銷額|銷售額)抽成([1-9][0-9]?(?:\.[0-9]{1,4})?)[%％](?![至到~～以多或左右])",
)
_CLAIMS = (
    r"(?:尾款|工程款)",
    r"簽認",
    rf"(?:業主|客戶)收件後(?:約定)?{_DURATION}天付款",
)
_RULES.update(
    {
        "brand": (*_RETURNS, r"折價損失由品牌(?:自行)?吸收"),
        "store": (*_RETURNS, r"折價損失由(?:百貨|商場)全額(?:補給|補償)品牌"),
        "individual": (
            *_CLAIMS,
            r"(?:每棟|各棟)(?:試車)?簽認後即?可(?:單獨|分別)請領(?:尾款|工程款)",
        ),
        "joint": (
            *_CLAIMS,
            r"(?:最後一棟|末棟)(?:試車)?簽認後才(?:能|可)請領各棟(?:尾款|工程款)",
        ),
    }
)
# Non-unique context words (e.g. electricity) are allowed. Billing terms must be unique.
_ROLES = {
    "peak": r"每月最高|各時段(?:實際)?(?:用電)?度數",
    "energy": r"每月最高|各時段(?:實際)?(?:用電)?度數",
    "monthly": r"每月總(?:度數|電量)互抵|分鐘結(?:清|算)",
    "interval": r"每月總(?:度數|電量)互抵|分鐘結(?:清|算)",
    "store": r"折價損失由",
    "brand": r"折價損失由",
    "individual": r"簽認後(?:即?可|才)",
    "joint": r"簽認後(?:即?可|才)",
}


def detect(event):
    """Return a unique, auditable binding. Never concatenate distant documents."""
    if not event or len(event) > 1500 or _UNCLEAR.search(event):
        return None
    found = []
    for rule, patterns in _RULES.items():
        matches = [re.search(pattern, event) for pattern in patterns]
        if not all(matches):
            continue
        if len(re.findall(_ROLES[rule], event)) != 1:
            return None
        terms, quotes = {}, []
        for match in matches:
            if match.groups():
                raw = match[1]
                if match[0].endswith(("%", "％")):
                    if event.count("抽成") != 1:
                        return None
                    terms["percent"] = raw
                else:
                    n = int(raw) if raw.isascii() else _VALUES.get(raw)
                    if not n:
                        return None
                    if rule in ("individual", "joint") and event.count("天付款") != 1:
                        return None
                    if rule == "interval" and 1440 % n:
                        return None
                    if rule in ("brand", "store"):
                        if len(re.findall(r"退貨期", event)) != 1:
                            return None
                        terms["return_days"] = n
                    else:
                        terms[
                            "days" if rule in ("individual", "joint") else "minutes"
                        ] = n
            quotes.append(
                {"text": match[0], "start": match.start(), "end": match.end()}
            )
        # All switching and parameter clauses must be close enough to inspect together.
        if max(q["end"] for q in quotes) - min(q["start"] for q in quotes) > 280:
            return None
        found.append((rule, terms, quotes))
    return found[0] if len(found) == 1 else None


def _power(peak):
    return {
        "title": "每合格單位需量費" if peak else "每合格單位分時電費",
        "population": "同一計費電表與生產範圍、同規格的全部合格產出",
        "window": "完整計費月，保留零產出的月份",
        "measure": "逐月取約定時長平均功率的最高值乘共用需量單價，再加總"
        if peak
        else "各時段度數乘共同時段費率，加總各月度數費",
        "denominator": "期間合格產出總量",
        "baseline": "改班前或調整前產量相近的等長月份，兩期固定同一費率表，排除月租",
        "unit": "元／合格單位",
        "upper_mechanism": "多線同時啟動" if peak else "負載移向高價時段",
        "upper_reason": "重疊開機推高月峰值，需量費增幅大於合格產出增幅"
        if peak
        else "高價時段的耗電增加，足以抵消單位用電節省",
        "lower_mechanism": "啟動時間錯開" if peak else "負載移向低價時段",
        "lower_reason": "錯峰降低每單位分攤的最高需量"
        if peak
        else "較低時段單價主導，攤薄合格品的電費",
        "source": "內部電表分時紀錄、電費合約與品管合格數",
        "assumption": "有可比的調整前月份，計費邊界與產品組合固定",
        "confounder": "共用電表接入其他設備，或契約另設最低計費需量",
        "impact": "合格品分攤電費增加時，售價與其他成本固定下單位毛利受壓。",
        "risk": "月峰平均值忽略合格產量，可能與每單位負擔反向。"
        if peak
        else "最高功率無法反映高價時段持續多久。",
        "fields": {
            "peak": "月最高平均功率（kW）",
            "rate": "共同需量單價（元／kW）",
            "good": "合格產量",
        }
        if peak
        else {
            "usage": "各時段度數",
            "rates": "共同時段單價（元／度）",
            "good": "合格產量",
        },
        "row": "每列一個計費月。兩期費率與時段順序須一致。",
    }


def _supply(interval):
    return {
        "title": "時段錯配增購占比" if interval else "逐月淨短缺占比",
        "population": "同一供需結算範圍的全部售電，含沒有缺口的時段",
        "window": "各月分開結算，再彙總整個觀察期",
        "measure": "逐月把各結算時段的正缺口加總，扣掉同月淨短缺正值，再跨月相加"
        if interval
        else "逐月取售電量減合約交付量的正值，再跨月相加",
        "denominator": "期間總售電量",
        "baseline": "上年同期同一結算範圍。"
        + (
            "各期分別固定當月供需序列，只放寬至月內互抵"
            if interval
            else "月內互抵，禁止跨月，再比較兩期短缺占比"
        ),
        "unit": "百分點",
        "upper_mechanism": "供需時段偏離" if interval else "整月交付不足",
        "upper_reason": "同月缺電與棄電並存加劇，每度因無法互抵而多買的量增加"
        if interval
        else "合約交付追不上用電，月內互抵後仍須多補購",
        "lower_mechanism": "供需曲線更同步" if interval else "月度供應覆蓋改善",
        "lower_reason": "交付更貼近需求時點，可互抵卻被迫棄用的電量占比下降"
        if interval
        else "同月到貨覆蓋更多負載，每度須補購的量減少",
        "source": "內部供需電表、合約交付與備援電結算單",
        "assumption": "餘電不計價，沒有可跨期移轉的儲能或其他抵換",
        "confounder": "客戶組成或計量損耗改變",
        "impact": "若備援電溢價固定，補購占比增加會壓低每度毛利。這裡只量電量效應。",
        "risk": "逐段正缺口包含整月本來就缺的電，單看它會高估時段錯配。"
        if interval
        else "把各時段正缺口直接相加，會漏掉同月餘電抵回的部分。",
        "fields": {"load": "逐段售電量（度）", "supply": "逐段交付量（度）"}
        if interval
        else {"load": "整月售電量（度）", "supply": "整月交付量（度）"},
        "row": "每列一個結算月。供需按相同順序逐段對齊，保留零值。"
        if interval
        else "每列一個結算月，不能以整季一列代替。",
    }


def _retail(store, rate):
    return {
        "title": "每櫃扣退抽成" + ("扣實付補款" if store else ""),
        "population": "試行及照舊組的固定櫃位，含零成交與零退貨櫃",
        "window": "按成交日歸回原批，追到退貨期滿及退款完成"
        + ("，另須出清結算和補款實付完畢" if store else ""),
        "measure": f"各組分別加總（成交額減實退額）乘{rate}%抽成"
        + ("，再減實付品牌的出清折價補款" if store else "，不扣品牌吸收的折價"),
        "denominator": "各組固定櫃數",
        "baseline": "試行組每櫃相對上年同期的變化，減去照舊組同口徑的同期變化",
        "unit": "元／櫃",
        "upper_mechanism": "延長退貨期促成留購",
        "upper_reason": "新增留購帶來的淨抽成超過相關損耗，試行組相對改善",
        "lower_mechanism": "試用後集中退回",
        "lower_reason": "退貨沖銷及約定負擔吃掉新增抽成，試行組相對落後",
        "source": "內部逐單成交、退款與櫃位分組表"
        + ("、出清結算和付款流水" if store else ""),
        "assumption": "試行前兩組趨勢平行，櫃位固定且退貨已回配原單",
        "confounder": "試行櫃另有促銷、品牌替換或客流轉移",
        "impact": "正差額表示試行櫃的相對抽成貢獻改善，仍須另看人事及行銷費用。",
        "risk": "退貨期滿不代表折價已結清，應補款未必等於實付。"
        if store
        else "品牌自負的折價再扣一次，會低估櫃位貢獻。",
        "fields": {
            "group": "分組",
            "sales": "成交額（元）",
            "refund": "已退款（元）",
            "closed": "退貨期滿且已退款結清",
            **(
                {"settled": "出清和補款已結清", "paid": "實付補款（元）"}
                if store
                else {}
            ),
        },
        "row": "每列一櫃。兩期使用相同櫃位代號與分組，零交易也列入。",
    }


def _claims(joint):
    return {
        "title": "受末棟限制的尾款占比" if joint else "同簽認帳齡的逾付率",
        "population": "截至期末全部已簽認分棟尾款，包含未送件與已付清項目",
        "window": "期末逐棟確認末棟簽認狀態"
        if joint
        else "期末按簽認天數配對，按業主實際收件日起算，超過約定天數才算逾期",
        "measure": "因末棟尚未簽認而無法送件的已簽尾款總額"
        if joint
        else "已收件逾期仍未收回的餘額合計，另列未送件，未收件不算逾期",
        "denominator": "全部已簽認尾款金額"
        if joint
        else "全部已送達且業主已收件的原請款金額，含已付清",
        "baseline": "上年同期末、同類工程"
        + (
            "，依園區末棟逐筆判定請款權"
            if joint
            else "，使用相同的簽認帳齡，核對未送件占比及送件延遲"
        ),
        "unit": "百分點",
        "upper_mechanism": "分棟完工落差擴大" if joint else "業主延遲付款",
        "upper_reason": "更多前棟尾款被尚未完工的末棟鎖住"
        if joint
        else "同帳齡下，更多已送達款項過了付款期仍未收回",
        "lower_mechanism": "末棟加快驗收" if joint else "業主加快清償",
        "lower_reason": "整區簽認解鎖更多已完工棟別的請款權"
        if joint
        else "逾期餘額回收快於送件增長，已送達款項的逾付率降低",
        "source": "內部分棟驗收簿、園區完工表、業主收件回執及回款流水",
        "assumption": "尾款無爭議或保留款，案件與付款條件可比"
        + ("" if joint else "，送件延遲分布穩定"),
        "confounder": "驗收批次組成或變更追加工程改變",
        "impact": "占比上升可能延後現金回收，不能直接推定收入或壞帳。",
        "risk": "尚無請款權的餘額不能直接算業主逾付。"
        if joint
        else "只看已收件的欠款會漏掉未送件，簽認日也不能替代收件日。",
        "fields": {"amount": "簽認尾款（元）", "released": "末棟已簽認"}
        if joint
        else {
            "amount": "簽認尾款（元）",
            "age": "期末距簽認天數",
            "receipt": "期末距收件天數或填「未收件」",
            "balance": "期末未收餘額（元）",
        },
        "row": "每列一筆已簽認尾款。"
        + ("依園區核對末棟。" if joint else "兩期須限同一簽認帳齡。已付清仍須列入。"),
    }


def describe(rule, terms, quotes):
    if rule in ("peak", "energy"):
        description = _power(rule == "peak")
        if rule == "peak":
            description["window"] += "。計費依據為「" + quotes[-1]["text"] + "」"
        return description
    if rule in ("interval", "monthly"):
        description = _supply(rule == "interval")
        if rule == "interval":
            description["window"] += "。按「" + quotes[-1]["text"] + "」切分時段"
        return description
    if rule in ("store", "brand"):
        description = _retail(rule == "store", terms["percent"])
        description["window"] += "。試行期依據為「" + quotes[0]["text"] + "」"
        return description
    description = _claims(rule == "joint")
    if rule == "individual":
        description["window"] += "。付款條款為「" + quotes[-2]["text"] + "」"
    return description


_SWITCH = {
    "peak": ("如果改依各時段用電度數計價", "每合格單位分時電費"),
    "energy": ("如果改按月最高平均功率計費", "每合格單位需量費"),
    "interval": ("如果改按月互抵", "逐月淨短缺占比"),
    "monthly": ("如果改按時段結清且禁止互抵", "時段錯配增購占比"),
    "store": ("如果改由品牌吸收折價", "每櫃扣退後抽成差"),
    "brand": ("如果改由百貨承擔出清折價", "每櫃扣退後抽成減實付補款之差"),
    "individual": ("如果須等末棟簽認", "受末棟限制的尾款占比"),
    "joint": ("如果每棟可以單獨請款", "已送件尾款逾付率"),
}


def generate(report, adapter=None, request=None):
    """Use the same event provenance, plan checks and registration as free proposals."""
    event = mechanism_discovery.context(report)
    binding = detect(event["event"])
    pool = {
        "mode": "settlement",
        "calls": 0,
        "max_calls": 0,
        "candidates": [],
        "attempts": [],
        "ready": False,
        "event_sha256": digest(contrast.event_card(report)),
    }
    reason = "未找到單一明確且受支援的結算條款。請核對原文或使用自由提案。"
    if any(
        contrast._key(event[k]) in adaptive_selection.PLACEHOLDERS
        for k in ("issuer", "period")
    ):
        binding = None
        reason = "請先補齊公司和期間。"
    if binding:
        rule, terms, quotes = binding
        description = describe(rule, terms, quotes)
        switch, alternative = _SWITCH[rule]
        op = (
            "試行組減照舊組的每櫃貢獻差，本期減上年同期"
            if rule in ("brand", "store")
            else "本期減基準期"
        )
        if description["unit"] == "百分點":
            op = "各期換算為百分比後，" + op
        proposal = {
            k: description[k]
            for k in contrast.Pair.model_fields
            if k not in ("metric", "baseline")
        }
        proposal.update(
            clue=quotes[-1]["text"],
            metric=f"（{description['measure']}）÷（{description['denominator']}），{op}",
            baseline="。".join(
                description[k] for k in ("population", "window", "baseline")
            ),
            switch_if=switch,
            alternative_metric=alternative,
        )
        cards, attempts = unified_pool.collect(
            report, [("settlement", {"proposal": proposal, "gap": ""})]
        )
        pool.update(candidates=cards, attempts=attempts, ready=bool(cards))
        if cards:
            data = {
                k: v
                for k, v in description.items()
                if k not in contrast.Pair.model_fields or k == "baseline"
            }
            pool["settlement"] = dict(
                data, rule=rule, terms=terms, evidence=quotes, version=1
            )
            pool["formula_id"] = digest(
                [pool["event_sha256"], pool["settlement"], cards]
            )
            reason = (
                "原文決定計費或請款條件。分母、比較期和相反解釋是待確認的研究設計。"
            )
        else:
            reason = attempts[0]["reason"]
    pool["suggestion"] = {"id": "C1" if pool["ready"] else None, "reason": reason}
    return pool


def verify(report, pool):
    original = generate(report)
    if not original["ready"] or any(
        pool.get(k) != original[k] for k in ("formula_id", "candidates", "settlement")
    ):
        raise EarningsError("條款、提案或算式已變更，請依本版原文重新產生。")
