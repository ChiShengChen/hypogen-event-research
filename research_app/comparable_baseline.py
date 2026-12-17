"""V28. Compare the prior-year net margin to other filed quarters after V27.9 stops."""

from decimal import Decimal as D
from decimal import localcontext
from statistics import median

from . import base_filing as filing
from . import margin_persistence, seasonal_baseline
from .earnings_baseline import fmt
from .enrichment import digest

NOTICE = (
    " 基準檢查只調整最後的 EPS 試算，不改動查證順序或申報實績。"
    "淨利率異常未必是一次性損益。減損和處分按 79% 估計稅後影響，停業採每股原值，重疊科目不加總。"
    "附件來自使用者提供的歷史資料，系統核對期別與來源欄位，不連線驗證原檔。"
)
REASONS = {
    "history": "其他可比季度不足四季",
    "inside": "基準淨利率在歷史範圍內",
    "missing": "未提供這家公司的基準科目",
    "ambiguous": "單季稀釋 EPS 無法唯一核對",
    "small": "未取得符合門檻的單季特殊損益",
    "mixed": "重大科目方向相反，暫不調整",
    "opposite": "重大科目無法解釋淨利率偏離的方向",
    "matched": "淨利率超出範圍且有同向申報科目",
}


def components(record, base):
    """Signed estimated contributions to the *reported* base, before any reversal."""
    impacts = {}
    items = {}
    for tag in filing.TAGS:
        if record is None or tag not in record.facts:
            continue
        value = record.facts[tag]
        if tag == filing.DISCONTINUED:
            impact = value
        else:
            impact = value * D(".79") / base.shares
            if tag in filing.CHARGES:
                impact = -impact
        material = abs(impact) * base.shares >= base.revenue * D(".01")
        items[tag] = dict(value=fmt(value), unit=filing.unit(tag), effect_eps=fmt(impact), material=material)
        if material:
            impacts[tag] = impact
    return items, impacts


def match(move, record, impacts):
    """Veto conflicting material signs. Use at most one impact, even for nested tags."""
    if move is None:
        return "history", None, D(0)
    if not move:
        return "inside", None, D(0)
    if not record:
        return "missing", None, D(0)
    if record.start is None:
        return "ambiguous", None, D(0)
    if not impacts:
        return "small", None, D(0)
    if len({x > 0 for x in impacts.values()}) != 1:
        return "mixed", None, D(0)
    tag = max(impacts, key=lambda key: abs(impacts[key]))
    if impacts[tag] * move >= 0:
        return "opposite", None, D(0)
    return "matched", tag, min(move, -impacts[tag], key=abs)


def check(book, event, base, record, *, adaptive=False, seasonal=False):
    """Exclude the event, the base itself and every filing unavailable before the event."""
    if record:
        record.validate_source(book, base)
    history = sorted(
        (q for q in book.quarters if q.end < event.end and q.filed < event.filed and q.end != base.end),
        key=lambda q: q.end,
    )[-8:]
    margins = [q.net / q.revenue for q in history]
    m = base.net / base.revenue
    move = band = bounds = None
    if len(history) >= 4:
        center = median(margins)
        mad = median(abs(x - center) for x in margins)
        width = max(D(".03"), D("4.4478") * mad)
        bounds = low, high = center - width, center + width
        band = dict(center=fmt(center), mad=fmt(mad), low=fmt(low), high=fmt(high))
        move = (max(low, min(m, high)) - m) * base.revenue / base.shares
    items, impacts = components(record, base)
    status, selected, capped = match(move, record, impacts)
    audit = dict(
        base=book.source(base)
        | dict(
            accession=base.accession,
            eps=fmt(base.eps),
            net=fmt(base.net),
            sales=fmt(base.revenue),
            shares=fmt(base.shares),
        ),
        margin=fmt(m),
        references=[
            dict(end=q.end.isoformat(), filed=q.filed.isoformat(), margin=fmt(x))
            for q, x in zip(history, margins)
        ],
        band=band,
        status=status,
        reason=REASONS[status],
        material_floor_eps=fmt(D(".01") * base.revenue / base.shares),
        raw_sha256=record.raw_sha256 if record else None,
        start=record.start.isoformat() if record and record.start else None,
        rejected=record.rejected if record else [],
        items=items,
        selected=selected,
        statistical_delta=fmt(move or D(0)),
        tagged_delta=fmt(capped),
    )
    if adaptive or seasonal:
        state, delta, retained = margin_persistence.evaluate(book, event, base, history, bounds, move)
        audit.update(persistence=state, adaptive_delta=delta)
        if seasonal:
            detail, season_only, tag_floor, combined = seasonal_baseline.assess(
                book, event, base, history, bounds, move, retained, capped, audit
            )
            audit.update(
                seasonality=detail,
                season_only_delta=season_only,
                tag_floor_delta=tag_floor,
                seasonal_delta=combined,
            )
    return audit


def no_extra(result, row, shift):
    """Replay the initial fallback stored *before* any follow-up. No reader or new observation."""
    paid = row["followups"]
    action = result["steps"][paid[0] - 1]["fallback"] if paid else row["decision"]
    alternative = D(action["eps"]) + D(shift)
    return {
        "action": action["action"],
        "before_baseline": action["eps"],
        "eps": fmt(alternative),
        "extra_attempts": len(paid),
        "effect_eps": fmt(D(row["eps"]) - alternative),
    }


def apply(result, batch, readers):
    """Keep the original final action intact. A separate sensitivity changes the level only once."""
    mode = batch.baseline_mode
    seasonal = mode == "seasonal"
    adaptive = mode in ("adaptive", "seasonal")
    scenarios = ["statistical", "tagged"]
    if adaptive:
        scenarios.append("adaptive")
    if seasonal:
        scenarios.extend(["season_only", "tag_floor", "seasonal"])
    with localcontext() as ctx:
        ctx.prec = 60
        for book in batch.snapshots:
            key = book.issuer
            reader = readers[key]
            row = result["cases"][key]
            audit = check(
                book,
                reader.event,
                reader.base,
                batch.base_filings.get(key),
                adaptive=adaptive,
                seasonal=seasonal,
            )
            audit["original_eps"] = row["eps"]
            for name in scenarios:
                audit[name + "_eps"] = fmt(D(row["eps"]) + D(audit[name + "_delta"]))
            row.update(baseline=audit, eps=audit[mode + "_eps"])
            if batch.compare_reuse:
                row["no_extra"] = no_extra(result, row, audit[mode + "_delta"])
    audits = {k: v["baseline"] for k, v in result["cases"].items()}
    result.update(
        version="30" if seasonal else "29" if adaptive else "28",
        baseline_mode=mode,
        baseline_fingerprint=digest(dict(mode=mode, cases=audits)),
        outliers=sum(a["statistical_delta"] != "0" for a in audits.values()),
        adjusted=sum(a[mode + "_delta"] != "0" for a in audits.values()),
        supplied=len(batch.base_filings),
        notice=result["notice"]
        + NOTICE
        + (seasonal_baseline.NOTICE if seasonal else margin_persistence.NOTICE if adaptive else ""),
    )
    return result
