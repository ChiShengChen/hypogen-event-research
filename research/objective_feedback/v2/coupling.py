"""Paired dependence intervention. The generator never sees the comparison arm."""

import sys, json
from trial import OUT
from metrics import save, rss
from numeric import (
    REGIMES,
    SEEDS,
    load,
    checksum,
    draw,
    reflect,
    residual,
    target,
    infer,
    gram,
    haar,
)
import numpy as np
import torch
from scipy.linalg import hadamard, block_diag

CHANNELS = ["H", "G", "T"]
POLICIES = {"repeat": 1, "iid": 2, "block": 3, "flat": 4}


def transforms():
    W = np.ones((12, 12))
    square = {j * j % 11 for j in range(1, 11)}
    for i in range(11):
        for j in range(11):
            W[i + 1, j + 1] = 1 if (i - j) % 11 in square else -1
    W = W / np.sqrt(12.0)
    B = block_diag(*([hadamard(4) / 2] * 3))
    u = np.array([1.0, -1.0] * 6) / np.sqrt(12)

    def fix(A):
        v = A @ u - u
        if np.linalg.norm(v) > 1e-12:
            v = v / np.linalg.norm(v)
            A = (np.eye(12) - 2 * np.outer(v, v)) @ A
        assert np.allclose(A @ u, u)
        return A

    t = {"H": (B, W), "G": (fix(B), fix(W)), "T": (fix(B), fix(W))}
    assert all(np.allclose(A @ A.T, np.eye(12)) for b in t.values() for A in b)
    return t


def context(name):
    i = REGIMES.index(name)
    g = torch.Generator().manual_seed(26121601 + i)
    z, h = draw(
        16384 if i == 0 else 4096, g, "binary" if i == 1 else name, torch.float64
    )
    if i == 1:
        x = z[:, :, :12]
        f = x * torch.roll(x, -1, 2)
        y = (f * h[:, None]).sum(-1) + residual(z, h)
        z = torch.cat([f, y[..., None]], -1)
    return z, h


def sphere():
    rng = np.random.default_rng(26121606)

    def unit():
        x = rng.normal(size=(100000, 12))
        return x / np.linalg.norm(x, axis=1, keepdims=True)

    def f(x):
        return (x**4).sum(1)

    x = unit()
    a = f(x)
    B, W = transforms()["H"]
    rows = []
    for name, A in [("repeat", np.eye(12)), ("iid", None), ("block", B), ("flat", W)]:
        b = f(unit() if A is None else x @ A.T)
        baseline = 3 * 12 / 14
        energy = (A**4).sum() if A is not None else baseline
        theory = (energy - baseline) / (12 - baseline)
        rows.append(
            dict(
                view=name,
                fourth=energy,
                predicted=theory,
                observed=np.corrcoef(a, b)[0, 1],
            )
        )
    save("sphere", rows)


@torch.inference_mode()
def sample():
    torch.set_num_threads(2)
    nets = [load(i) for i in SEEDS]
    hashes = [checksum(n) for n in nets]
    mats = transforms()
    log = {}
    for i, name in enumerate(REGIMES):
        D, h = context(name)
        rng = torch.Generator().manual_seed(26121660 + i)
        guesses = {c: [] for c in CHANNELS}
        drift = 0.0
        for d in D.split(1024):
            a = haar(d, rng) @ d
            b = haar(d, rng) @ d
            t = target(d)
            drafts = [infer(net, d) for net in nets]
            for c in CHANNELS:
                batch = []
                for net, draft in zip(nets, drafts):

                    def prepare(z):
                        if c == "H":
                            return z
                        r = residual(z, draft) if c == "G" else z[..., -1]
                        return reflect(z, r, t)

                    first = prepare(a)
                    choices = [first, prepare(b)] + [
                        torch.as_tensor(A) @ first for A in mats[c]
                    ]
                    hs = [draft]
                    for j, z in enumerate(choices):
                        drift = max(drift, (gram(z) - gram(d)).abs().max().item())
                        if c != "H":
                            signal = lambda w: (
                                residual(w, draft) if c == "G" else w[..., -1]
                            )
                            assert torch.allclose(
                                signal(z),
                                signal(d).norm(dim=1, keepdim=True) * t,
                                atol=1e-10,
                            )
                        hs.append(infer(net, z))
                    batch.append(torch.stack(hs))
                guesses[c].append(torch.stack(batch))
        assert drift < 1e-10
        for c in CHANNELS:
            v = torch.cat(guesses[c], dim=2).numpy().astype("i1")
            np.savez_compressed(
                OUT / f"pair_{name}_{c}.npz", proposals=v, truth=h.numpy().astype("i1")
            )
        log[name] = drift
        print(name, len(h), drift, flush=True)
    assert [checksum(n) for n in nets] == hashes
    (OUT / "pair_audit.json").write_text(
        json.dumps(
            dict(
                gram_max=log,
                hashes=hashes,
                unchanged=True,
                slots=["draft", "first", "iid", "block", "flat"],
            ),
            indent=2,
        )
        + "\n"
    )


