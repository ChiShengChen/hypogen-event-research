"""Exact policy selection and scoring. No truth weights enter selection."""

from functools import lru_cache
import numpy as np
from ...robust import commitment, transfer
from ...robust.core import Problem, Check

task = transfer.problem()
start, action, gross, questions = commitment.menu(task)
truth_metrics = task.scores[action, np.arange(16)]
KEYS = ["net", "queries", "true", "false", "any", "ask"]


@lru_cache(None)
def game(fee):
    return Problem(
        [dict(stance="up", evidence_ids=["statement"], quality=1.0)] * 4,
        [Check(i, 1.0, 1.0, fee) for i in (0, 3)],
        budget=0.16,
        targets=transfer.TARGETS,
    )


def choose(prior, fee, k=None):
    allowed = (
        np.arange(len(start))
        if k is None
        else np.flatnonzero(np.all(questions == k, axis=1))
    )
    net = (gross - fee * questions)[allowed]
    if prior.ndim == 2:
        values = prior @ net.T
    else:
        values = np.minimum.reduce([p @ net.T for p in prior.transpose(1, 0, 2)])
    first = (values >= values.max(axis=1, keepdims=True) - 1e-12).argmax(axis=1)
    return allowed[first]


def outcome(ids, fee):
    """Per latent state. Columns net, queries, hits, false, any true, query initiated."""
    q = questions[ids]
    return np.stack(
        [
            gross[ids] - fee * q,
            q,
            truth_metrics[ids, :, 1],
            truth_metrics[ids, :, 2],
            truth_metrics[ids, :, 3],
            q > 0,
        ],
        axis=-1,
    )


def rectangle(sets, fee):
    results = []
    for model in sets:
        a = game(fee).solve(model).by_world
        results.append(np.column_stack([a[:, 0], a[:, 4], a[:, 1:4], a[:, 4] > 0]))
    return np.array(results)


def value(metrics, truth):
    return np.einsum("ijk,ij->ik", metrics, truth)


def score(prior, truth, fee):
    return value(outcome(choose(prior, fee), fee), truth)


def fixed_match(prior, truth, fee, mean_count):
    # The mixture weight matches the aggregate workload, never per-case outcomes.
    lower = min(1, int(mean_count))
    mix = mean_count - lower
    assert -1e-10 <= mix <= 1 + 1e-10
    low, high = [
        value(outcome(choose(prior, fee, k), fee), truth) for k in (lower, lower + 1)
    ]
    return (1 - mix) * low + mix * high
