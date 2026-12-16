"""Reconcile EPS to accounting components, leaving identification to separate direct evidence."""

from decimal import Decimal as D
from decimal import localcontext

from .earnings_baseline import fmt


def explain(rows, tax_rate, shares, residuals=None, product=None):
    """Use starting unit margin for volume, ending volume for price and cost. Round only display values."""
    with localcontext() as ctx:
        ctx.prec = 60
        scale = (1 - D(tax_rate)) / D(shares)

        def delta(key):
            end = residuals[key]["actual"] if residuals else rows[key]["revised"]
            return D(end) - D(rows[key]["baseline"])

        if product:
            old, new = product
            effects = {
                "volume": (new.recognized - old.recognized) * (old.net_price - old.unit_cogs),
                "price": new.recognized * (new.net_price - old.net_price),
                "unit_cost": new.recognized * (old.unit_cogs - new.unit_cogs),
            }
        else:
            sales = delta("revenue") * D(rows["gross_profit"]["baseline"]) / D(rows["revenue"]["baseline"])
            effects = {"sales": sales, "margin": delta("gross_profit") - sales}
        effects["expense"] = -delta("opex")
        result = {k: fmt(v * scale) for k, v in effects.items()}
        result["other"] = fmt(delta("eps") - sum(D(x) for x in result.values()))
        return {"parts": result, "delta": fmt(delta("eps"))}


def accounting(record):
    """Read previously stored active forecasts without rerunning, revising or scoring their hypotheses."""
    f = record["forecast"]
    if not f.get("rows") or not f.get("inputs"):
        return None
    args = (f["rows"], f["inputs"]["tax_rate"], f["inputs"]["diluted_shares"])
    forecast = explain(*args)
    actual = explain(*args, record["actual"]["residuals"]) if record.get("actual") else None
    opposite = []
    if actual:
        opposite = [
            k for k in ("sales", "margin", "expense") if D(forecast["parts"][k]) * D(actual["parts"][k]) < 0
        ]
    return {
        "id": record["id"],
        "issuer": f["issuer"],
        "period": f["period_end"] or f["quarter"],
        "version": f["version"],
        "purpose": f["purpose"],
        "share_review": f.get("share_basis", {}).get("review", False),
        "forecast": forecast,
        "actual": actual,
        "opposite": opposite,
    }
