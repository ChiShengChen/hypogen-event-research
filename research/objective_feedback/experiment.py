"""Paired raw-proposal and selection study. Run from this directory."""

import itertools
import json
from pathlib import Path
import numpy as np
import torch
from model import D, K, N, SEEDS, draw, sparse, load, checksum

OUT = Path(__file__).resolve().parent / "results"
REGIMES = {
    "normal": (4096, 15001),
    "binary": (2048, 15003),
    "correlated": (2048, 15004),
    "noisy": (2048, 15005),
}
ARMS = [
    "original",
    "independent",
    "balanced",
    "concentrated",
    "response",
    "unrelated",
    "shuffled",
]
SOLVERS = ["marginal", "least_squares", "enumeration"]


def residual(data, h):
    return data[..., -1] - (data[..., :-1] * h[:, None]).sum(-1)


def target(data, spread=True):
    if spread:
        return (1 - 2 * torch.arange(data.size(1)) % 4).to(data) / data.size(1) ** 0.5
    return torch.eye(data.size(1)).to(data)[0]


def reflect(data, source, destination):
    """Apply one reflection to both inputs and response, with zero handled explicitly."""
    norm = torch.linalg.vector_norm(source, dim=1, keepdim=True)
    unit = source / torch.where(norm == 0, 1.0, norm)
    v = unit - destination
    vnorm = torch.linalg.vector_norm(v, dim=1, keepdim=True)
    v = torch.where((norm == 0) | (vnorm < 1e-14), 0.0, v / vnorm.clamp_min(1e-14))
    return data - 2 * v[:, :, None] * (v[:, :, None] * data).sum(1, keepdim=True)


def gram(data):
    return data.transpose(1, 2) @ data


def contexts(data, h0, rng):
    r = residual(data, h0)
    uniform, first = target(data), target(data, False)
    independent = torch.randn(r.shape, dtype=data.dtype, generator=rng)
    unrelated = residual(data, sparse(len(r), rng))
    shuffled = r.gather(1, torch.rand(r.shape, generator=rng).argsort(1))
    yield "original", data
    for name, source, dest in [
        ("independent", independent, uniform),
        ("balanced", r, uniform),
        ("concentrated", r, first),
        ("response", data[..., -1], uniform),
        ("unrelated", unrelated, uniform),
        ("shuffled", shuffled, uniform),
    ]:
        yield name, reflect(data, source, dest)


def project(w):
    idx = w.abs().topk(K).indices
    signs = 2 * (w >= 0).long() - 1
    return torch.zeros_like(signs).scatter_(1, idx, signs.gather(1, idx))


def grammar():
    coeffs = []
    for indices in itertools.combinations(range(D), K):
        for signs in itertools.product((-1, 1), repeat=K):
            h = [0] * D
            for j, s in zip(indices, signs):
                h[j] = s
            coeffs.append(h)
    return torch.tensor(coeffs)


def solve(data):
    x, y = data[..., :-1], data[..., -1]
    h = grammar()
    corr = (x * y[:, :, None]).sum(1)
    ols = torch.linalg.pinv(x) @ y.unsqueeze(-1)
    best = []
    for part in data.split(128):
        rss = ((part[..., :-1] @ h.T.to(data)) - part[..., -1:]).square().sum(1)
        best.append(h[rss.argmin(1)])
    return torch.stack([project(corr), project(ols.squeeze(-1)), torch.cat(best)])


def infer(net, data):
    return torch.cat([net.propose(z) for z in data.split(256)])


def prepare(regime):
    count, seed = REGIMES[regime]
    return draw(count, torch.Generator().manual_seed(seed), regime, torch.float64)


@torch.inference_mode()
def main():
    OUT.mkdir(exist_ok=True)
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    models = [load(seed) for seed in SEEDS]
    hashes = [checksum(m) for m in models]
    info = dict(
        parameters=sum(p.numel() for p in models[0].parameters()),
        models=dict(zip(SEEDS, hashes)),
        torch=torch.__version__,
        numpy=np.__version__,
        arms=ARMS,
        solvers=SOLVERS,
        regimes=REGIMES,
        max_gram_error={},
        max_float32_error={},
    )
    for regime, (_, seed) in REGIMES.items():
        data, truth = prepare(regime)
        guesses = []
        d_err = f_err = 0.0
        for net in models:
            rng = torch.Generator().manual_seed(seed + 500)
            h0 = infer(net, data)
            by_arm = {}
            for name, transformed in contexts(data, h0, rng):
                assert torch.isfinite(transformed).all()
                d_err = max(d_err, (gram(data) - gram(transformed)).abs().max().item())
                f_err = max(
                    f_err,
                    (gram(data.float().double()) - gram(transformed.float().double()))
                    .abs()
                    .max()
                    .item(),
                )
                by_arm[name] = infer(net, transformed) if name != "original" else h0
            assert list(by_arm) == ARMS
            guesses.append(torch.stack(list(by_arm.values())))
        assert d_err < 1e-10
        info["max_gram_error"][regime], info["max_float32_error"][regime] = d_err, f_err
        np.savez_compressed(
            OUT / (regime + ".npz"),
            truth=truth.numpy().astype("i1"),
            h=torch.stack(guesses).numpy().astype("i1"),
            solver=solve(data).numpy().astype("i1"),
        )
        print(regime, "complete", d_err, f_err, flush=True)
    assert [checksum(m) for m in models] == hashes
    info["unchanged_after_evaluation"] = True
    (OUT / "audit.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    main()
