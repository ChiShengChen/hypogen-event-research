"""Replicate the equal-budget comparison with the three frozen V1 checkpoints."""

from trial import OUT
import json
import torch
import numpy as np
from sklearn.datasets import load_digits, load_breast_cancer, load_wine
from sklearn.model_selection import train_test_split
from model import SEEDS, load, checksum, draw, N
from experiment import solve, reflect, residual, target, infer, gram
from randomized import haar

REGIMES = ["normal", "product", "correlated", "noisy"]
SETS = ["wine", "wdbc", "digits"]
SLOTS_N = ["D", "G1", "G2", "T1", "T2", "H1", "H2"]


def synth(name):
    seed = 26121511 + REGIMES.index(name)
    z, h = draw(
        4096,
        torch.Generator().manual_seed(seed),
        "binary" if name == "product" else name,
        torch.float64,
    )
    if name == "product":
        eps = residual(z, h)
        x = z[:, :, :-1]
        f = x * torch.roll(x, -1, 2)
        z = torch.cat([f, ((f * h[:, None]).sum(-1) + eps).unsqueeze(-1)], -1)
    return z, h


def external(name):
    if name == "wine":
        ds = load_wine()
        x, y = ds.data[:, :12], ds.target == 0
    elif name == "wdbc":
        ds = load_breast_cancer()
        x, y = ds.data[:, :12], ds.target == 1
    elif name == "digits":
        ds = load_digits()
        x = ds.images.reshape(-1, 4, 2, 4, 2).mean((2, 4))[:, 1:, :].reshape(-1, 12)
        y = ds.target % 2 == 1
    else:
        raise ValueError(name)
    bank, te = train_test_split(
        np.arange(len(y)), test_size=0.4, stratify=y, random_state=26121521
    )
    scale = x[bank].std(0)
    x = (x - x[bank].mean(0)) / np.where(scale > 0, scale, 1.0)
    tr = np.random.default_rng(26121522).permutation(bank)
    ids = tr[: len(tr) // N * N].reshape(-1, N)
    rows = np.column_stack([x, np.where(y, np.sqrt(3), -np.sqrt(3))])
    return torch.tensor(rows[ids]), x[te], y[te], ids, te


def predict(z, nets, seed):
    d = torch.stack([infer(net, z) for net in nets])
    pred = [d]
    anchor = target(z)
    drift = 0.0
    rng = torch.Generator().manual_seed(seed)
    for ch in "GGTTHH":
        # New Haar draw per slot. Same draw across checkpoints for pairing.
        rotated = haar(z, rng) @ z
        vals = []
        for j, net in enumerate(nets):
            if ch == "H":
                a = rotated
            else:
                r = residual(rotated, d[j]) if ch == "G" else rotated[..., -1]
                a = reflect(rotated, r, anchor)
                r2 = residual(a, d[j]) if ch == "G" else a[..., -1]
                assert torch.allclose(
                    r2, r.norm(dim=1, keepdim=True) * anchor, atol=1e-10
                )
            drift = max(drift, (gram(a) - gram(z)).abs().max().item())
            vals.append(infer(net, a))
        pred.append(torch.stack(vals))
    assert drift < 1e-10
    return torch.stack(pred, 1).numpy().astype("i1"), drift


@torch.inference_mode()
def run():
    torch.set_num_threads(2)
    nets = [load(s) for s in SEEDS]
    hashes = [checksum(net) for net in nets]
    checks = dict(hashes=hashes, slots=SLOTS_N, gram_max={})
    for i, name in enumerate(REGIMES + SETS):
        if name in REGIMES:
            z, h = synth(name)
            meta = dict(truth=h.numpy().astype("i1"))
        else:
            z, x, y, ids, te = external(name)
            X, Y = z[:, :, :-1].numpy(), z[:, :, -1:].numpy()
            xt = X.transpose(0, 2, 1)
            ridge = np.linalg.solve(xt @ X + np.eye(12), xt @ Y).squeeze(-1)
            meta = dict(ids=ids, te=te, ridge=ridge)
        v, drift = predict(z, nets, 26121531 + i)
        controls = solve(z).numpy().astype("i1")
        checks["gram_max"][name] = drift
        np.savez_compressed(OUT / f"{name}.npz", proposals=v, controls=controls, **meta)
        print(name, len(z), drift, flush=True)
    assert hashes == [checksum(net) for net in nets]
    checks["unchanged"] = True
    (OUT / "audit.json").write_text(json.dumps(checks, indent=2) + "\n")


if __name__ == "__main__":
    run()
