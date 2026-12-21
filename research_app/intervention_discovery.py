"""Find effect modifiers from observed interventions without reading study labels.

A switch is coded -1 / +1. Differencing the matched outcomes eliminates a shared
offset, including unobserved additive causes. Terms involving context alone drop
out of a matched difference. This module never sees the data-generating family.
"""

from itertools import combinations
from math import isfinite

import numpy as np

LEVERS = "ABCD"
AXES = LEVERS + "Z"


def vector(bits):
    if not isinstance(bits, str) or len(bits) != 5 or set(bits) - set("01"):
        raise ValueError("expected five binary indicators")
    return np.array([1.0 if x == "1" else -1.0 for x in bits])


def terms(order):
    if type(order) != int or not 1 <= order <= 3:
        raise ValueError("unsupported maximum interaction order")
    return [
        "".join(mask)
        for i in range(1, order + 1)
        for mask in combinations(AXES, i)
        if mask != ("Z",)
    ]


def features(bits, names):
    x = vector(bits)
    return np.array(
        [float(np.prod([x[AXES.index(k)] for k in name])) for name in names]
    )


def observations(history):
    if len(history) < 6 or any(
        type(y) not in (int, float) or not isfinite(y) for _, y in history
    ):
        raise ValueError("invalid observational data")
    x = np.stack([vector(bits) for bits, _ in history])
    y = np.array([value for _, value in history], float)
    x = x - x.mean(axis=0)
    coefs = np.linalg.solve(x.T @ x + np.eye(5), x.T @ (y - y.mean()))
    return (2 * coefs[:4]).tolist()


def design(trials, names):
    x = []
    y = []
    for before, after, outcome in trials:
        row = features(after, names) - features(before, names)
        if (
            before[-1] != after[-1]
            or not row.any()
            or type(outcome) not in (int, float)
            or not isfinite(outcome)
        ):
            raise ValueError(
                "pair must use one context, change treatment and record a finite contrast"
            )
        x.append(row)
        y.append(outcome)
    if len(x) < 7:
        raise ValueError("insufficient paired measurements")
    return np.stack(x), np.array(y, dtype=float)


def fit(trials, order=3):
    """Sparse interaction search. Score all candidate additions by deleted-pair error."""
    names = terms(order)
    x, y = design(trials, names)
    candidates = []
    for size in range(min(2, len(names) - 4) + 1):
        for extra in combinations(range(4, len(names)), size):
            cols = [0, 1, 2, 3, *extra]
            m = x[:, cols]
            smoother = np.linalg.solve(m.T @ m + np.eye(len(cols)) * 0.35, m.T)
            beta = smoother @ y
            leverage = np.einsum("ij,ji->i", m, smoother)
            deleted = (y - m @ beta) / (1 - leverage)
            mse = float(deleted @ deleted / len(y))
            loss = len(y) * np.log(1 + mse) + size * 2 * np.log(max(2, len(names) - 4))
            coeff = np.zeros(len(names))
            coeff[cols] = beta
            candidates.append((float(loss), mse, coeff, deleted))
    scores = np.array([v[0] for v in candidates])
    weight = np.exp(-(scores - scores.min()) / 4)
    weight /= weight.sum()
    coefficients = np.stack([v[2] for v in candidates])
    avg = weight @ coefficients
    best = candidates[int(scores.argmin())]
    witness = int(np.argmax(np.abs(candidates[0][3])))
    leaders = np.argmax(abs(coefficients[:, :4]), axis=1)
    p = np.bincount(leaders, weights=weight, minlength=4)
    rank = int(np.linalg.matrix_rank(x[:, :4]))
    # A floor hedges selection error. In a deficient design keep much more mass unresolved.
    reserve = 0.12 if rank == 4 else 0.65
    prob = (1 - reserve) * p + reserve / 4
    confidence = 1 - float(weight[0])
    top = int(np.argmax(abs(avg[4:]))) + 4 if len(names) > 4 else None
    modifier = (
        names[top]
        if top is not None and confidence > 0.5 and abs(avg[top]) >= 0.75
        else "-"
    )
    return {
        "main": (2 * avg[:4]).tolist(),
        "weights": dict(zip(names, avg.tolist(), strict=True)),
        "leader": prob.tolist(),
        "modifier": modifier,
        "variable": confidence,
        "rank": rank,
        "unresolved": bool(rank < 4 or max(prob) < 0.65),
        "linear_rmse": candidates[0][1] ** 0.5,
        "selected_rmse": best[1] ** 0.5,
        "witness": witness + 1,
        "expected": float(y[witness] - candidates[0][3][witness]),
        "observed": float(y[witness]),
        "models": len(scores),
    }


def contrast(model, start, end, z):
    if z not in ("0", "1") or len(start) != 4 or len(end) != 4:
        raise ValueError("invalid deployment")
    coef = model["weights"]
    diff = features(end + z, coef) - features(start + z, coef)
    return float(diff @ np.array(list(coef.values())))


def forecast(study, source, start, end):
    lo, hi = [contrast(study, start, end, z) for z in "01"]
    p = source["probability"]
    if not 0 <= p <= 1:
        raise ValueError("invalid probability")
    gain = (1 - p) * (lo > 0) + p * (hi > 0)
    return {
        "low": lo,
        "high": hi,
        "expected": lo * (1 - p) + hi * p,
        "positive": float(gain),
    }
