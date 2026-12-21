"""Small, auditable financial bridges for V18. Never turn a sensitivity into an earnings forecast."""

from datetime import datetime
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP, localcontext
import re
from unicodedata import normalize

# A number and its unit must be in the same local expression. No table joins,
# implicit thousand/million conversion, USD default for "$", or cross-paragraph ratios.
_NUM = r"(?:[0-9]{1,3}(?:,[0-9]{3}){1,5}|[0-9]{1,18})(?:\.[0-9]{1,8})?(?![0-9]|[,.][0-9])"
_PREFIX = r"(?:US\$|NT\$|HK\$|USD|EUR|GBP|TWD|CAD|JPY|CNY|新台幣|新臺幣|人民幣|[$€£¥])"
_SCALE = r"(?:百萬|千萬|萬億|億|萬|兆|千|trillion|billion|million|thousand|bn)"
_SUFFIX = r"(?:美元|美金|歐元|英鎊|日圓|港元|新台幣|新臺幣|人民幣|元|euros?|dollars?|USD|EUR|GBP|TWD|CAD|JPY|CNY)"
_RANGE = r"(?:至|到|~|–|—|-|to\b)"
_END = r"(?=$|[。;、,!?]|\.(?![0-9])| (?:and|with|for|in|during|of|compared|from)\b)"


def _amount(i):
    return rf"(?P<p{i}>{_PREFIX})? *(?P<n{i}>{_NUM})(?: *(?P<m{i}>{_SCALE}))?(?: *(?P<u{i}>{_SUFFIX}))?"


_FEES = re.compile(
    r"(?P<name>(?:普通|一般|行政|高階|基本|個人|家庭|標準|進階)?(?:年度|每月)?(?:會員|訂閱)?(?:年費|月費|會費|會員費|訂閱費|售價|單價|定價)"
    r"|\b(?:(?:annual|monthly) )?(?:(?:subscription|membership|unit|selling|product) (?:fees?|price)|fees?)\b)"
    r" *(?:將|將會|調整|(?:will |was |has |is )?(?:be )?(?:increas(?:e|es|ed)|raised?|ris(?:e|es)|rose|went|changed))? *"
    r"(?P<how>由|從|from\b|增加|調升|提高|上調|漲|by\b) *"
    + _amount(1)
    + r" *(?:上升|提高|調漲|調升|上調|調整|升|漲|降|減)? *(?:至|到|to\b) *"
    + _amount(2)
    + _END,
    re.I,
)
_REVENUE = re.compile(
    r"(?P<name>(?:總|合併)?(?:淨)?(?:營收|營業收入)|\b(?:total )?(?:net )?(?:revenues?|sales)\b)"
    r" *(?:指引|預估|預期|預測|guidance|outlook)? *(?:for (?:FY ?)?20[0-9]{2} )?"
    r"(?:介於|約?為|達|約|:|of|was|were|is|are|will be|to be|at)? *"
    r"(?P<between>between )?"
    + _amount(1)
    + rf"(?: *(?(between)and\b|{_RANGE}) *"
    + _amount(2)
    + r")?"
    + r"(?! *(?:至|到|~|–|—|-|to\b|and +(?:[A-Z]{3} |[$€£¥]|[0-9])))"
    + rf"(?={_END}| *及? *(?:毛利率|營業利益率|營益率))",
    re.I,
)
_EXCLUDED = re.compile(
    r"(?:\b(?:costs? of|deferred|unearned|lost|foregone) (?:(?:total|net|product|service) )*|(?:遞延|未實現|損失) *)$",
    re.I,
)
_MARGIN = re.compile(
    r" *(?:[,、] *)?(?:(?:及|與|and|with) *)?(?:a )?"
    r"(?P<kind>毛利率|營業利益率|營益率|gross (?:profit )?margin|operating (?:profit )?margin) *"
    r"(?:介於|約?為|約|達|:|of|was|is|at|to be)? *(?P<between>between )?"
    rf"(?P<low>{_NUM}) *(?:%? *(?(between)and\b|{_RANGE}) *(?P<high>{_NUM}) *)?%"
    r"(?! *(?:至|到|~|–|—|-|to\b))" + _END,
    re.I,
)
_PROFIT = re.compile(
    r" *(?:[,、] *)?(?:(?:及|與|and|with) *)?"
    r"(?P<kind>毛利|營業利益|營益|銷貨成本|營業成本|gross profit|operating (?:profit|income)|cost of (?:sales|revenue)) *"
    r"(?:約?為|約|達|:|of|was|is|at)? *" + _amount(1) + r"(?! *(?:至|到|~|–|—|-|to\b))" + _END,
    re.I,
)
_QUARTERS = re.compile(
    r"Q(?P<q1>[1-4]) *(?:與|和|及|、|and) *Q(?P<q2>[1-4]) *(?:的 *)?"
    r"(?P<name>淨新增訂單|新增訂單|淨營收|營收|營業利益|毛利|net bookings|revenue|gross profit|operating income)"
    r" *(?:分別為|分別是|were|was) *"
    + _amount(1)
    + r" *(?:與|及|和|、|and) *"
    + _amount(2)
    + r"(?:,? respectively)?"
    + _END,
    re.I,
)
_UNIT_ECONOMICS = re.compile(
    r"(?:每(?P<lot>件|批|台|組|份)售價|\bunit (?:selling )?price) *(?:為|is|of|:)? *"
    + _amount(1)
    + r" *[,、] *(?:每(?P=lot)變動成本|單位變動成本|variable cost per unit|unit variable cost) *(?:為|is|of|:)? *"
    + _amount(2)
    + r" *[,、] *(?:and )?(?:固定成本|fixed costs?) *(?:為|is|of|:)? *"
    + _amount(3)
    + _END,
    re.I,
)


