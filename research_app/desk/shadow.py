"""Frozen, non-promoting comparison on the exact inputs of the reviewed report."""

from statistics import median

from .. import analyst_numbers, analyst_v2


def compare(data, report):
    p = data.packet
    f = report["v3"]
    previous, seasonal = p.quarters[-1], p.quarters[-4]
    anchors = [100 * q.gross_m / q.revenue_m for q in (previous, seasonal)]
    actual_months = sorted(o.month for o in p.sales.observations)
    if not report["shares_m"] or f["eps"] is None:
        reason = "missing_shares"
    elif actual_months != list(p.sales.brief.query_dates):
        reason = "months"
    elif p.guide is not None or any(
        e.field in ("gross_pct", "unit_cost_ratio") for e in data.evidence
    ):
        reason = "guidance"
    else:
        reason = None
    gm = f["gross_pct"] if reason else median([f["gross_pct"], *anchors])
    changed = gm != f["gross_pct"]
    eps = f["eps"]
    if changed:
        eps = analyst_numbers.income(
            f["period"],
            f["revenue_m"],
            (gm, f["cost_pct"], f["below_pct"]),
            report["shares_m"],
        )["eps"]
    return {
        "version": "6.0-median10",
        "reason": reason,
        "applied": changed,
        "previous_pct": anchors[0],
        "seasonal_pct": anchors[1],
        "gross_pct": gm,
        "eps": eps,
        "delta": eps - f["eps"] if eps is not None else None,
        "crossing": analyst_v2.transition(previous.eps, eps),
        "published": False,
    }
