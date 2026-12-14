"""Post-run check only. Simulate each individual vote, independently of analytic DP."""

from itertools import permutations
import numpy as np
from research.multi_study import ROOT, panel, save


def simulate(mode, trials=100000, seed=20261219):
    rng = np.random.default_rng(seed)
    data = np.array(
        [
            [x.b, *map(abs, order)]
            for _, _, v, x in panel(3, 1)
            for order in permutations(v)
        ]
    )
    rows = data[rng.integers(len(data), size=trials)]
    b = rows[:, 0]
    costs = np.zeros(trials, dtype=int)

    def probe(ids, correct):
        if mode == "majority":
            costs[ids] += 7
            flip = (rng.random((len(ids), 7)) < 0.1).sum(axis=1) >= 4
            return correct ^ flip
        goal = np.full(len(ids), 3)
        if mode == "matched":
            # Solve the mixture independently from the closed-form channel.
            p7 = sum(
                [35 * 0.1**4 * 0.9**3, 21 * 0.1**5 * 0.9**2, 7 * 0.1**6 * 0.9, 0.1**7]
            )
            alpha = (p7 - 1 / 730) / (1 / 82 - 1 / 730)
            goal[rng.random(len(ids)) < alpha] = 2
        score = np.zeros(len(ids), dtype=int)
        active = np.arange(len(ids))
        while active.size:
            costs[ids[active]] += 1
            score[active] += np.where(rng.random(len(active)) < 0.1, -1, 1)
            active = active[abs(score[active]) < goal[active]]
        return correct ^ (score < 0)

    best = b.copy()
    label = np.where(b == 0, 1, 0)
    for j in (1, 2):
        left = b.copy()
        right = np.full(trials, 100)
        while (left < right).any():
            ids = np.nonzero(left < right)[0]
            mid = (left[ids] + right[ids] + 1) // 2
            yes = probe(ids, rows[ids, j] >= mid)
            left[ids[yes]] = mid[yes]
            right[ids[~yes]] = mid[~yes] - 1
        label[left > best] = j
        best = np.maximum(best, left)
    ids = np.nonzero(best < 100)[0]
    yes = probe(ids, rows[ids, 3] > best[ids])
    label[ids[yes]] = 3
    hits = rows[np.arange(trials), label] == rows.max(axis=1)
    return dict(
        mode=mode,
        trials=trials,
        seed=seed,
        hit=round(hits.mean(), 8),
        se_hit=round(hits.std(ddof=1) / trials**0.5, 9),
        answers=round(costs.mean(), 7),
        se_answers=round(costs.std(ddof=1) / trials**0.5, 8),
        p95=int(np.quantile(costs, 0.95, method="higher")),
    )


if __name__ == "__main__":
    rows = [
        simulate(k, seed=20261219 + i)
        for i, k in enumerate(("majority", "sequential", "matched"))
    ]
    save(ROOT / "simulation.csv", rows)