def _num(s):
    return Decimal(s.replace(",", ""))


def _unit(match):
    """A suffix can cover both amounts, as in €30 to €35 billion or 300 至 350 億歐元."""
    p1, p2 = match["p1"], match["p2"]
    m1, m2 = match["m1"], match["m2"]
    u1, u2 = match["u1"], match["u2"]
    if match["n2"] is not None:
        if (p1 and p2 and p1.upper() != p2.upper()) or (m1 and m1 != m2) or (u1 and u1 != u2):
            return None
    prefix, scale, suffix = p1 or p2 or "", m2 or m1 or "", u2 or u1 or ""
    if prefix and suffix and suffix != "元":
        return None
    if not prefix and not suffix and scale:
        return None
    if prefix.isascii() or prefix in ("€", "£", "¥"):
        tail = " ".join(x for x in (scale, suffix) if x) if scale.isascii() else scale + suffix
        return prefix, (" " if tail and tail.isascii() else "") + tail
    return prefix, scale + suffix


def _break_even_rows(text):
    for m in _UNIT_ECONOMICS.finditer(text):
        # Require all three currency and scale annotations, including equal suffixes.
        if any(len({(m[f"{key}{n}"] or "").lower() for n in (1, 2, 3)}) > 1 for key in ("m", "p", "u")):
            continue
        unit = _unit(m)
        if not unit or not any(unit):
            continue
        price, cost, fixed = (_num(m[f"n{i}"]) for i in (1, 2, 3))
        lot = m["lot"] or "單位"
        if price <= cost:
            yield (
                "單位貢獻不足",
                "無正獲利量",
                f"{price} − {cost} ≤ 0",
                "固定成本非負且單位貢獻不變，增加銷量無法使營業利益轉正。",
            )
            continue
        needed = int((fixed / (price - cost)).to_integral_value(rounding=ROUND_CEILING))
        yield (
            "最低不虧損量",
            f"{needed} {lot}",
            f"{fixed} ÷ ({price} − {cost})，向上取整",
            "同期間、同產品及幣別，價格、單位變動成本與固定成本不變。按整數量計算，不含稅息。",
        )


def _percent(value, signed=True):
    rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if not rounded and value:
        return format(value, "+.3g") + "%"
    return format(rounded, "+f" if signed else "f").rstrip("0").rstrip(".") + "%"


