"""Locked static comparison, independent orientation controls and decoder check."""

import torch
import numpy as np
from scipy.stats import t
from model import load, checksum, SEEDS, draw
from experiment import OUT, reflect, residual, target, infer, project
from score import exact, losses, save, boot


@torch.inference_mode()
def simulate():
    torch.set_num_threads(2)
    d, truth = draw(8192, torch.Generator().manual_seed(91832), dtype=torch.float64)
    dest = target(d)
    h = []
    net_hashes = []
    steps = []
    for seed in SEEDS:
        net = load(seed)
        before = checksum(net)
        rng = torch.Generator().manual_seed(92332)
        h0 = infer(net, d)
        g = (d[:, :, :-1] * residual(d, h0)[:, :, None]).mean(1)
        steps.append(project(h0 + g))
        static = infer(net, reflect(d, d[:, :, -1], dest))
        random = [h0]
        adaptive = [h0]
        for j in range(4):
            independent = torch.randn(d.shape[:2], dtype=d.dtype, generator=rng)
            random.append(infer(net, reflect(d, independent, dest)))
            r = residual(d, adaptive[-1])
            adaptive.append(infer(net, reflect(d, r, dest)))
        h.append(
            torch.stack(
                [torch.stack(a) for a in (adaptive, [h0] + [static] * 4, random)]
            )
        )
        assert before == checksum(net)
        net_hashes.append(before)
    np.savez_compressed(
        OUT / "replication.npz",
        h=torch.stack(h).numpy().astype("i1"),
        pg=torch.stack(steps).numpy().astype("i1"),
        truth=truth.numpy().astype("i1"),
        hashes=net_hashes,
    )


def analyze():
    rec = np.load(OUT / "replication.npz")
    h, truth, pg = [rec[k] for k in ("h", "truth", "pg")]
    true_data = draw(8192, torch.Generator().manual_seed(91832), dtype=torch.float64)
    assert np.array_equal(truth, true_data[1].numpy())
    d = true_data[0].numpy()
    rows = []
    raw = exact(h, truth)
    selected = []
    for j, m in enumerate(["balanced", "response", "independent"]):
        best = h[:, j, 0]
        initial = raw[:, j, 0]
        hit = []
        for i in range(5):
            now = h[:, j, i]
            old = losses(d, best)
            error = losses(d, now)
            best = np.where((error < old)[..., None], now, best)
            hit.append(exact(best, truth))
            seen = (now[:, None] == h[:, j, :i]).all(-1).any(1)
            newly = raw[:, j, i] & ~raw[:, j, :i].any(1)
            rows.append(
                dict(
                    method=m,
                    step=i,
                    raw_pct=100 * raw[:, j, i].mean(),
                    selected_pct=100 * hit[-1].mean(),
                    seen_pct=100 * seen.mean(),
                    new_hit_pct=100 * newly.mean(),
                    harmed_pct=100 * (initial & ~raw[:, j, i]).mean(),
                    agree_pg=100 * (now == pg).all(-1).mean(),
                    raw_mse=error.mean(),
                    selected_mse=losses(d, best).mean(),
                    worse_incumbent_pct=100 * (initial & ~hit[-1]).mean(),
                    raw_l2=((now - truth) ** 2).sum(-1).mean(),
                    selected_l2=((best - truth) ** 2).sum(-1).mean(),
                )
            )
        selected.append(np.stack(hit, 1))
    rows.append(
        dict(
            method="projected_step",
            step=1,
            raw_pct=100 * exact(pg, truth).mean(),
            selected_pct=100
            * exact(
                np.where(
                    (losses(d, pg) < losses(d, h[:, 0, 0]))[..., None], pg, h[:, 0, 0]
                ),
                truth,
            ).mean(),
        )
    )
    save("trajectory", rows)
    sel = np.stack(selected, 1)
    cols = []
    differences = []
    for stage, acc in [("raw", raw), ("selected", sel)]:
        for i, other in [(1, "response"), (2, "independent")]:
            deltas = 100 * (acc[:, 0, 1].astype(float) - acc[:, i, 1].astype(float))
            cols.append(
                dict(
                    stage=stage,
                    control=other,
                    pp=deltas.mean(),
                    **{f"seed{s}": v for s, v in zip(SEEDS, deltas.mean(1))},
                )
            )
            differences.append(deltas.mean(0))
    for row, ci in zip(cols, boot(np.stack(differences, 1), 91833).T):
        row.update(lo=ci[0], hi=ci[1])
    save("replication", cols)


def decoder():
    rng = torch.Generator().manual_seed(91834)
    rows = []
    for n in [2, 4, 8, 16, 32]:
        beta = 2 * torch.randint(2, (20000, 1), generator=rng) - 1
        x = torch.randn(20000, n, generator=rng, dtype=torch.float64)
        y = x * beta + 2 * torch.randn(20000, n, generator=rng, dtype=torch.float64)
        data = torch.stack([x, y], -1)
        z = reflect(data, y, target(data))
        pred = lambda a: (a[:, :, 0] * a[:, :, 1].sign()).sum(1).sign()
        oracle = (x * y).sum(1).sign()
        assert torch.equal(pred(z), oracle)
        rate = lambda p: (p == beta.flatten()).double().mean().item()
        rows.append(
            dict(
                n=n,
                raw=rate(pred(data)),
                balanced=rate(pred(z)),
                theory=t.cdf(n**0.5 / 2, n),
                disagreements=int((pred(z) != oracle).sum()),
            )
        )
    save("decoder", rows)


if __name__ == "__main__":
    simulate()
    analyze()
    decoder()
