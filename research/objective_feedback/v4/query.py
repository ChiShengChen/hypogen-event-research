"""Exploratory one-query replay on the four frozen challenge answers per task.

Input choice reads only candidate predictions in the inner square.
The evaluator alone sees the label and the outer square.
"""

from analyze import hosted, write
from tasks import values, INNER, GRID
from challenge import hard, challenges
from collections import Counter
import numpy as np


def choose(pool, available):
    # Number of ordered pairs with different predictions, including multiplicities.
    def priority(i):
        freq = Counter(pool[:, i])
        x, y = INNER[i]
        return (sum(n * n for n in freq.values()), abs(x) + abs(y), x, y)

    return min(available, key=priority)


def evaluate(t, pool):
    tr = t["tr"]
    available = sorted(set(range(len(INNER))) - set(tr))
    labels = values(t["expr"])
    pred = np.array([values(e) for e in pool])
    assert np.isfinite(pred).all()
    fit = (pred[:, tr] == labels[tr]).all(axis=1)
    assert fit.any()
    fit_pred = pred[fit]
    idx = choose(fit_pred[:, :81], available)
    freq = Counter(map(tuple, fit_pred[:, :81]))
    votes = np.array([freq[tuple(row)] for row in fit_pred[:, :81]])
    ask = len(freq) > 1
    outer = (fit_pred[:, 81:] == labels[81:]).all(axis=1)

    # Uniform tie across surviving *slots*. Abstention is zero.
    def grade(mask):
        return [
            outer[mask].mean() if mask.any() else 0.0,
            int((~mask & ~outer).sum()),
            int(not mask.any()),
            mask.sum(),
        ]

    base = grade(np.ones(len(outer), bool))
    modal = grade(votes == votes.max())
    active = grade(fit_pred[:, idx] == labels[idx]) if ask else base
    random = (
        np.mean([grade(fit_pred[:, j] == labels[j]) for j in available], axis=0)
        if ask
        else base
    )
    row = dict(
        task=t["idx"],
        ask=int(ask),
        fit=int(fit.sum()),
        correct=int(outer.sum()),
        distinct_outer=len(np.unique(fit_pred[:, 81:], axis=0)),
        query_x=GRID[idx][0] if ask else "",
        query_y=GRID[idx][1] if ask else "",
        predictions=" ".join(str(int(v)) for v in fit_pred[:, idx]) if ask else "",
        label=int(labels[idx]) if ask else "",
    )
    for key, vals in zip(
        ["none", "modal", "active", "random"], [base, modal, active, random]
    ):
        for suffix, value in zip(["exact", "removed", "abstain", "survive"], vals):
            row[key + "_" + suffix] = float(value)
    return row


def study():
    data = hosted(challenges(), hard())
    out = []
    for t in hard():
        pool = {r["slot"]: r["answer"] for r in data if r["task"] == t["idx"]}
        out.append(evaluate(t, [pool[s] for s in "FCGP"]))
    return out


if __name__ == "__main__":
    out = study()
    write("query", out)
    for label in ["none", "modal", "random", "active"]:
        print(
            label,
            np.mean([r[label + "_exact"] for r in out]),
            sum(r[label + "_removed"] for r in out),
            sum(r[label + "_abstain"] for r in out),
        )
