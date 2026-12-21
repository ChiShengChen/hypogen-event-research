"""Budgeted selection of matched measurements without reading their outcomes."""

from itertools import combinations
from math import isfinite

import numpy as np


def _node(x):
    if not isinstance(x, str) or len(x) != 4 or set(x) - set("01"):
        raise ValueError("expected a four-switch setting")
    return int(x, 2)


def _edge(left, right):
    if (
        len(left) != 5
        or len(right) != 5
        or left[4] != right[4]
        or left[-1] not in "01"
        or left == right
    ):
        raise ValueError("invalid paired design")
    return int(left[4]), _node(left[:4]), _node(right[:4])


def _closure(matrix):
    for k in range(16):
        matrix = np.minimum(matrix, matrix[:, :, k, None] + matrix[:, None, k, :])
    return matrix


def _finite(x):
    return type(x) in (int, float) and isfinite(x)


def constraints(observed):
    d = np.full((2, 16, 16), np.inf)
    for s in d:
        np.fill_diagonal(s, 0.0)
    for left, right, y, limit in observed:
        z, i, j = _edge(left, right)
        if not _finite(y) or not _finite(limit) or limit < 0:
            raise ValueError("invalid measurement")
        d[z, i, j] = min(d[z, i, j], y + limit)
        d[z, j, i] = min(d[z, j, i], limit - y)
    d = _closure(d)
    if np.min(np.diagonal(d, axis1=1, axis2=2)) < -1e-8:
        raise ValueError("contradictory experimental bounds")
    return d


def describe(d, start, end):
    i, j = _node(start), _node(end)
    if i == j:
        raise ValueError("empty intervention")
    out = []
    for z in (0, 1):
        if not np.isfinite(d[z, i, j]):
            out.append({"status": "unbounded", "interval": None, "sign": None})
            continue
        lo, hi = -float(d[z, j, i]), float(d[z, i, j])
        sign = 1 if lo > 0 else 0 if hi <= 0 else None
        out.append(
            {
                "status": "positive"
                if sign == 1
                else "nonpositive"
                if sign == 0
                else "unclear",
                "interval": [lo, hi],
                "sign": sign,
            }
        )
    return out


def evaluate(observed, deploy):
    return describe(constraints(observed), *deploy)


def _add(r, edge):
    z, i, j, c = edge
    out = r.copy()
    m = out[z]
    out[z] = np.minimum(
        m, c + np.minimum(m[:, i, None] + m[None, j, :], m[:, j, None] + m[None, i, :])
    )
    return out


def plan(observed, menu, deploy, *, used=(), budget=2, p_high=0.5):
    """Look ahead up to two experiments. Replan after each measured contrast.

    The half-width matrix is a metric on each connected component. For a new
    edge of known error c the updated shortest route is a conservative bound
    on half-width for every feasible response. No expectations over labels.
    """
    if (
        type(budget) != int
        or budget not in (1, 2)
        or not 0 <= p_high <= 1
        or len(menu) > 32
    ):
        raise ValueError("invalid budget, menu, or context probability")
    if any(type(k) != int or not 1 <= k <= len(menu) for k in used) or len(
        set(used)
    ) != len(used):
        raise ValueError("invalid previously tested items")
    options = {}
    for k, (left, right, limit) in enumerate(menu, 1):
        if not _finite(limit) or limit < 0:
            raise ValueError("invalid error budget")
        if k not in used:
            options[k] = (*_edge(left, right), limit)
    if len(options) < budget:
        raise ValueError("not enough tests")
    d = constraints(observed)
    before = describe(d, *deploy)
    r = (d + d.transpose(0, 2, 1)) / 2
    i, j = map(_node, deploy)
    weights = (1 - p_high, p_high)

    def score(m):
        values = m[:, i, j]
        # Once a sign is certified, extra precision on that context is secondary.
        priority = sum(
            (1 + w) / (1 + x)
            for x, w, s in zip(values, weights, before, strict=True)
            if s["sign"] is None
        )
        return (
            float(priority),
            int(np.isfinite(values).sum()),
            float(sum(1 / (1 + x) for x in values)),
        )

    singles = {k: _add(r, row) for k, row in options.items()}
    instant = {k: score(m) for k, m in singles.items()}
    ranking = []
    for group in combinations(options, budget):
        m = singles[group[0]]
        if budget == 2:
            m = _add(m, options[group[1]])
        order = sorted(group, key=lambda k: (instant[k], -k), reverse=True)
        ranking.append((score(m), instant[order[0]], [-k for k in order], m))
    _, _, neg, m = max(ranking, key=lambda v: v[:3])
    ordered = [-k for k in neg]
    return {
        "pick": ordered[0],
        "plan": ordered,
        "before": before,
        "width_ceiling": [float(2 * t) if np.isfinite(t) else None for t in m[:, i, j]],
        "evaluated": len(ranking),
    }
