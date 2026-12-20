"""Research overlays for Core 1.1. No I/O, settlement or ledger updates."""

from .. import analyst_v3
from . import inquiry, shadow, turns

DEFAULT_COST = 0.001
FIELDS = ("gross_pct", "cost_pct", "below_pct")
MECHANISMS = (
    "同樣營收下，售價或單位成本變化會影響毛利。",
    "同樣毛利下，營業費用率上升會壓低營業利益。",
    "營業利益不變時，稅負及其他淨調整仍會改變歸母獲利。",
)


def guard(valuation):
    """V10. Retain only the displacement supported by every V9 stress case."""
    base = {"published": False, "target": None, "weight": 0.0, "reference": None}
    if not valuation or valuation["status"] != "available":
        return base | {"status": valuation["status"] if valuation else "no_shares"}
    close = valuation["close"]
    base["reference"] = close
    band = valuation["band"]
    if not band:
        return base | {"status": "nonpositive_scenario"}
    lo, hi = band
    if lo <= close <= hi:
        return base | {"status": "disagree"}
    edge = lo if close < lo else hi
    point = valuation["prices"]["both"]
    return base | {
        "status": "scenario",
        "target": edge,
        "weight": (edge - close) / (point - close),
    }


def graph(row, period):
    """One-driver interventions at fixed revenue, shares and other rates."""
    cases = []
    for i, name in enumerate(inquiry.NAMES):
        base = row["base"][i]
        other = row["lastyear"][i]
        swing = inquiry.impact(row, i)
        cases.append(
            {
                "field": i,
                "node": FIELDS[i],
                "name": name,
                "mechanism": MECHANISMS[i],
                "base_pct": base,
                "prior_pct": other,
                "swing": swing,
                "alternative_eps": row["eps"] + swing,
                "threshold_pct": (base + other) / 2,
                "favors_prior": "above"
                if other > base
                else "below"
                if other < base
                else "tie",
                "breakeven_pct": base
                - inquiry.SIGNS[i] * 100 * row["eps"] / row["scale"],
                "question": f"{period} 的{name}會維持基準，還是接近去年同期？",
            }
        )
    return {
        "status": "research",
        "published": False,
        "period": period,
        "eps": row["eps"],
        "nodes": [
            "volume",
            "price",
            "unit_cost",
            "revenue",
            *FIELDS,
            "operating",
            "net",
            "eps",
        ],
        "edges": [
            ["volume", "revenue", "+"],
            ["price", "revenue", "+"],
            ["price", "gross_pct", "+"],
            ["unit_cost", "gross_pct", "-"],
            ["revenue", "operating", "gross_pct - cost_pct"],
            ["gross_pct", "operating", "+"],
            ["cost_pct", "operating", "-"],
            ["operating", "net", "+"],
            ["revenue", "net", "below_pct"],
            ["below_pct", "net", "+"],
            ["net", "eps", "+"],
        ],
        "cases": sorted(cases, key=lambda c: -abs(c["swing"])),
    }


def state(n, delta, cell):
    sign = 1 if delta > 1e-10 else -1 if delta < -1e-10 else 0
    return f"{n}/{sign}/{cell}"


def gate_key(first, field):
    moved = abs(first["after_eps"] - first["before_eps"]) >= 0.01
    return f"{int(moved)}/{field}"


