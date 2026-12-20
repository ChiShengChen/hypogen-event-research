"""Two decisions over one hypothesis menu. Pure Python inference, no model calls."""

from math import isclose, isfinite, log
from statistics import mean

from .reasoning_rank import rank

NAMES = ("r1", "carry", "seasonal", "recent", "growth", "damped")
OBJECTIVES = ("hit", "error")
SCHEMA = "hypogen-dual-v1"


def describe(history, year, quarter):
    """Never infer the year from the latest input. Reject extra or missing statements."""
    if type(year) is not int or type(quarter) is not int or quarter not in (2, 3):
        raise ValueError("year and forecast quarter required")
    keys = [(y, q) for y in (year - 2, year - 1) for q in (1, 2, 3)] + [
        (year, j) for j in range(1, quarter)
    ]
    if set(history) != {f"{y}Q{q}" for y, q in keys}:
        raise ValueError("history must stop immediately before target")
    # R2 accepts positions relative to 2026. Remap only the year labels.
    normalized = {f"{2026 + y - year}Q{q}": history[f"{y}Q{q}"] for y, q in keys}
    menu = rank(normalized, quarter=quarter)
    p = history[f"{year - 1}Q{quarter - 1}"]
    last = history[f"{year}Q{quarter - 1}"]
    prior = history[f"{year - 1}Q{quarter}"]
    old = history[f"{year - 2}Q{quarter - 1}"]
    older = history[f"{year - 2}Q{quarter}"]
    base = prior["R"]

    def ratio(a, k):
        return a[k] / a["R"]

    x = {
        "quarter": quarter,
        "log_revenue": log(base),
        "annual": last["R"] / p["R"] - 1,
        "season": base / p["R"] - 1,
        "old_season": older["R"] / old["R"] - 1,
        "previous_annual": p["R"] / old["R"] - 1,
    }
    x["season_change"] = abs(x["season"] - x["old_season"])
    x["acceleration"] = x["annual"] - x["previous_annual"]
    for k in "CEO":
        x["current_" + k] = ratio(last, k)
        x["annual_" + k] = ratio(last, k) - ratio(p, k)
        x["season_" + k] = ratio(prior, k) - ratio(p, k)
        x["old_season_" + k] = ratio(older, k) - ratio(old, k)
    forecasts = {}
    for n in NAMES:
        card = menu["cards"][n]
        f = card["forecast"]
        forecasts[n] = f
        x[n + "_sales"] = f["R"] / base - 1
        x[n + "_margin"] = f["O"] / f["R"]
        x[n + "_past"] = mean(card["history"])
        x[n + "_stress"] = card["max_regret"]
    for k in "RO":
        vals = [a[k] / base for a in forecasts.values()]
        x["range_" + k] = max(vals) - min(vals)
    if not all(map(isfinite, x.values())):
        raise ValueError("nonfinite feature")
    return {"features": x, "forecasts": forecasts, "r2": menu["picks"], "base": base}


def estimates(forest, x, objective):
    """Every leaf stores aggregate conditional estimates, never a raw filing."""
    if objective not in OBJECTIVES or forest.get("objective") != objective:
        raise ValueError("objective mismatch")
    predictions = []
    for tree in forest["trees"]:
        node = tree
        while "field" in node:
            node = node["left" if x[node["field"]] <= node["threshold"] else "right"]
        values = node["values"]
        if len(values) != len(NAMES) or not all(isfinite(v) and v >= 0 for v in values):
            raise ValueError("invalid objective values")
        if objective == "hit" and not isclose(sum(values), 1.0, abs_tol=1e-8):
            raise ValueError("invalid win distribution")
        predictions.append(values)
    if not predictions:
        raise ValueError("empty forest")
    return {n: mean(v[i] for v in predictions) for i, n in enumerate(NAMES)}


def decide(model, record):
    if model["schema"] != SCHEMA or tuple(model["names"]) != NAMES:
        raise ValueError("model incompatible with menu")
    scores = {a: estimates(model[a], record["features"], a) for a in OBJECTIVES}
    wins, errors = scores["hit"], scores["error"]
    first = sorted(NAMES, key=lambda k: -wins[k])
    lowest = sorted(NAMES, key=errors.get)
    a, b = first[0], lowest[0]
    return {
        "picks": {"hit": a, "error": b},
        "different": a != b,
        "orders": {"hit": first, "error": lowest},
        "estimated_win_gain": wins[a] - wins[b],
        "estimated_loss_cost": errors[a] - errors[b],
        "candidates": {
            n: {
                "win_probability": wins[n],
                "expected_loss_pct": errors[n],
                "forecast": record["forecasts"][n],
            }
            for n in NAMES
        },
    }


def predict(model, history, year, quarter, *, objective="both"):
    """Specify hit, error or both. The default deliberately preserves both actions."""
    if objective not in (*OBJECTIVES, "both"):
        raise ValueError("choose hit, error or both")
    if year <= model["trained_through"]:
        raise ValueError("deployment year overlaps training")
    result = decide(model, describe(history, year, quarter))
    if objective != "both":
        return {
            "objective": objective,
            "name": result["picks"][objective],
            **result["candidates"][result["picks"][objective]],
        }
    return result
