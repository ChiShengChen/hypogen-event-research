"""Secondary deterministic control: one local update per revision, no new model calls."""

import numpy as np
from metrics import grammar, project, utility, save, rss
from lm_score import collect
from num_score import data, SETS, REGIMES

RULES = grammar()


def neighbors():
    # Begin with self so ties never move. Other rules replace one signed term.
    overlap = (RULES @ RULES.T + abs(RULES) @ abs(RULES).T) // 2
    others = np.where(overlap == 2)[1].reshape(len(RULES), 57)
    return np.column_stack([np.arange(len(RULES)), others])


TABLE = neighbors()
INDEX = {tuple(h): i for i, h in enumerate(RULES)}


def local(z, start):
    X, y = z[..., :12], z[..., -1]
    fallback = project((X * y[..., None]).sum(1))
    original = np.where(start.any(-1, keepdims=True), start, fallback)
    idx = np.array([INDEX[tuple(h)] for h in original])
    history = []
    for step in range(2):
        candidates = TABLE[idx]
        direction = RULES[candidates] - RULES[idx, None, :]
        err = y - np.einsum("bnd,bd->bn", X, RULES[idx])
        grad = np.einsum("bnd,bn->bd", X, err)
        moved = np.einsum("bnd,bkd->bkn", X, direction)
        change = (moved**2).sum(-1) - 2 * np.einsum("bkd,bd->bk", direction, grad)
        # All ties within 1e-10 of the minimum prefer the earliest equation.
        j = (change <= change.min(1)[:, None] + 1e-10).argmax(1)
        idx = candidates[np.arange(len(idx)), j]
        history.append(RULES[idx])
    assert (rss(z, history[1]) <= rss(z, history[0]) + 1e-8).all()
    assert (rss(z, history[0]) <= rss(z, original) + 1e-8).all()
    return np.stack(history)


def compare(z, initial, truth, q, name):
    marginal = project((z[:, :, :12] * z[:, :, -1:]).sum(1))
    rows = []
    for kind, starts in [("draft", initial), ("marginal", marginal[None])]:
        pred = np.stack([local(z, origin) for origin in starts])
        for step, h in enumerate([starts, pred[:, 0], pred[:, 1]]):
            u, err = utility(h, truth, q)
            rows.append(
                dict(
                    dataset=name,
                    start=kind,
                    steps=step,
                    n=len(z),
                    pct=100 * u.mean(),
                    risk=err.mean(),
                    mean_rss=rss(z, h).mean(),
                )
            )
    return rows


if __name__ == "__main__":
    rows = []
    ids, z, h, props, _ = collect()
    for kind in ["all", "linear", "product"]:
        idx = np.array([kind == "all" or r["domain"] == kind for r in ids])
        rows.extend(compare(z[idx], props["D"][None, idx], h[idx], None, "lm_" + kind))
    for name in REGIMES + SETS:
        z, props, h, q, _ = data(name)
        rows.extend(compare(z, props["D"], h, q, name))
    save("descent", rows)
