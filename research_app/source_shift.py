"""Closed-day sequential monitoring with a dependence-aware fallback."""

from math import exp, log

from .source_dependence import audit


def monitor(closed, reports, *, warm=12, window=6):
    if (
        not isinstance(closed, str)
        or type(warm) != int
        or type(window) != int
        or warm < 6
        or window < 1
        or len(closed) < warm + window
    ):
        raise ValueError("insufficient closed audits")
    frozen = audit(closed, reports)
    early = audit(closed[:warm], {k: v[: warm + 1] for k, v in reports.items()})
    names = sorted(reports)
    pair = early["suspected"]
    weights = {k: 0.5 if k in pair else 1.0 for k in names}

    def daily(i):
        return sum(weights[k] * (reports[k][i] == closed[i]) for k in names) / sum(
            weights.values()
        )

    baseline = sum(map(daily, range(warm))) / warm
    recent = [daily(i) for i in range(len(closed) - window, len(closed))]
    rate = sum(recent) / window
    alert = baseline - rate >= 0.22 and rate <= 0.5
    has_evidence = (
        alert and rate < 0.4 and sum(x < 0.5 for x in recent) >= window * 0.66
    )
    score = 0.0
    for k in names:
        skill = (
            sum(
                reports[k][i] == closed[i]
                for i in range(len(closed) - window, len(closed))
            )
            + 2
        ) / (window + 4)
        score += (
            weights[k] * (1 if reports[k][-1] == "1" else -1) * log(skill / (1 - skill))
        )
    p = frozen["probability"]
    if alert:
        p = 1 / (1 + exp(-max(-20, min(20, score)))) if has_evidence else 0.5
    return {
        "previous": baseline,
        "recent": rate,
        "alert": alert,
        "mode": "reestimate" if has_evidence else "defer" if alert else "historical",
        "probability": p,
        "historical": frozen["probability"],
        "suspected": frozen["suspected"],
    }
