"""V20 conditional flow bounds from a single, explicitly periodized statement.

Accepted examples:
    本月訂單需求 120 件，組裝產能 100 件，測試產能 80 件。
    Monthly demand 120 units, assembly capacity 100 units, test capacity 80 units.

No joining across sentences, dates or disclosures. No currency or profit inference.
"""

from datetime import datetime
import re

# Whole quantities only. Require a common finished-product unit, never mix raw
# input volume (e.g. wafers) and finished goods without an explicit conversion.
_NUM = r"(?:0|[1-9][0-9]{0,11}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3})"
_ZH = (
    re.compile(
        r"(本月|本週|本周|本季|本季度|本年|本年度|當月|當季|當週|當日|今日|每月|每週|每季|每日) *(?:訂單需求|客戶需求|訂單量|需求量|需求) *(?:為|是|:)? *"
        rf"({_NUM}) *(件|台|臺|套|批|顆)"
    ),
    re.compile(
        r"(組裝|裝配|測試|封裝|封測|製造|生產|檢驗|檢測|包裝|加工|運輸|出貨|交付|驗收) *(?:產能|能力|上限) *(?:為|是|:)? *"
        rf"({_NUM}) *(件|台|臺|套|批|顆)"
    ),
)
_EN = (
    re.compile(
        r"(daily|weekly|monthly|quarterly|annual|yearly|this (?:week|month|quarter|year)) "
        rf"(?:customer |order )?demand(?: is|:)? ({_NUM}) (units|pieces|lots)"
    ),
    re.compile(
        r"(assembly|production|manufacturing|testing|test|packaging|inspection|shipping|transport|delivery|acceptance)"
        rf" capacity(?: is|:)? ({_NUM}) (units|pieces|lots)"
    ),
)
_NORMALIZE = str.maketrans("，：０１２３４５６７８９", ",:0123456789")
# Do not split thousands separators.
_COMMA = re.compile(r", *(?=[^0-9 ])")


def _visible(row, cutoff):
    if row.get("kind") != "disclosure" or row.get("synthetic") is not False or not row.get("id"):
        return False
    if "published_at" not in row and "obtained_at" not in row:
        # Compact input from a prefiltered, visible evidence projection.
        return True
    try:
        start, obtained, end = (
            datetime.fromisoformat(t) for t in (row["published_at"], row["obtained_at"], cutoff)
        )
        return all(dt.tzinfo for dt in (start, obtained, end)) and start <= obtained <= end
    except (KeyError, ValueError, TypeError):
        return False


def _parse(sentence):
    parts = _COMMA.split(re.sub(r"\s+", " ", sentence.strip().translate(_NORMALIZE).lower()))
    if not 2 <= len(parts) <= 9:
        return None
    for demand, stage in (_ZH, _EN):
        first = demand.fullmatch(parts[0].strip())
        if not first:
            continue
        period, quantity, unit = first.groups()
        flow = {"需求": int(quantity.replace(",", ""))}
        for part in parts[1:]:
            item = stage.fullmatch(part.strip())
            if not item or item[3] != unit:
                return None
            name = {"testing": "test", "裝配": "組裝"}.get(item[1], item[1])
            if name in flow:
                return None
            flow[name] = int(item[2].replace(",", ""))
        return period, unit, flow


def _bound(period, unit, flow, ref):
    demand = flow["需求"]
    throughput = min(flow.values())
    binding = [k for k, v in flow.items() if v == throughput]
    next_binding = []
    unlock = 0
    if throughput < demand:
        if len(binding) == 1:
            # Increase only the tightest capacity. Nothing else may move.
            ceiling = min(v for k, v in flow.items() if k != binding[0])
            unlock = ceiling - throughput
            next_binding = [k for k, v in flow.items() if v == ceiling]
            note = f"只放寬{binding[0]}，最多增加 {ceiling} − {throughput} = {unlock} {unit}，接著受{'、'.join(next_binding)}限制。"
        else:
            note = "多個環節同時受限，只放寬其中一項無法提高上限。"
    else:
        note = "需求已達限制，只增加產能無法提高上限。"
    levels = "、".join(f"{k} {v}" for k, v in flow.items())
    return dict(
        period=period,
        unit=unit,
        stages=[dict(name=k, value=v) for k, v in flow.items()],
        binding=binding,
        next_binding=next_binding,
        throughput=throughput,
        unmet=demand - throughput,
        unlock=unlock,
        formula=f"可交付量上限 = min({levels}) = {throughput} {unit}。{note}",
        assumption=("" if ref else "輸入待核。")
        + "假設同期間、同一產品串行生產，各站以成品等值計，沒有庫存、外包或其他限制。上限不代表實際交付或獲利。",
        evidence_ids=[ref] if ref else [],
    )


def analyze(report):
    """Return up to four independent conditional bounds with local provenance."""
    sources = [
        (r["id"], r["quote"]) for r in report.get("evidence", []) if _visible(r, report.get("as_of"))
    ]
    rows = []
    for ref, text in sources or [(None, report.get("event_text", ""))]:
        # Newlines can separate the qualifier ("forecast") from the figures.
        # Only the intake wrapper can be removed.
        if ref is None:
            text = re.sub(r"^【(?:使用者貼上文字|上傳 PDF|公告網址)[^】]*】\s*", "", text)
        for sentence in re.split(r"。|\.(?![0-9])", text):
            parsed = _parse(sentence)
            if parsed:
                row = _bound(*parsed, ref)
                if row not in rows:
                    rows.append(row)
                    if len(rows) == 4:
                        return rows
    return rows