def score_pool(z, h, v):
    loss = rss(z, v)
    hit = (v == h).all(-1)
    initial, first = hit[:, 0], hit[:, 1]
    table = {}
    for key, j in POLICIES.items():
        second = hit[:, j]
        pool = [0, 1, j]
        choice = loss[:, pool].argmin(1)
        chosen = np.take_along_axis(hit[:, pool], choice[:, None, :], 1)[:, 0]
        ever = initial | first | second
        table[key] = dict(
            draft=initial,
            first=first,
            second=second,
            duplicate=(v[:, 1] == v[:, j]).all(-1),
            both=first & second & ~initial,
            second_on_initial_miss=second & ~initial,
            new_hit=second & ~initial & ~first,
            oracle=ever,
            miss=ever & ~chosen,
            selected=chosen,
        )
        assert np.array_equal(
            table[key]["new_hit"],
            table[key]["second_on_initial_miss"] & ~table[key]["both"],
        )
    return table


def analyze():
    rows, contrasts, checkpoint = [], [], []
    for i, name in enumerate(REGIMES):
        z, h = context(name)
        for ch in CHANNELS:
            r = np.load(OUT / f"pair_{name}_{ch}.npz")
            assert np.array_equal(h.numpy(), r["truth"])
            stats = score_pool(z.numpy(), h.numpy(), r["proposals"])
            for p, a in stats.items():
                rows.append(
                    dict(
                        regime=name,
                        channel=ch,
                        policy=p,
                        n=len(h),
                        **{k: 100 * v.mean() for k, v in a.items()},
                    )
                )
                for seed, acc in zip(SEEDS, a["selected"].mean(1)):
                    checkpoint.append(
                        dict(
                            regime=name, channel=ch, policy=p, seed=seed, pct=100 * acc
                        )
                    )
            diff = lambda k: 100 * (
                stats["flat"][k].astype(float) - stats["iid"][k]
            ).mean(0)
            delta = diff("selected")
            assert np.allclose(
                delta, diff("second_on_initial_miss") - diff("both") - diff("miss")
            )
            rng = np.random.default_rng(26121605 + i)
            bs = np.concatenate(
                [
                    delta[rng.integers(len(h), size=(100, len(h)))].mean(1)
                    for _ in range(100)
                ]
            )
            lo, hi = np.percentile(bs, [2.5, 97.5])
            contrasts.append(
                dict(
                    regime=name,
                    channel=ch,
                    selected_pp=delta.mean(),
                    lo=lo,
                    hi=hi,
                    raw_second_pp=diff("second").mean(),
                    duplicate_pp=diff("duplicate").mean(),
                    second_on_initial_miss_pp=diff("second_on_initial_miss").mean(),
                    both_pp=diff("both").mean(),
                    oracle_pp=diff("oracle").mean(),
                    miss_pp=diff("miss").mean(),
                )
            )
    save("pair_scores", rows)
    save("pair_contrasts", contrasts)
    save("pair_checkpoints", checkpoint)


if __name__ == "__main__":
    if "--sample" in sys.argv:
        sample()
    sphere()
    analyze()
