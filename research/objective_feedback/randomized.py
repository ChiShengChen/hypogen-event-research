"""New episodes. Randomize residual-preserving degrees of freedom."""

import time
import torch
import numpy as np
from model import SEEDS, draw, load, checksum
from experiment import reflect, residual, target, infer, OUT, gram
from score import save, losses, exact

NAMES = ["fixed", "haar", "static", "adaptive"]


def haar(z, rng):
    m, n, _ = z.shape
    q, r = torch.linalg.qr(torch.randn(m, n, n, generator=rng, dtype=z.dtype))
    return q * torch.where(r.diagonal(dim1=-2, dim2=-1) < 0, -1.0, 1.0)[:, None, :]


@torch.inference_mode()
def simulate(regime, seed):
    z, truth = draw(4096, torch.Generator().manual_seed(seed), regime, torch.float64)
    rng = torch.Generator().manual_seed(seed + 1100)
    t = target(z)
    models = [load(s) for s in SEEDS]
    before = [checksum(net) for net in models]
    first = torch.stack([infer(net, z) for net in models])
    guesses = [torch.stack([first] * 4, 1)]
    elapsed = []
    drift = 0.0
    for step in range(1, 5):
        start = time.process_time()
        bundle = haar(z, rng) @ z
        qr = time.process_time() - start
        per_model = []
        for i, net in enumerate(models):
            current = guesses[-1][i]
            per_arm = []
            for j, name in enumerate(NAMES):
                start = time.process_time()
                if name == "fixed":
                    w = reflect(z, residual(z, current[j]), t)
                elif name == "haar":
                    w = bundle
                elif name == "static":
                    w = reflect(bundle, bundle[..., -1], t)
                else:
                    w = reflect(bundle, residual(bundle, current[j]), t)
                transform = time.process_time() - start
                start = time.process_time()
                h = infer(net, w)
                forward = time.process_time() - start
                elapsed.append(
                    dict(
                        regime=regime,
                        round=step,
                        method=name,
                        seed=SEEDS[i],
                        rows=len(z),
                        qr_and_rotate_cpu=qr if name != "fixed" else 0.0,
                        other_transform_cpu=transform,
                        generate_cpu=forward,
                    )
                )
                drift = max(drift, (gram(w) - gram(z)).abs().max().item())
                if name in ("adaptive", "fixed"):
                    r = residual(z, current[j])
                    assert torch.allclose(
                        residual(w, current[j]),
                        t * torch.linalg.vector_norm(r, dim=1, keepdims=True),
                        atol=1.0e-9,
                    )
                per_arm.append(h)
            per_model.append(torch.stack(per_arm))
        guesses.append(torch.stack(per_model))
        print(regime, step, drift, flush=True)
    assert before == [checksum(m) for m in models] and drift < 1.0e-10
    np.savez_compressed(
        OUT / f"randomized_{regime}.npz",
        h=torch.stack(guesses, 2).numpy().astype("i1"),
        truth=truth.numpy().astype("i1"),
        drift=drift,
        hashes=before,
    )
    return elapsed


def analyze(regime, seed):
    rec = np.load(OUT / f"randomized_{regime}.npz")
    h, truth = rec["h"], rec["truth"]
    z, check = draw(4096, torch.Generator().manual_seed(seed), regime, torch.float64)
    assert np.array_equal(truth, check.numpy())
    z = z.numpy()
    summary = []
    results = {}
    for j, arm in enumerate(NAMES):
        best = h[:, j, 0]
        ever = np.zeros(best.shape[:2], bool)
        for i in range(5):
            raw = h[:, j, i]
            repeated = (raw[:, None] == h[:, j, :i]).all(-1).any(1)
            fresh = exact(raw, truth) & ~ever
            ever |= fresh
            best = np.where((losses(z, raw) < losses(z, best))[..., None], raw, best)
            selected = exact(best, truth)
            summary.append(
                dict(
                    regime=regime,
                    arm=arm,
                    step=i,
                    raw_pct=100 * exact(raw, truth).mean(),
                    selected_pct=100 * selected.mean(),
                    repeat_pct=100 * repeated.mean(),
                    new_hit_pct=100 * fresh.mean(),
                    ever_pct=100 * ever.mean(),
                    selection_miss_pct=100 * (ever & ~selected).mean(),
                    selected_ce=((best - truth) ** 2).sum(-1).mean(),
                )
            )
        results[arm] = selected
    comps = []
    for control in ("haar", "static", "fixed"):
        x = 100 * (results["adaptive"].astype(float) - results[control].astype(float))
        mu = x.mean(axis=0)
        rng = np.random.default_rng(82003)
        vals = np.concatenate(
            [mu[rng.integers(len(mu), size=(100, len(mu)))].mean(1) for _ in range(100)]
        )
        lo, hi = np.percentile(vals, [1.25, 98.75])
        comps.append(
            dict(
                regime=regime,
                control=control,
                difference_pp=x.mean(),
                lo=lo,
                hi=hi,
                **{f"seed{s}": v for s, v in zip(SEEDS, x.mean(1))},
            )
        )
    return summary, comps


if __name__ == "__main__":
    torch.set_num_threads(2)
    clock, rows, comps = [], [], []
    for regime, seed in [("normal", 82001), ("binary", 82002)]:
        clock.extend(simulate(regime, seed))
        a, b = analyze(regime, seed)
        rows.extend(a)
        comps.extend(b)
    save("timing", clock)
    save("randomized", rows)
    save("randomized_contrasts", comps)
