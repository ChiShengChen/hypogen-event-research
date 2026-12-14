"""Raw-episode pretraining. No feedback transform is used here."""

import hashlib
from pathlib import Path
import time
import torch
from torch import nn
import torch.nn.functional as F

SEEDS = [101, 202, 303]
D, N, K = 12, 12, 3
HERE = Path(__file__).resolve().parent
CHECK = HERE / "checkpoints"


def sparse(n, generator):
    indices = torch.rand(n, D, generator=generator).topk(K).indices
    signs = 2 * torch.randint(2, (n, K), generator=generator) - 1
    return torch.zeros(n, D, dtype=torch.int64).scatter_(1, indices, signs)


def draw(n, generator, regime="normal", dtype=torch.float32):
    h = sparse(n, generator)
    x = torch.randn(n, N, D, generator=generator, dtype=dtype)
    if regime == "binary":
        x = x.sign()
    elif regime == "correlated":
        x = 0.3**0.5 * x + 0.7**0.5 * torch.randn(
            n, N, 1, generator=generator, dtype=dtype
        )
    elif regime not in ("normal", "noisy"):
        raise ValueError(regime)
    std = 2.0 if regime == "noisy" else 0.5
    y = (x * h[:, None]).sum(-1) + std * torch.randn(
        n, N, generator=generator, dtype=dtype
    )
    return torch.cat((x, y.unsqueeze(-1)), -1), h


class Generator(nn.Module):
    def __init__(self):
        super().__init__()
        self.embed = nn.Linear(D + 1, 64)
        self.layers = nn.ModuleList(
            [
                nn.TransformerEncoderLayer(
                    64, 4, 128, 0.0, "gelu", batch_first=True, norm_first=True
                )
                for _ in range(2)
            ]
        )
        self.head = nn.Sequential(nn.LayerNorm(64), nn.Linear(64, D * 3))

    def forward(self, context):
        x = self.embed(context)
        for layer in self.layers:
            x = layer(x)
        return self.head(x.mean(1)).reshape(-1, D, 3)

    def propose(self, context):
        logits = self(context.float())
        vals, pos = logits[:, :, ::2].max(-1)
        idx = (vals - logits[:, :, 1]).topk(K).indices
        return torch.zeros_like(pos).scatter_(1, idx, (2 * pos - 1).gather(1, idx))


def checksum(net):
    dig = hashlib.sha256()
    for key, param in sorted(net.state_dict().items()):
        dig.update(key.encode())
        dig.update(param.detach().cpu().contiguous().numpy().tobytes())
    return dig.hexdigest()


def load(seed):
    net = Generator()
    net.load_state_dict(
        torch.load(CHECK / f"{seed}.pt", map_location="cpu", weights_only=True)
    )
    return net.eval().requires_grad_(False)


def pretrain(seed):
    torch.manual_seed(seed)
    rng = torch.Generator().manual_seed(seed + 1000)
    net = Generator()
    opt = torch.optim.AdamW(net.parameters(), lr=0.001)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, 3000)
    start = time.perf_counter()
    for i in range(1, 3001):
        data, h = draw(128, rng)
        opt.zero_grad(set_to_none=True)
        loss = F.cross_entropy(net(data).reshape(-1, 3), (h + 1).flatten())
        loss.backward()
        opt.step()
        sched.step()
        if i == 1 or i % 250 == 0:
            print(
                seed,
                i,
                round(loss.item(), 5),
                round(time.perf_counter() - start, 2),
                flush=True,
            )
    CHECK.mkdir(exist_ok=True)
    torch.save(net.state_dict(), CHECK / f"{seed}.pt")
    print(seed, checksum(net), flush=True)


if __name__ == "__main__":
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    for seed in SEEDS:
        pretrain(seed)