def _money(n, unit, signed=False):
    prefix, suffix = unit
    separator = " " if prefix.isalpha() and prefix.isascii() else ""
    sign = "-" if n < 0 else "+" if signed else ""
    return sign + prefix + separator + format(abs(n).normalize(), "f") + suffix


def _fee_rows(text):
    for m in _FEES.finditer(text):
        if _unit(m) is None:
            continue
        first, price = _num(m["n1"]), _num(m["n2"])
        delta = m["how"].lower() not in ("由", "從", "from")
        old = price - first if delta else first
        if old <= 0 or price <= 0 or old == price:
            continue
        basis = f"({price} − {first})" if delta else str(old)
        label = m["name"] + "調幅"
        yield label, _percent((price - old) * 100 / old), f"({price} ÷ {basis} − 1) × 100%", (
            "同一方案、計價單位與期間。價格變化不代表實收或獲利變化。"
        )
        yield (
            m["name"] + "收入持平的數量變化",
            _percent((old - price) * 100 / price),
            f"({basis} ÷ {price} − 1) × 100%",
            "相對原本會續約或購買的數量，負值為可承受流失比例。僅試算全期收入，未計購物毛利、獎勵、轉案與遞延。",
        )


def _revenue_rows(text):
    # Never apply an unscoped trailing margin to the last segment in a list of revenues.
    for sentence in re.split(r"[。;!?]|\.(?![0-9])", text):
        matches = [
            m
            for m in _REVENUE.finditer(sentence)
            if not _EXCLUDED.search(sentence[max(0, m.start() - 45) : m.start()])
        ]
        if len(matches) == 1:
            yield from _level(sentence, matches[0])


def _profit_rows(text, revenue, unit, source):
    """Only bridge adjacent point amounts with identical units on each side."""
    sales = _num(revenue["n1"])
    item = _PROFIT.match(text, revenue.end())
    note = f"「{source}」假設相鄰金額屬於同一期間和業務，須核對原文。"
    while item:
        if any((revenue[k] or "").lower() != (item[k] or "").lower() for k in ("p1", "m1", "u1")):
            return
        amount = _num(item["n1"])
        kind = item["kind"].lower()
        if kind.startswith(("銷貨成本", "營業成本", "cost")):
            yield "毛利試算", _money(sales - amount, unit), f"{sales} − {amount}", note
        elif amount <= sales:
            label = "毛利率試算" if kind.startswith(("毛", "gross")) else "營業利益率試算"
            yield label, _percent(100 * amount / sales, False), f"{amount} ÷ {sales} × 100%", note
        item = _PROFIT.match(text, item.end())


def _level(text, m):
    unit = _unit(m)
    if not unit or not any(unit) or (m["between"] and not m["n2"]):
        return
    a, b = _num(m["n1"]), _num(m["n2"] or m["n1"])
    if a <= 0 or b < a:
        return
    level = (a + b) / 2
    expr = f"({a} + {b}) ÷ 2" if a != b else str(a)
    basis = "區間取算術中點，不代表市場共識。" if a != b else "以列示營收為基準。"
    source = text[: m.end()].strip() if m.start() <= 48 else m[0]
    yield (
        "毛利率上升 1 個百分點的毛利增量",
        _money(level / 100, unit, True),
        f"{expr} × 1%",
        f"「{source}」{basis}營收與其他條件固定，下調同幅時影響反向。",
    )
    if m["n2"] is None:
        yield from _profit_rows(text, m, unit, source)
    rate = _MARGIN.match(text, m.end())
    while rate:
        low, high = _num(rate["low"]), _num(rate["high"] or rate["low"])
        if not 0 <= low <= high <= 100 or rate["between"] and not rate["high"]:
            return
        profit = "毛利" if rate["kind"].lower().startswith(("毛", "gross")) else "營業利益"
        pct = f"(({low} + {high}) ÷ 2)" if low != high else str(low)
        yield (
            profit + "試算",
            _money(level * (low + high) / 200, unit),
            f"({expr}) × {pct}%",
            f"「{source}」假設相鄰的營收與利潤率屬同期間、同範圍與同會計口徑。區間取中點，仍須核對原文。",
        )
        rate = _MARGIN.match(text, rate.end())


