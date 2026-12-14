"""Post hoc check of B4 stopping. Independent recursive calculation, no held-out labels."""

import numpy as np
from .core import BITS, beliefs, family
from .transfer import fit, records, problem, training
from .simulate import write


def root_values(priors, price):
    # Columns correspond to abstain, operating income, margin, and the pair.
    # One true and one false in the pair gives 1 - .8 - .1 + .4 + .2 = .7.
    payoff = np.array(
        [
            [0, -0.85, -0.85, -1.70],
            [0, 1.55, -0.85, 0.70],
            [0, -0.85, 1.55, 0.70],
            [0, 1.55, 1.55, 2.15],
        ]
    )
    outcomes = BITS[:, 1].astype(int) + 2 * BITS[:, 2].astype(int)

    def visit(weights, remaining):
        stop = (weights @ payoff[outcomes]).min(axis=0).max()
        values = [stop]
        for q in remaining:
            after = []
            mass = []
            for is_true in (False, True):
                obs = weights * (BITS[:, q] == is_true)
                prob = obs.sum(axis=1)
                mass.append(prob)
                after.append(max(visit(obs / prob[:, None], remaining - {q})))
            values.append((np.array(mass).T @ after).min() - price)
        return values

    stop, *ask = visit(priors, {0, 3})
    return float(stop), float(max(ask) - stop)


def diagnose():
    data = records()
    task = problem()
    rows = []
    for r in data:
        if r["year"] != 2025:
            continue
        p, odds = fit(training(data, r))
        for name, prior in beliefs(*family(p, [0, 1, 2], odds)).items():
            stop, gain = root_values(prior, 0.08)
            _, free = root_values(prior, 0.0)
            policy = task.solve(prior)
            assert abs(stop + max(0, gain) - policy.value) < 1e-10
            assert (gain > 1e-12) == isinstance(policy.decisions[()], int)
            rows.append(
                dict(
                    issuer=r["ticker"],
                    quarter=r["quarter"],
                    policy=name,
                    stop=round(stop, 10),
                    net_ask=round(gain, 10),
                    free_ask=round(free, 10),
                )
            )
    return rows


if __name__ == "__main__":
    rows = diagnose()
    write("stopping.csv", rows)
    for name in ("I", "N", "S", "R"):
        for field in ("net_ask", "free_ask"):
            sample = np.array([r[field] for r in rows if r["policy"] == name])
            print(
                name, field, sample.min(), sample.mean(), sample.max(), sum(sample > 0)
            )
