"""Finite sample and prior mismatch checks, independent level draws."""

import numpy as np
from experiments import write, grid, laws, lengths
from policy import Policy, depth


def trials():
    K = 85
    h = depth(3, K)
    b = h + 1
    levels = grid(3, K)
    targets = laws(K)
    rng = np.random.default_rng(22471)
    for source, p in targets.items():
        for m in (16, 64, 256, 1024, 4096):
            for trial in range(30):
                # Only the winning level of each training example is needed.
                w = rng.multinomial(m, p) + 1
                rate = lengths(Policy(3, K, b, w), levels).reshape(K, 6).mean(1)
                for test, t in targets.items():
                    kl = float(t @ np.log2(t / (w / w.sum())))
                    shift = float(t @ np.log2(t / p))
                    loss = float(rate @ t)
                    L = b - float(t @ np.log2(1 + (2**b - 3 * K) * t))
                    assert loss <= L + kl + 3 + np.log2(10) + 1e-7
                    yield dict(
                        train=source,
                        test=test,
                        samples=m,
                        trial=trial,
                        mean=loss,
                        kl=kl,
                        shift=shift,
                        L=L,
                    )


def summary(rows):
    for src in laws(85):
        for tgt in laws(85):
            for m in (16, 64, 256, 1024, 4096):
                sample = [
                    r
                    for r in rows
                    if (r["train"], r["test"], r["samples"]) == (src, tgt, m)
                ]
                yield dict(
                    train=src,
                    test=tgt,
                    samples=m,
                    mean=np.mean([r["mean"] for r in sample]),
                    sd=np.std([r["mean"] for r in sample], ddof=1),
                    kl=np.mean([r["kl"] for r in sample]),
                    shift=sample[0]["shift"],
                    expected_kl_bound=sample[0]["shift"] + np.log2((m + 85) / (m + 1)),
                )


if __name__ == "__main__":
    runs = list(trials())
    write("learning_trials", runs)
    write("learning_curve", summary(runs))
