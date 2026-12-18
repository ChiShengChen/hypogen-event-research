"""V29. Retain only the prior-year net-margin departure supported by intermediate filings."""

from decimal import Decimal as D
from statistics import median

from .earnings_baseline import fmt

NOTICE = (
    " V29 只比較基準季與事件季之間已公布的單季損益。保留比例是異常幅度的試算權重，"
    "不能當成持續機率或永久改變的證明。無中間季時取原估和淨利率修正的中點。"
)
REASONS = {
    "history": "可比季度不足四季，維持原估",
    "inside": "基準淨利率在歷史範圍內，維持原估",
    "unknown": "缺可核對的中間季，兩種估計各取一半",
    "receded": "中間季淨利率已離開原先異常的一側，採用完整修正",
    "unsupported": "營業利益率未同時支持兩期異常，採用完整修正",
    "partial": "只有部分異常獲得兩期營業利益率及中間季淨利率支持",
    "persistent": "中間季仍支持全部異常幅度，維持原估",
}


def operating(q):
    return q.operating_income / q.revenue


def fraction(margin, edge, excess, side):
    """Bound the signed distance from the same historical edge in units of the base anomaly."""
    return max(D(0), min(D(1), side * (margin - edge) / excess))


def assess(book, event, base, history, bounds, shift):
    state, delta, _ = evaluate(book, event, base, history, bounds, shift)
    return state, delta


def evaluate(book, event, base, history, bounds, shift):
    """The selector sees only event dates, uniformly for the paid and no-extra paths."""
    state = {"status": "history" if bounds is None else "inside", "retained": None, "intervening": []}
    if not shift:
        state["reason"] = REASONS[state["status"]]
        return state, "0", None

    low, high = bounds
    m = base.net / base.revenue
    edge = min(high, max(low, m))
    side = 1 if m > edge else -1
    excess = abs(m - edge)
    center = median(operating(q) for q in history)
    later = sorted(
        (q for q in book.quarters if base.end < q.end < event.end and base.filed < q.filed < event.filed),
        key=lambda q: q.end,
    )
    state.update(
        side=side,
        edge=fmt(edge),
        excess=fmt(excess),
        operating_center=fmt(center),
        base_operating=fmt(operating(base)),
        intervening=[
            book.source(q) | {"margin": fmt(q.net / q.revenue), "operating_margin": fmt(operating(q))}
            for q in later
        ],
    )
    if not later:
        state["status"] = "unknown"
        retain = D(".5")
    else:
        net = median(q.net / q.revenue for q in later)
        op = median(operating(q) for q in later)
        parts = {
            "net": fraction(net, edge, excess, side),
            "base_operating": fraction(operating(base), center, excess / D(".79"), side),
            "later_operating": fraction(op, center, excess / D(".79"), side),
        }
        retain = min(parts.values())
        if not parts["net"]:
            state["status"] = "receded"
        elif not retain:
            state["status"] = "unsupported"
        elif retain == 1:
            state["status"] = "persistent"
        else:
            state["status"] = "partial"
        state.update(
            later_margin=fmt(net),
            later_operating=fmt(op),
            support={k: fmt(v) for k, v in parts.items()},
            same_side=side * (net - edge) > 0,
        )
    direction = "高於" if side > 0 else "低於"
    state.update(
        retained=fmt(retain),
        reason=REASONS[state["status"]],
        question=f"{book.issuer} 下一季淨利率會再度{direction} {fmt(edge * 100)}% 嗎？"
        f"核對營業利益率是否也{direction}歷史中位數 {fmt(center * 100)}%，並分開查看營業外損益與稅負。",
    )
    return state, fmt((1 - retain) * shift), retain
