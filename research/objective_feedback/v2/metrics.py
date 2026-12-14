"""Score raw attempts, coverage and the visible selector with the same pool size."""

import csv
from itertools import product, combinations
import numpy as np
from trial import OUT


def save(name, rows):
    assert rows
    with open(OUT / f"{name}.csv", "w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def alternatives(slots):
    # Ordered tuples integrate any tie between revisions, with the draft always first.
    pools = {"draft": [("D",)]}
    for ch in ("G", "T", "H", "C"):
        pair = [k for k in slots if k.startswith(ch)]
        if not pair:
            continue
        pools["raw_" + ch] = [(k,) for k in pair]
        pools["D+" + ch] = [("D", k) for k in pair]
        if len(pair) == 2:
            a, b = pair
            pools[ch + ch] = [("D", a, b), ("D", b, a)]
            pools["fixed_" + ch + ch] = [("D", a, b)]
    pools["GT"] = [
        ("D", i, j)
        for g, t in product(["G1", "G2"], ["T1", "T2"])
        for i, j in [(g, t), (t, g)]
    ]
    pools["fixed_GT"] = [("D", "G1", "T1")]
    return pools


def rss(z, h):
    e = z[..., -1] - np.einsum("nid,...nd->...ni", z[..., :-1], h)
    return np.where((h != 0).any(-1), (e**2).sum(-1), np.inf)


def utility(h, truth=None, queries=None):
    valid = (h != 0).any(-1)
    if truth is not None:
        return (valid & (h == truth).all(-1)).astype(float), np.where(
            valid, ((h - truth) ** 2).sum(-1), 12.0
        )
    x, y = queries
    pred = h @ x.T
    ok = 0.5 * ((pred[..., y] >= 0).mean(-1) + (pred[..., ~y] < 0).mean(-1))
    return ok, ((pred - np.where(y, np.sqrt(3), -np.sqrt(3))) ** 2).mean(-1)


def common(z, cands, truth=None, queries=None):
    losses = {k: rss(z, v) for k, v in cands.items()}
    scores = {k: utility(h, truth, queries) for k, h in cands.items()}

    def evaluate(arr):
        current = losses[arr[0]]
        win, err = scores[arr[0]]
        best = win
        distinct = np.isfinite(current).astype(float)
        for j, k in enumerate(arr[1:], 1):
            take = losses[k] < current
            best = np.maximum(best, scores[k][0])
            win = np.where(take, scores[k][0], win)
            err = np.where(take, scores[k][1], err)
            current = np.minimum(current, losses[k])
            distinct += np.isfinite(losses[k]) & np.logical_and.reduce(
                [(cands[k] != cands[a]).any(-1) for a in arr[:j]]
            )
        return np.stack([win, best, best - win, err, distinct])

    results = {}
    for policy, orders in alternatives(list(cands)).items():
        mat = np.stack([evaluate(order) for order in orders]).mean(0)
        results[policy] = dict(
            zip(["selected", "oracle", "miss", "risk", "unique"], mat)
        )
    return results


def decomposition(r):
    def diff(k):
        return r["GT"][k] - 0.5 * (r["GG"][k] + r["TT"][k])

    out = dict(
        oracle_gap=diff("oracle"),
        miss_gap=diff("miss"),
        mean_gap=diff("selected"),
        signed_half_gap=0.5 * (r["GG"]["selected"] - r["TT"]["selected"]),
    )
    assert np.allclose(out["oracle_gap"] - out["miss_gap"], out["mean_gap"])
    return out


def report(r):
    return {
        p: dict(
            selected_pct=100 * v["selected"].mean(),
            oracle_pct=100 * v["oracle"].mean(),
            miss_pp=100 * v["miss"].mean(),
            risk=v["risk"].mean(),
            unique=v["unique"].mean(),
        )
        for p, v in r.items()
    }


def breakdown(r):
    d = {k: 100 * v.mean() for k, v in decomposition(r).items()}
    d["stronger_penalty"] = abs(d["signed_half_gap"])
    d["net_vs_stronger"] = d["oracle_gap"] - d["miss_gap"] - d["stronger_penalty"]
    expected = 100 * (
        r["GT"]["selected"].mean() - max(r[c]["selected"].mean() for c in ["GG", "TT"])
    )
    assert np.isclose(d["net_vs_stronger"], expected)
    return d


def orthogonal_match(X, y):
    support = []
    r = y.astype(float)
    for _ in range(3):
        value = abs(X.T @ r) / np.maximum(np.linalg.norm(X, axis=0), 1e-12)
        value[support] = -np.inf
        support.append(int(value.argmax()))
        A = X[:, support]
        b = np.linalg.lstsq(A, y, rcond=None)[0]
        r = y - A @ b
    h = np.zeros(12, dtype=int)
    h[support] = np.where(b < 0, -1, 1)
    return h


def project(w):
    idx = np.argsort(-np.abs(w), axis=-1, kind="stable")[..., :3]
    a = np.zeros_like(w)
    np.put_along_axis(
        a, idx, np.where(np.take_along_axis(w, idx, -1) < 0, -1, 1), axis=-1
    )
    return a.astype(int)


def grammar():
    pool = []
    for inds in combinations(range(12), 3):
        for signs in product([-1, 1], repeat=3):
            h = np.zeros(12, int)
            h[list(inds)] = signs
            pool.append(h)
    return np.stack(pool)


def solvers(z, draft):
    X, y = z[:, :, :12], z[:, :, 12]
    corr = (X * y[..., None]).sum(1)
    residual = y - np.einsum("nid,...nd->...ni", X, draft)
    update = project(draft + np.einsum("nid,...ni->...nd", X, residual) / 12)
    omp = np.array([orthogonal_match(x, t) for x, t in zip(X, y)])
    return dict(marginal=project(corr), projected=update, omp=omp)


def control_row(h, truth=None, queries=None):
    u, e = utility(h, truth, queries)
    return dict(
        selected_pct=100 * u.mean(), oracle_pct="", miss_pp="", risk=e.mean(), unique=""
    )
