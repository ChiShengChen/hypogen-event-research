"""Reproduce a claim's upper and lower limits from acquired readings only."""

from math import isclose, isfinite

from .active_contrasts import evaluate

LABELS = {"positive": "P", "nonpositive": "N", "unclear": "?", "unbounded": "U"}


def path(rows, start, end, expected):
    """Independent shortest path witness. Negative indices mean reverse the reading."""
    shortest = {start: (0, [])}
    for _ in range(15):
        updated = dict(shortest)
        for i, (a, b, y, error) in enumerate(rows, 1):
            for src, dst, cost, index in [(a, b, y + error, i), (b, a, error - y, -i)]:
                if src not in shortest:
                    continue
                d, steps = shortest[src]
                if dst not in updated or d + cost < updated[dst][0]:
                    updated[dst] = (d + cost, steps + [index])
        if shortest == updated:
            break
        shortest = updated
    if end not in shortest or not isclose(shortest[end][0], expected, abs_tol=1e-8):
        raise ValueError("unverified path")
    return shortest[end][1]


def review(observed, deploy, statuses, points):
    """Keep unsupported guesses explicit. For a violated bound, suggest its midpoint."""
    if len(statuses) != 2 or any(s not in LABELS.values() for s in statuses):
        raise ValueError("two status labels required")
    if len(points) != 2 or any(
        type(p) not in (int, float) or not isfinite(p) for p in points
    ):
        raise ValueError("two finite estimates required")
    result = []
    for i, b in enumerate(evaluate(observed, deploy)):
        intervals = b["interval"]
        witness = None
        supported = None
        suggested = points[i]
        if intervals is not None:
            lo, hi = intervals
            a, c = (x + str(i) for x in deploy)
            witness = {
                "lower": [-k for k in reversed(path(observed, c, a, -lo))],
                "upper": path(observed, a, c, hi),
            }
            supported = lo <= points[i] <= hi
            if not supported:
                suggested = (lo + hi) / 2
        status = LABELS[b["status"]]
        result.append(
            {
                "interval": intervals,
                "status": status,
                "paths": witness,
                "status_conflict": statuses[i] != status,
                "original": points[i],
                "within": supported,
                "suggested": suggested,
                "extrapolation": intervals is None,
            }
        )
    return result
