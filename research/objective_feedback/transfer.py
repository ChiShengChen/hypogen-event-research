"""Frozen external transfer. See TRANSFER.md for held-out splits."""

import numpy as np
import torch
from sklearn.datasets import load_breast_cancer, load_digits, load_wine
from sklearn.model_selection import train_test_split
from model import SEEDS, load, checksum, N
from experiment import OUT, ARMS, SOLVERS, solve, contexts, infer
from score import losses, save


def split(name):
    if name == "wine":
        ds = load_wine()
        x, y = ds.data[:, :12], ds.target == 0
    elif name == "wdbc":
        ds = load_breast_cancer()
        x, y = ds.data[:, :12], ds.target == 1
    elif name == "digits":
        ds = load_digits()
        x = ds.images.reshape(-1, 4, 2, 4, 2).mean((2, 4))[:, 1:, :].reshape(-1, 12)
        y = (ds.target % 2) == 1
    else:
        raise ValueError(name)
    bank, te = train_test_split(
        np.arange(len(y)), test_size=0.4, stratify=y, random_state=713
    )
    std = x[bank].std(0)
    x = (x - x[bank].mean(0)) / np.where(std > 0, std, 1)
    tr = np.random.default_rng(714).permutation(bank)
    ids = tr[: len(tr) // N * N].reshape(-1, N)
    rows = np.column_stack([x, np.where(y, np.sqrt(3), -np.sqrt(3))])
    return torch.tensor(rows[ids]), x[te], y[te], ids, te


def ba(h, x, y):
    pred = h @ x.T >= 0
    return 0.5 * (pred[..., y].mean(-1) + (~pred[..., ~y]).mean(-1))


@torch.inference_mode()
def run():
    torch.set_num_threads(2)
    nets = [load(s) for s in SEEDS]
    hashes = [checksum(m) for m in nets]
    rows = []
    for name in ["wine", "wdbc", "digits"]:
        d, x, y, ids, te = split(name)
        assert len(set(ids.ravel()) & set(te)) == 0
        guesses = []
        for net in nets:
            h0 = infer(net, d)
            g = torch.Generator().manual_seed(715)
            guesses.append(torch.stack([infer(net, z) for _, z in contexts(d, h0, g)]))
        h = torch.stack(guesses).numpy()
        error = losses(d.numpy(), h)
        chosen = np.where((error < error[:, :1])[..., None], h, h[:, :1])
        X, Y = d[:, :, :-1].numpy(), d[:, :, -1:].numpy()
        xt = X.transpose(0, 2, 1)
        ridge = np.linalg.solve(xt @ X + np.eye(12), xt @ Y).squeeze(-1)
        solver = solve(d).numpy()
        np.savez_compressed(
            OUT / f"{name}.npz",
            h=h.astype("i1"),
            solver=solver.astype("i1"),
            ridge=ridge,
            bank=ids,
            te=te,
        )
        for m, label in enumerate(ARMS + SOLVERS + ["ridge"]):
            if label in ARMS:
                raw = ba(h[:, m], x, y)
                selected = 100 * ba(chosen[:, m], x, y).mean()
            else:
                raw = ba(ridge if label == "ridge" else solver[m - len(ARMS)], x, y)
                selected = None
            rows.append(
                dict(
                    dataset=name,
                    method=label,
                    supports=len(d),
                    test=len(y),
                    raw_ba=100 * raw.mean(),
                    selected_ba=selected,
                )
            )
    assert [checksum(m) for m in nets] == hashes
    save("transfer", rows)


if __name__ == "__main__":
    run()
