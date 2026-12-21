"""Audit anonymous binary witnesses against closed historical labels only."""

from itertools import combinations
from math import exp, log


def audit(closed, reports, *, deduplicate=True, learn=True):
    names = sorted(reports)
    n = len(closed)
    if (
        n < 6
        or len(names) < 2
        or set(closed) - set("01")
        or any(len(reports[k]) != n + 1 or set(reports[k]) - set("01") for k in names)
    ):
        raise ValueError("expected closed observations followed by one pending report")
    missed = {k: {i for i, v in enumerate(closed) if v != reports[k][i]} for k in names}
    accuracy = {k: (n - len(missed[k]) + 2) / (n + 4) for k in names}
    overlaps = []
    for a, b in combinations(names, 2):
        x, y = missed[a], missed[b]
        shared = len(x & y)
        mismatches = len(x ^ y)
        # Excess joint errors under the product of empirical marginal rates.
        excess = shared - len(x) * len(y) / n
        strength = excess / (1 + mismatches)
        overlaps.append((strength, shared, -mismatches, a, b))
    strength, shared, neg, a, b = max(overlaps)
    pair = [a, b] if shared >= 2 and -neg <= max(2, n // 6) and strength >= 0.45 else []
    votes = {}
    for k in names:
        p = accuracy[k] if learn else 0.65
        # A poor track record discounts a report. No assumption of deliberate inversion.
        p = max(0.5, min(0.92, p))
        votes[k] = (
            (1 if reports[k][-1] == "1" else -1)
            * log(p / (1 - p))
            / (2 if deduplicate and k in pair else 1)
        )
    score = sum(votes.values())
    return {
        "accuracy": accuracy,
        "suspected": pair,
        "common_errors": shared,
        "disagreements": -neg,
        "contribution": votes,
        "probability": 1 / (1 + exp(-max(-30, min(30, score)))),
    }
