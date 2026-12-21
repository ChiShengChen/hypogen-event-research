"""Paired comparisons, at one unit per business. Keep prose and design separate."""

from statistics import fmean

from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r7.blind import ARMS
from research_app.active_contrasts import evaluate
from research_app.filing_experiments import choose, forecast, margin

from .policies import acquired, avg, certificates

LABELS = {"positive": "P", "nonpositive": "N", "unclear": "?", "unbounded": "U"}
LOSSES = {"mae", "false_certainty", "brier", "traffic_brier"}


def metrics(case, hidden, actions, answer):
    first = evaluate(acquired(case, hidden, actions[:1]), case["deploy"])
    end = evaluate(acquired(case, hidden, actions), case["deploy"])
    truth = hidden["truth"]
    labels = [LABELS[x["status"]] for x in end]
    valid = bool(answer)
    actual = int(hidden["gain"] > 0)
    return end, {
        **certificates(end, truth),
        "after_one": certificates(first, truth)["rate"],
        "status": sum(u == v for u, v in zip(labels, answer[:2], strict=True)) / 2
        if valid
        else 0,
        "false_certainty": sum(
            u != v and v in ("P", "N") for u, v in zip(labels, answer[:2], strict=True)
        )
        / 2
        if valid
        else 0,
        "mae": fmean(abs(answer[i + 2] - y) for i, y in enumerate(truth))
        if valid
        else None,
        "traffic_brier": (answer[4] / 100 - hidden["context"]) ** 2 if valid else 1,
        "brier": (answer[5] / 100 - actual) ** 2 if valid else 1,
        "direction": int((answer[5] > 50) == actual) if valid else 0,
    }


def program(c):
    readings = {}
    for _ in range(2):
        i = choose(c["history"], c["index"], readings)
        readings[i] = c["texts"][i - 1]["quote"]
    active = forecast(c["history"], readings)
    fixed = forecast(c["history"], {i: c["texts"][i - 1]["quote"] for i in (1, 2)})
    return {
        "choices": list(readings),
        "weight": active["weight"],
        "forecasts": {
            "zero": 0.0,
            "carry": active["carry"],
            "half": active["carry"] / 2,
            "fixed": fixed["estimate"],
            "active": active["estimate"],
        },
    }


def target(c, y):
    return margin(y["level"]) - margin(c["history"]["2025Q2"]["level"]) if y else None


def real(value, y):
    if y is None:
        return dict.fromkeys(["mae", "direction", "brier"])
    return {
        "mae": abs(value[0] - y) if value else None,
        "direction": int((value[0] > 0) == (y > 0)) if value else 0,
        "brier": (value[1] / 100 - int(y > 0)) ** 2 if value else 1,
    }


def transfer(records):
    scored = [x for x in records if x["target"] is not None]

    def err(row, k):
        return abs(row["forecasts"][k] - row["target"])

    return {
        "n": len(records),
        "scored": len(scored),
        "different_from_fixed": sum(set(x["choices"]) != {1, 2} for x in records),
        "different_estimate": sum(
            x["forecasts"]["active"] != x["forecasts"]["fixed"] for x in records
        ),
        "methods": {
            k: {
                "mae": avg(err(x, k) for x in scored),
                "direction": avg(
                    int((x["forecasts"][k] > 0) == (x["target"] > 0)) for x in scored
                ),
                "active_advantage": effect(
                    [round(err(x, k) - err(x, "active"), 12) for x in scored]
                )
                if k != "active"
                else None,
            }
            for k in records[0]["forecasts"]
        },
    }


def trace(k, answers, votes, case, hidden=None, y=None):
    row = {}
    for arm in ARMS:
        r = [w[arm][k] for w in answers]
        actions = [v[0] for v in r[:2] if v]
        result = None
        if hidden is not None:
            result, score = metrics(case, hidden, actions, r[2])
        else:
            score = real(r[2], y)
        reviews = [j[arm] for j in votes[k]]
        score["research"] = fmean(map(sum, reviews))
        row[arm] = {
            "actions": actions,
            "waves": r,
            "result": result,
            "score": score,
            "reviews": reviews,
            "complete": all(r),
        }
    return row


def paired(rows):
    keys = rows[0]["direct"]["score"]

    def summarize(a):
        return {
            "valid": sum(row[a]["complete"] for row in rows),
            "mean": {k: avg(row[a]["score"][k] for row in rows) for k in keys},
            "criteria": [
                avg(j[i] for row in rows for j in row[a]["reviews"]) for i in range(6)
            ],
            "judges": [
                avg(sum(row[a]["reviews"][i]) for row in rows) for i in range(2)
            ],
        }

    deltas = {}
    for k in keys:
        pairs = [
            (row["assisted"]["score"][k], row["direct"]["score"][k]) for row in rows
        ]
        values = [
            round((v - u) * (-1 if k in LOSSES else 1), 12)
            for v, u in pairs
            if v is not None and u is not None
        ]
        deltas[k] = effect(values)
    return {
        "n": len(rows),
        "both_valid": sum(all(row[a]["complete"] for a in ARMS) for row in rows),
        **{a: summarize(a) for a in ARMS},
        "advantage": deltas,
        "same_pair": sum(
            sorted(row["direct"]["actions"]) == sorted(row["assisted"]["actions"])
            for row in rows
        ),
    }
