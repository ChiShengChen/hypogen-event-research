"""V30. Check the original and intermediate filings against their own prior fiscal quarters."""

from decimal import Decimal as D
from statistics import median

from . import base_filing as filing
from .earnings_baseline import fmt
from .margin_persistence import fraction, operating

NOTICE = (
    " V30 各自向前找五年的同財季，至少三年才採用季節性判斷。"
    "申報科目與季節性修正取絕對值較大者，只調整一次。"
    "保留比例代表情境假設，無法確認一次性損益或永久轉型。"
)
TITLES = {"impairment": "減損", "disposal": "處分損益", "discontinued": "停業部門損益"}
DRIVERS = {"gross": "毛利率", "expense": "營業費用率", "other": "營業外損益、稅負與其他差額"}


def previous_years(book, quarter):
    """At most one observation per lag. Skip ambiguous lags and late filings."""
    found = []
    for lag in range(1, 6):
        matches = [
            q
            for q in book.quarters
            if q.fp == quarter.fp
            and q.filed < quarter.filed
            and abs((quarter.end - q.end).days - 365 * lag) <= 15
        ]
        if len(matches) == 1:
            found.append(matches[0])
    return found


def net(q):
    return q.net / q.revenue


def profile(book, q):
    earlier = previous_years(book, q)
    info = book.source(q) | dict(
        enough=len(earlier) >= 3,
        references=[book.source(r) | dict(margin=fmt(net(r)), operating=fmt(operating(r))) for r in earlier],
    )
    if not info["enough"]:
        return info, None
    center = median(net(r) for r in earlier)
    op = median(operating(r) for r in earlier)
    mad = median(abs(net(r) - center) for r in earlier)
    width = max(D(".03"), D("4.4478") * mad)
    info.update(median=fmt(center), operating=fmt(op), low=fmt(center - width), high=fmt(center + width))
    return info, (center, op, width)


def bridge(book, base):
    """Exact additive decomposition against one earlier same-FP filing, independent of the gate."""
    years = previous_years(book, base)
    if not years:
        return None
    other = years[0]
    gross = base.gross / base.revenue - other.gross / other.revenue
    op = operating(base) - operating(other)
    change = net(base) - net(other)
    # Positive expense contribution means a decline in the expense ratio.
    effects = dict(gross=gross, expense=op - gross, other=change - op)
    driver = max(effects, key=lambda k: abs(effects[k]))
    return dict(
        reference=book.source(other),
        net_change=fmt(change),
        operating_change=fmt(op),
        contributions={k: fmt(v) for k, v in effects.items()},
        largest=driver if effects[driver] else None,
    )


def evidence(audit):
    tag = audit["selected"]
    if tag is None:
        return None
    kind = (
        "impairment"
        if tag in filing.CHARGES
        else "discontinued"
        if tag == filing.DISCONTINUED
        else "disposal"
    )
    return dict(kind=kind, tag=tag, effect_eps=audit["items"][tag]["effect_eps"])


def question(issuer, base, edge, side, item, change, same):
    direction = "高於" if side > 0 else "低於"
    start = f"{issuer} 的下一個 {base.fp} 淨利率會{direction} {fmt(edge * 100)}% 嗎？"
    if item:
        return (
            start
            + f"去年同期的{TITLES[item['kind']]}估計影響每股 {item['effect_eps']} 美元。新一期有無同類科目，金額多少？"
        )
    if same["enough"]:
        start += f"歷年同財季淨利率中位數為 {fmt(D(same['median']) * 100)}%。"
    if change and change["largest"]:
        driver = DRIVERS[change["largest"]]
        start += f"基準季與 {change['reference']['period_end']} 相比，{driver}對淨利率差異的影響最大。這項變化會延續嗎？"
    else:
        start += "請分別核對毛利率、營業費用率和營業外損益。"
    return start


def assess(book, event, base, history, bounds, move, retained, capped, audit):
    same, reference = profile(book, base)
    change = bridge(book, base)
    item = evidence(audit)
    state = dict(
        base=same,
        bridge=change,
        component=item,
        intervening=[],
        retained=None,
        status=audit["persistence"]["status"],
        reason=audit["persistence"]["reason"],
    )
    if retained is None:
        return state, "0", "0", "0"

    m = net(base)
    edge = min(bounds[1], max(bounds[0], m))
    excess = abs(m - edge)
    side = 1 if m > edge else -1
    center = median(operating(q) for q in history)
    recurring = D(0)
    if reference:
        base_net, base_op, _ = reference
        recurring = min(
            fraction(base_net, edge, excess, side), fraction(base_op, center, excess / D(".79"), side)
        )

    later = sorted(
        (q for q in book.quarters if base.end < q.end < event.end and base.filed < q.filed < event.filed),
        key=lambda q: q.end,
    )
    net_parts, op_parts = [], []
    for q in later:
        info, ref = profile(book, q)
        state["intervening"].append(info)
        if ref:
            level, op, width = ref
            n = fraction(net(q), level + side * width, excess, side)
            o = fraction(operating(q), op, excess / D(".79"), side)
            info.update(net_support=fmt(n), operating_support=fmt(o))
            net_parts.append(n)
            op_parts.append(o)
    complete = bool(later) and len(net_parts) == len(later)
    continuation = min(retained, median(net_parts), median(op_parts)) if complete else retained
    share = max(recurring, continuation)
    season = (1 - share) * move
    tag_only = max((1 - retained) * move, capped, key=abs)
    final = max(season, capped, key=abs)
    if abs(capped) > abs(season):
        status, reason = "component", f"同一份申報的{TITLES[item['kind']]}支持更大修正，依科目金額調整"
    elif recurring > continuation:
        status, reason = "recurring", "歷年同財季已有同方向的淨利率與營業利益率偏移，保留可重現的部分"
    elif continuation < retained:
        status, reason = "seasonal_limit", "中間季與歷年同財季相比，支持延續的異常幅度較小"
    elif not complete or not reference:
        status, reason = "limited", "部分同財季資料不足，未改變 V29 的修正"
    else:
        status, reason = "unchanged", "同財季比較與申報科目均未改變 V29 的修正"
    state.update(
        status=status,
        reason=reason,
        recurring=fmt(recurring) if reference else None,
        complete=complete,
        continuation=fmt(continuation),
        season_only_retained=fmt(share),
        retained=fmt(1 - final / move),
        component_binds=abs(capped) > abs(season),
        question=question(book.issuer, base, edge, side, item, change, same),
    )
    return state, fmt(season), fmt(tag_only), fmt(final)
