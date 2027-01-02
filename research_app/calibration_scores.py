"""Shared five-bin diagnostics for Unified checks and operating forecasts."""

from collections import defaultdict
from math import fsum, log

BINS = 5


def _bin(p):
    return min(BINS - 1, int(BINS * p))


def scores(pairs):
    if not pairs:
        return {"brier": None, "log_loss": None, "ece": None}
    n = len(pairs)
    errors = defaultdict(list)
    for p, y in pairs:
        errors[_bin(p)].append(p - y)
    return {
        "brier": fsum((p - y) ** 2 for p, y in pairs) / n,
        "log_loss": -fsum(log(max(1e-15, p if y else 1 - p)) for p, y in pairs) / n,
        "ece": fsum(abs(fsum(v)) for v in errors.values()) / n,
    }
