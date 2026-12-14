"""Exploratory B4 mechanism check. Choose a deterministic tree under ONE fixed adverse prior.

No query charge can be negative. Ties favor smaller worst-case query count,
then stop, ascending probe ID and ascending terminal-set indices.
"""

from itertools import product
import numpy as np
from .core import BITS, beliefs, family
from .transfer import fit, records, problem, training, indicators
from .simulate import write


def menu(task):
    # Each branch can terminate in one of four ways or split once more into 4 x 4 leaves.
    actions = range(len(task.groups))
    children = [(a, a, False) for a in actions] + [
        (a, b, True) for a, b in product(actions, repeat=2)
    ]
    choices = [(-1, (a, a, False), (a, a, False)) for a in actions]
    for first in (0, 3):
        choices.extend((first, lo, hi) for lo, hi in product(children, repeat=2))
    choices.sort(key=lambda item: int(item[0] >= 0) + int(item[1][2] or item[2][2]))
    assert len(choices) == 804
    fields = np.array([(*lo, *hi) for _, lo, hi in choices])
    start = np.array([i for i, _, _ in choices])
    first = BITS[:, np.maximum(start, 0)].T
    second = BITS[:, np.where(start == 0, 3, 0)].T
    row = np.arange(len(choices))[:, None]
    branch = first.astype(int) * 3
    action = fields[row, branch + second]
    count = (start >= 0)[:, None].astype(int) + fields[row, branch + 2]
    gross = task.scores[action, np.arange(16), 0]
    return start, action, gross, count


def best(plans, priors, cost):
    start, action, gross, count = plans
    utility = gross - cost * count
    guarantee = (utility @ priors.T).min(axis=1)
    no_query = guarantee[start < 0].max()
    must_ask = guarantee[start >= 0].max()
    winner = int(np.flatnonzero(guarantee >= guarantee.max() - 1e-12)[0])
    if cost == 0:
        assert must_ask >= no_query - 1e-10
    return winner, float(no_query), float(must_ask - no_query), utility[winner]


def study():
    data = records()
    task = problem()
    plans = menu(task)
    first, action, _, count = plans
    rows = []
    for case in data:
        if case["year"] != 2025:
            continue
        p, odds = fit(training(data, case))
        models = beliefs(*family(p, [0, 1, 2], odds))
        # For a single known model, committing and dynamic programming agree.
        _, v, g, _ = best(plans, models["N"], 0.08)
        assert abs(v + max(0, g) - task.solve(models["N"]).value) < 1e-9
        _, _, free, _ = best(plans, models["R"], 0.0)
        j, stop, gain, net = best(plans, models["R"], 0.08)
        assert stop + max(0, gain) >= task.solve(models["R"]).value - 1e-10
        world = sum(bit << i for i, bit in enumerate(indicators(case)))
        rows.append(
            dict(
                issuer=case["ticker"],
                quarter=case["quarter"],
                plan=j,
                first=int(first[j]),
                stop=round(stop, 10),
                net_ask=round(gain, 10),
                free_ask=round(free, 10),
                questions=int(count[j, world]),
                selected=" ".join(map(str, task.groups[action[j, world]])),
                net=round(float(net[world]), 10),
            )
        )
    return rows


if __name__ == "__main__":
    rows = study()
    write("commitment.csv", rows)
    for key in ("free_ask", "net_ask", "net", "questions"):
        x = np.array([r[key] for r in rows])
        print(key, x.min(), x.mean(), x.max(), sum(x > 0))