def _quarter_rows(text):
    for m in _QUARTERS.finditer(text):
        unit = _unit(m)
        earlier, later = _num(m["n1"]), _num(m["n2"])
        if not unit or not any(unit) or earlier == 0 or int(m["q2"]) - int(m["q1"]) != 1:
            continue
        yield (
            f'{m["name"]} Q{m["q2"]} 季變化率',
            _percent((later - earlier) * 100 / earlier),
            f"({later} − {earlier}) ÷ {earlier} × 100%",
            f"按原文同一年度連續兩季的{''.join(unit)}金額比較，須核對口徑。",
        )


def _visible(row, cutoff):
    if row.get("kind") != "disclosure" or row.get("synthetic"):
        return False
    try:
        return (
            datetime.fromisoformat(row["published_at"])
            <= datetime.fromisoformat(row["obtained_at"])
            <= datetime.fromisoformat(cutoff)
        )
    except (KeyError, ValueError, TypeError):
        return False


def _structured(report, eligible):
    for item in report.get("disclosed_calculations", []):
        refs = item["evidence_ids"]
        if refs and set(refs) <= eligible:
            from .calculation_rounding import was_rounded

            rounded = was_rounded(item)
            value = ("約 " if item["approximate"] or rounded is not False else "") + item["value"] + item["unit"]
            note = "沿用事件指定的同單位數值，須核對輸入口徑。"
            if rounded is True:
                note += "結果四捨五入至小數點後兩位。"
            elif rounded is None:
                note += "計算精確度未確認。"
            yield (item["label"], value, item["formula"], note, refs)
    inputs, outputs = report.get("model_inputs"), report.get("model_outputs")
    if inputs and outputs and inputs["evidence_id"] in eligible:
        refs = [inputs["evidence_id"]]
        note = "依輸入情境，價格、單位變動成本及固定成本不變。引用僅指向情境背景。"
        yield (
            "情境增量營業利益",
            outputs["incremental_operating_profit"] + " " + inputs["currency"],
            "批數 ×（每批售價 − 單位變動成本）− 固定成本",
            note,
            refs,
        )
        if outputs["break_even_lots"] is not None:
            yield (
                "情境最低不虧損批數",
                str(outputs["break_even_lots"]) + " 批",
                "固定成本 ÷ 正單位貢獻，向上取整。固定成本為零時取零批。",
                note,
                refs,
            )


def analyze(report):
    """Return labelled sensitivities, not verified actuals. Never use a generated answer as a source."""
    sources = {
        r["id"]: r["quote"] for r in report.get("evidence", []) if _visible(r, report.get("as_of"))
    }
    rows, gaps = [], []
    if not sources:
        gaps.append("未取得截點前可引用的公開揭露。輸入文字僅作未核實情境試算。")

    def add(label, value, formula, assumption, refs):
        if not refs:
            assumption = "未核實輸入。" + assumption
        row = dict(label=label, value=value, formula=formula, assumption=assumption, evidence_ids=refs)
        if row not in rows:
            rows.append(row)

    with localcontext() as ctx:
        ctx.prec = 60
        for row in _structured(report, set(sources)):
            add(*row)
        supplied = {(tuple(r["evidence_ids"]), r["formula"].replace(",", "")) for r in rows}
        for ref, quote in (sources or {None: report.get("event_text", "")}).items():
            text = re.sub(r"\s+", " ", normalize("NFKC", quote))
            for parser in (_break_even_rows, _fee_rows, _revenue_rows, _quarter_rows):
                for row in parser(text):
                    if ((ref,), row[2]) in supplied:
                        continue
                    if len(rows) >= 16:
                        gaps.append("僅展示前 16 項試算，其餘請直接核對來源。")
                        return dict(calculations=rows, gaps=gaps)
                    add(*row, [ref] if ref else [])
    if not rows:
        gaps.append("缺少可配對的同口徑價格、營收或兩季數值，暫不外推損益。")
    return dict(calculations=rows, gaps=gaps)
