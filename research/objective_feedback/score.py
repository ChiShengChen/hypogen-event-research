"""Reconstruct paired metrics from the record of every proposal."""

import csv
import numpy as np
from experiment import ARMS, REGIMES, SOLVERS, OUT, prepare
from model import SEEDS


def save(name, rows):
    with (OUT / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def boot(x, seed=15002):
    """Shape [episode, contrast]. Resample a whole episode across arms and models."""
    rng = np.random.default_rng(seed)
    n = len(x)
    estimates = []
    for _ in range(100):
        draws = rng.integers(0, n, size=(100, n))
        weights = np.zeros((100, n), np.float64)
        np.add.at(weights, (np.arange(100)[:, None], draws), 1.0)
        estimates.append(weights @ x / n)
    return np.percentile(np.vstack(estimates), [2.5, 97.5], axis=0)


def read(regime):
    rec = np.load(OUT / (regime + ".npz"))
    data, truth = prepare(regime)
    assert np.array_equal(truth.numpy(), rec["truth"])
    return data.numpy(), rec["truth"], rec["h"], rec["solver"]


def losses(data, hypotheses):
    return (
        (data[:, :, -1] - np.einsum("bid,...bd->...bi", data[:, :, :-1], hypotheses))
        ** 2
    ).mean(-1)


def exact(h, truth):
    return (h == truth).all(-1)


def summarize(regime):
    data, truth, h, solver = read(regime)
    orig = h[:, :1]
    mse = losses(data, h)
    use = mse < mse[:, :1]
    selected = np.where(use[..., None], h, orig)
    acc = exact(h, truth)
    init = acc[:, 0]
    rows, examples = [], []

    def put(label, proposals, selected, changed, chosen, vis):
        correct, final = exact(proposals, truth), exact(selected, truth)
        fix = correct & ~init
        harm = ~correct & init
        assert np.isclose(correct.mean() - init.mean(), fix.mean() - harm.mean())
        rows.append(
            dict(
                regime=regime,
                method=label,
                raw_pct=100 * correct.mean(),
                selected_pct=100 * final.mean(),
                repaired_pct=100 * fix.mean(),
                broken_pct=100 * harm.mean(),
                duplicate_pct=100 * (1 - changed.mean()),
                keep_new_pct=100 * chosen.mean(),
                raw_l2=((proposals - truth) ** 2).sum(-1).mean(),
                selected_l2=((selected - truth) ** 2).sum(-1).mean(),
                visible_mse=vis.mean(),
                selected_mse=losses(data, selected).mean(),
                **{f"raw_{s}": 100 * c.mean() for s, c in zip(SEEDS, correct)},
            )
        )

    for j, name in enumerate(ARMS):
        put(
            name,
            h[:, j],
            selected[:, j],
            (h[:, j] != h[:, 0]).any(-1),
            use[:, j],
            mse[:, j],
        )
        for k, seed in enumerate(SEEDS):
            mask = use[k, j] & init[k] & ~acc[k, j]
            if mask.any():
                i = np.flatnonzero(mask)[0]
                examples.append(
                    dict(
                        regime=regime,
                        method=name,
                        seed=seed,
                        episode=i,
                        first=h[k, 0, i].tolist(),
                        next=h[k, j, i].tolist(),
                        truth=truth[i].tolist(),
                        mse0=mse[k, 0, i],
                        mse1=mse[k, j, i],
                    )
                )
    for j, name in enumerate(SOLVERS):
        sol = solver[j]
        rows.append(
            dict(
                regime=regime,
                method=name,
                raw_pct=100 * exact(sol, truth).mean(),
                raw_l2=((sol - truth) ** 2).sum(-1).mean(),
                visible_mse=losses(data, sol).mean(),
            )
        )
    contrasts = [
        ("balanced", "independent"),
        ("balanced", "original"),
        ("balanced", "response"),
        ("balanced", "shuffled"),
        ("balanced", "unrelated"),
        ("balanced", "concentrated"),
        ("response", "independent"),
        ("response", "original"),
        ("independent", "original"),
    ]
    table = []
    for label, ok in [("raw", acc), ("selected", exact(selected, truth))]:
        scores = dict(zip(ARMS, 100 * ok.mean(0)))
        diff = np.stack([scores[a] - scores[b] for a, b in contrasts], 1)
        bounds = boot(diff)
        for j, (a, b) in enumerate(contrasts):
            table.append(
                dict(
                    regime=regime,
                    stage=label,
                    left=a,
                    right=b,
                    difference_pp=diff[:, j].mean(),
                    lo=bounds[0, j],
                    hi=bounds[1, j],
                    n=len(truth),
                )
            )
    return rows, table, examples


if __name__ == "__main__":
    results = [summarize(r) for r in REGIMES]
    for name, tables in zip(["scores", "contrasts", "examples"], zip(*results)):
        save(name, sum(tables, []))