def acquire(
    row, read, weights, budget, cost=DEFAULT_COST, policy="active", *, gate=None
):
    """Choose with features and a prior only. read(i) opens one archived ratio."""
    if (
        policy not in ("active", "static", "fixed", "impact")
        or type(budget) is not int
        or not 0 <= budget <= 5
        or isinstance(cost, bool)
        or not 0 <= cost <= 1000
    ):
        raise ValueError("invalid query configuration")
    left = [0, 1, 2]
    delta = 0.0
    steps = []
    stop = "budget"
    decision = None
    while left and len(steps) < budget:
        options = []
        for i in left:
            cell = inquiry.cell(row, i)
            key = (
                state(len(steps), delta, cell)
                if policy == "active"
                else state(0, 0, cell)
            )
            estimate = weights.get(key, {"gain": 0, "n": 0})
            options.append(
                dict(
                    field=i,
                    name=inquiry.NAMES[i],
                    state=key,
                    **estimate,
                    net_gain=estimate["gain"] - cost,
                )
            )
        if policy == "fixed":
            pick = options[0]
        elif policy == "impact":
            pick = max(options, key=lambda x: abs(inquiry.impact(row, x["field"])))
        else:
            pick = max(options, key=lambda x: x["net_gain"])
            if pick["net_gain"] <= 0:
                stop = "low_value"
                break
        if gate is not None and steps:
            key = gate_key(steps[0], pick["field"])
            stats = gate.get(key, {"issuers": 0, "lower": None})
            decision = {
                "key": key,
                "field": pick["field"],
                "name": pick["name"],
                **stats,
            }
            if (
                stats["issuers"] < 15
                or stats["lower"] is None
                or stats["lower"] <= cost
            ):
                stop = "insufficient_gain"
                break
        i = pick["field"]
        left.remove(i)
        answer = read(i)
        before = row["eps"] + delta
        delta += inquiry.revise(row, i, answer) - row["eps"]
        steps.append(
            dict(
                **pick,
                options=options,
                answer_pct=answer,
                before_eps=before,
                after_eps=row["eps"] + delta,
            )
        )
        if answer is None:
            stop = "missing"
            break
        if gate is not None and len(steps) == 2:
            stop = "two_checks"
            break
    else:
        if not left:
            stop = "complete"
    return {
        "status": stop,
        "published": False,
        "budget": budget,
        "cost": cost,
        "used": len(steps),
        "steps": steps,
        "initial_eps": row["eps"],
        "eps": row["eps"] + delta,
        "declined": options if stop in ("low_value", "insufficient_gain") else [],
        **({"continuation": decision} if gate is not None else {}),
    }


def review(data, report, history, budget, cost, *, gate=None):
    """Isolate the research baseline from the older statements used as answers."""
    packet = data.packet
    q = packet.quarters
    if len(q) > 4:
        short = data.model_copy(
            update={"packet": packet.model_copy(update={"quarters": q[-4:]})}
        )
        report = analyst_v3.forecast(short, history)
        report["v6_shadow"] = shadow.compare(short, report)
        report["turn_v7"] = turns.review(short, report)
    disabled = {
        "status": "skip",
        "published": False,
        "budget": budget,
        "cost": cost,
        "used": 0,
        "steps": [],
        "reason": report["turn_v7"]["status"],
    }
    if not report["shares_m"]:
        return {"status": "no_shares", "published": False, "cases": []}, disabled
    row = inquiry.features(
        q[-4:], report["v3"], report["v6_shadow"], report["shares_m"]
    )
    dag = graph(row, report["period"])
    dag["comparison_period"] = q[-4].period
    dag["source"] = q[-4].source
    dag["published_at"] = q[-4].published.isoformat()
    dag["cutoff"] = packet.as_of.isoformat()
    if disabled["reason"] != "research":
        return dag, disabled
    from .strategy_weights import WEIGHTS

    period = report["period"]
    target = str(int(period[:4]) - 2) + period[4:]
    filing = next(
        (x for x in q if x.period == target and x.published <= packet.as_of), None
    )

    def read(i):
        if filing is None:
            return None
        if i == 0:
            numerator = filing.gross_m
        elif i == 1:
            numerator = filing.gross_m - filing.operating_m
        else:
            numerator = filing.net_m - filing.operating_m
        return 100 * numerator / filing.revenue_m

    result = acquire(row, read, WEIGHTS, budget, cost, gate=gate)
    result.update(target=target, training_end="2025Q4")
    if filing and result["used"]:
        result.update(source=filing.source, published_at=filing.published.isoformat())
    return dag, result
