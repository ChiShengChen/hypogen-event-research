"""Exact, order-averaged reliability replay on the existing 48 sales bridges."""

from collections import defaultdict
from functools import lru_cache
from itertools import combinations, permutations
from pathlib import Path
import numpy as np

from research.multi_queries import (
    Box,
    anchor,
    lower,
    fixed_upper,
    channel,
    expected,
    protocol,
    kl_floor,
)
from research.noisy_study import external, KEYS, save

ROOT = Path("docs/experiments/multi-driver-queries")
RATES = (0, 0.1, 0.2, 0.3)
RADII = (0, 1, 2, 5, 10)
METHODS = ("once", "triple", "majority", "sequential")
METRICS = (
    "hit",
    "questions",
    "answers",
    "miss_bound",
    "depth",
    "threshold",
    "bit_error",
)


def panel(k, r):
    for z in external():
        for pair in combinations(KEYS, k):
            buf = [z["y"][v] for v in KEYS if v not in pair]
            a = tuple(z["y"][v] for v in pair)
            x = Box(k, max(map(abs, buf), default=0), z["total"] - sum(buf), r)
            yield z["id"], "".join(pair), a, x


@lru_cache(16384)
def replay(x, values, p):
    z = [expected(x, v, p) for v in permutations(values)]
    return tuple(np.mean(z, axis=0))


def score(x, values, eta, method, shared=False):
    kind, d = protocol(x)
    ch = channel(method, d, eta, shared=shared)
    hit, q = replay(x, tuple(sorted(values)), ch.error)
    if 1 - hit > d * ch.error + 1e-10 or q > d + 1e-10 or hit > 1 + 1e-10:
        raise ArithmeticError((x, values, ch, hit, q))
    return (hit, q, q * ch.cost, min(1.0, d * ch.error), d, ch.threshold, ch.error)


def tidy(values):
    return {field: round(float(val), 10) for field, val in zip(METRICS, values)}


def run():
    summary = []
    truth = []
    main = []
    channels = []
    for k in (2, 3, 4):
        for r in RADII:
            rows = defaultdict(list)
            for key, mask, v, x in panel(k, r):
                kind, d = protocol(x)
                lo, ad = lower(x)
                fixed = fixed_upper(x)
                h = anchor(x)
                if lo > fixed or ad > d:
                    raise AssertionError(x)
                meta = dict(id=key, mask=mask, k=k, r=r, B=x.b, s=x.s, kind=kind)
                truth.append(
                    dict(
                        **meta,
                        anchor="" if h is None else h,
                        fixed_lb=lo,
                        fixed_ub=fixed,
                        depth_lb=ad,
                        depth_ub=d,
                        fixed_kl_lb=round(kl_floor(x, 0.1), 6),
                        sequential_expected_ub=round(
                            d * channel("sequential", d, 0.1).cost, 6
                        )
                    )
                )
                if r == 1:
                    detail = dict(meta)
                for eta in RATES:
                    for method in METHODS:
                        z = score(x, v, eta, method)
                        rows[eta, method, False].append(z)
                        if r == 1 and eta == 0.1:
                            detail.update(
                                {
                                    method + "_" + f: value
                                    for f, value in tidy(z).items()
                                    if f in ("hit", "questions", "answers")
                                }
                            )
                for method in ("majority", "sequential"):
                    z = score(x, v, 0.1, method, True)
                    rows[0.1, method, True].append(z)
                if r == 1:
                    main.append(detail)
            for (e, m, shared), vals in rows.items():
                data = np.array(vals)
                summary.append(
                    dict(
                        k=k,
                        r=r,
                        eta=e,
                        shared=int(shared),
                        method=m,
                        masks=len(vals),
                        **tidy(data.mean(axis=0)),
                        worst_bound=round(float(max(data[:, 3])), 10)
                    )
                )
            print(k, r, len(data), flush=True)
    for d in sorted({z["depth_ub"] for z in truth}):
        for eta in RATES:
            for method in METHODS:
                ch = channel(method, d, eta)
                channels.append(
                    dict(
                        depth=d,
                        eta=eta,
                        method=method,
                        threshold=ch.threshold,
                        bit_error=round(ch.error, 12),
                        answers_per_bit=round(ch.cost, 10),
                        miss_bound=round(min(1.0, d * ch.error), 12),
                    )
                )
    for f, data in [
        ("summary", summary),
        ("cases", main),
        ("bounds", truth),
        ("channels", channels),
    ]:
        save(ROOT / (f + ".csv"), data)


if __name__ == "__main__":
    run()
