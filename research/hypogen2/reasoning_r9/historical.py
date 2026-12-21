"""Historical growth replay. No latent labels or calibrated causal claims for filings."""

from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r7.blind import ARMS
from research_app.mechanism_distribution import filing_forecast
from research_app.mechanism_study import begin

from .evaluation import arm_summary, avg, compare, direction, forecast, ratings


def prepare(cs):
    if len(cs) != 85 or len({c["cik"] for c in cs}) != 85:
        raise ValueError("changed historical roster")
    return [
        {
            "id": f"R{i:02}",
            "cik": c["cik"],
            "base": c["history"]["2025Q2"]["level"]["R"],
            "model": filing_forecast(c["history"], [begin(c)["first"]["quote"]]),
        }
        for i, c in enumerate(cs[32:], 1)
    ]


def score(rows, targets, responses, votes):
    if set(targets) != {r["cik"] for r in rows}:
        raise ValueError("missing target audit")
    records = []
    for r in rows:
        k = r["id"]
        target = targets[r["cik"]]
        if not r["base"] > 0:
            raise ValueError("bad base")
        y = 100 * (target["level"]["R"] / r["base"] - 1) if target else None
        g = r["model"]["carry_pct"]
        r.update({"actual": y, "metrics": forecast(y, r["model"]["q"])})
        if y is not None:
            r.update(
                {
                    "zero": abs(y),
                    "carry": abs(g - y),
                    "carry_direction": int(direction(g) == direction(y)),
                }
            )
        if k in responses["direct"]:
            record = {"id": k, "block": k}
            for a in ARMS:
                z = responses[a][k]
                record[a] = {
                    **forecast(y, z["final"][:3] if z else None),
                    **ratings(votes[k], a),
                }
            records.append(record)
    if len(records) != 16:
        raise ValueError("wrong blind panel")
    eligible = [r for r in rows if r["actual"] is not None]
    stats = arm_summary([r["metrics"] for r in rows], False)
    stats.update(
        {
            "zero_mae": avg(r["zero"] for r in eligible),
            "carry_mae": avg(r["carry"] for r in eligible),
            "carry_direction": avg(r["carry_direction"] for r in eligible),
            "gain_over_carry": effect(
                [r["carry"] - r["metrics"]["mae"] for r in eligible]
            ),
        }
    )
    return {"machine": stats, "blind": compare(records, False)}, records
