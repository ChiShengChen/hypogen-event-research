"""Exploratory, post-origin reconciliation with issuer-provided quarterly revenue bridges."""

from .trial import read

# Sales contributions in percentage points, order Q2 25, Q3 25, Q1 26, Q2 26.
# volume, price (CHD includes mix), FX, portfolio change (entries/exits).
DISCLOSURES = {
    "CHD": [
        (0.8, -0.7, 0, -0.4),
        (4, -0.6, 0.2, 1.4),
        (5.3, -0.3, 1.1, -5.9),
        (4.3, 1.5, 0.4, -4.6),
    ],
    "CL": [(0, 2, -1, 0), (-1.5, 2.3, 1.2, 0), (1.1, 2.2, 5.1, 0), (0.9, 1.6, 2.4, 0)],
    "CROX": [
        (3.3, -0.6, 0.7, 0),
        (-11, 4.2, 0.6, 0),
        (-7.2, 3.2, 2.3, 0),
        (-1.2, 3.3, 0.6, 0),
    ],
}


def reconcile(rows):
    data = read("releases.json")
    out = []
    for ticker, series in DISCLOSURES.items():
        for j, (volume, price, fx, portfolio) in zip((0, 1, 3, 4), series, strict=True):
            panel = data[ticker]["rows"]
            last, now = panel[5 + j], panel[9 + j]
            growth = 100 * (now["sales"] / last["sales"] - 1)
            if abs(growth - volume - price - fx - portfolio) > 0.16:
                raise ValueError((ticker, j, growth))
            r = next(r for r in rows if r["symbol"] == ticker and r["i"] == 8 + j)
            # Diagnostic only. Report evidence AGAINST treating cost as volume or margin as price.
            volume_proxy = sum(
                w
                for w, y, c, i in r["atoms"]
                if c > 100 * last["cost"] / panel[8 + j]["sales"]
            )
            price_proxy = sum(
                w for w, y, c, i in r["atoms"] if c / y < last["cost"] / last["sales"]
            )
            out.append(
                dict(
                    key=ticker + str(j),
                    growth=growth,
                    volume=volume,
                    price=price,
                    fx=fx,
                    portfolio=portfolio,
                    cost_up=now["cost"] > last["cost"],
                    margin_up=now["cost"] / now["sales"] < last["cost"] / last["sales"],
                    p_cost=volume_proxy,
                    p_margin=price_proxy,
                )
            )
    return out
