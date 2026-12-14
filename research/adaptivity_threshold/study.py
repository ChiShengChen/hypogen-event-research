"""Deterministic replay and seeded channel experiments. Run from this directory."""

import csv
import hashlib
from decimal import Decimal
from pathlib import Path
from random import Random

from statistics import mean, median
from collections import defaultdict
from sklearn.datasets import load_digits
from policies import (
    Oracle,
    binary,
    fixed,
    signs,
    refine,
    parallel,
    witnesses,
    noisy_fixed,
    noisy_walk,
    walk_budget,
    bounds,
    low_cost,
)
from exact import worlds

OUT = Path("results")
OUT.mkdir(exist_ok=True)
INPUTS = {
    "evidence_transfer.csv": "47c52a32b5459880d478674f54a09bc66f14791854172d799c7513e2232cc559",
    "noisy_disclosure.csv": "2b872acfac936abe9d5cff2acec3a4b60cdbbf47009fa6de27ff8e560653a574",
}


def save(filename, rows):
    it = iter(rows)
    first = next(it)
    with (OUT / filename).open("w", newline="") as out:
        w = csv.DictWriter(out, fieldnames=first.keys(), lineterminator="\n")
        w.writeheader()
        w.writerow(first)
        w.writerows(it)


def domains():
    with (OUT / "optima.csv").open() as f:
        for row in csv.DictReader(f):
            n, B, g, e, count, F, D = (int(v) if v else None for v in row.values())
            if not count:
                continue
            lf, uf, ld, ud = bounds(n, B, g, e)
            assert lf <= F <= uf and ld <= D <= ud
            peak = 0
            for x, target in worlds(n, B, g, e):
                o = Oracle(x)
                if n == 3 and e < g:
                    assert low_cost(o, B, g, e) == target
                    assert signs(Oracle(x)) == target
                else:
                    assert binary(o, n, B // g, g) == target
                peak = max(peak, len(o.log))
                a = Oracle(x)
                assert fixed(a, n, B // g, g) == target
                assert len(a.log) == (n - 1) * (B // g)
                for R in (1, 2, 3):
                    assert parallel(Oracle(x), n, B // g, R, g)[0] == target
                assert refine(Oracle(x), n, B, e)[0] == target
            assert D <= peak <= ud
            yield {
                **row,
                "lower_F": lf,
                "upper_F": uf,
                "lower_D": ld,
                "upper_D": ud,
                "constructed_depth": peak,
            }


def support():
    for name, fields, multiplier, B in [
        ("evidence_transfer.csv", "PVF", 10, 1000),
        ("noisy_disclosure.csv", "PVMF", 1, 100),
    ]:
        f = Path("../../benchmarks") / name
        assert hashlib.sha256(f.read_bytes()).hexdigest() == INPUTS[name]
        for index, row in enumerate(csv.DictReader(f.read_text().splitlines())):
            raw = [Decimal(row[key]) * multiplier for key in fields]
            assert all(a == int(a) for a in raw)
            yield fields, index, B, tuple(map(int, raw))
    for n in [3, 4]:
        for i, image in enumerate(load_digits().images):
            start = 4 - n
            parts = [image[:, j : j + 2] for j in range(start, start + 2 * n, 2)]
            yield f"Digits{n}", i, 128, tuple(
                int(z[:4].sum() - z[4:].sum()) for z in parts
            )


def replay():
    for name, idx, B, x in support():
        n = len(x)
        # Whole-unit radius rounded outward in tens of ticks for PVF.
        unit = 10 if name == "PVF" else 1
        e = ((abs(sum(x)) + unit - 1) // unit) * unit
        assert max(map(abs, x)) <= B
        mag = sorted(map(abs, x), reverse=True)
        gap = mag[0] - mag[1]
        ret = dict(
            dataset=name,
            row=idx,
            B=B,
            vector=" ".join(map(str, x)),
            radius=e,
            margin=gap,
            promised=int(gap >= 1),
            low=int(gap > e),
        )
        methods = {
            "binary": lambda a: (binary(a, n, B), False),
            "refine": lambda a: refine(a, n, B),
        }
        if n == 3:
            methods.update(
                signs=lambda a: (signs(a), False), safe=lambda a: refine(a, n, B, e)
            )
        for m in ("binary", "refine", "signs", "safe"):
            a = Oracle(x)
            if m not in methods:
                ret.update({m + "_" + s: "" for s in ["id", "cost", "hit", "early"]})
                continue
            pred, early = methods[m](a)
            hit = abs(x[pred]) == mag[0]
            assert hit or (m == "signs" and gap <= e)
            ret.update(
                {
                    m + "_id": pred,
                    m + "_cost": len(a.log),
                    m + "_hit": int(hit),
                    m + "_early": int(early),
                }
            )
        yield ret


def summary(rows):
    for name in dict.fromkeys(r["dataset"] for r in rows):
        group = [r for r in rows if r["dataset"] == name]
        for method in ("binary", "refine", "signs", "safe"):
            if group[0][method + "_hit"] == "":
                continue
            costs = [r[method + "_cost"] for r in group]
            yield dict(
                dataset=name,
                method=method,
                cases=len(group),
                unique=sum(r["promised"] for r in group),
                low=sum(r["low"] for r in group),
                hits=sum(r[method + "_hit"] for r in group),
                early=sum(r[method + "_early"] for r in group),
                mean=round(mean(costs), 4),
                median=median(costs),
                maximum=max(costs),
            )


def scaling():
    for n in [3, 4]:
        for K in [4, 8, 16, 32, 64, 100, 128, 256, 512, 1024]:
            for eps in (0, 1):
                lf, uf, ld, ud = bounds(n, K, 1, eps)
                for rounds in (1, 2, 3, 4):
                    hard = K if eps else (0 if n == 3 else K // 2)
                    # Integer version of the product bound. No floating-point ceil.
                    q = 0
                    while (q + rounds) ** rounds < hard * rounds**rounds:
                        q += 1
                    root = 2
                    while root**rounds < K + 1:
                        root += 1
                    upper = min(uf, n * rounds * (root - 1))
                    yield dict(
                        n=n,
                        K=K,
                        epsilon=eps,
                        fixed_lo=lf,
                        fixed_hi=uf,
                        depth_lo=ld,
                        depth_hi=ud,
                        rounds=rounds,
                        batch_lo=max(ld, q, lf if rounds == 1 else 0),
                        batch_hi=upper,
                    )


def stochastic(K, count=400):
    """Randomized stress on hard swaps. Matched latent answers by (query, visit)."""
    cases = list(witnesses(3, K, 1, 1))
    rng = Random(1703 + K)
    draws = [rng.choice(cases)[rng.choice([3, 4])] for _ in range(count)]
    for persistent in [False, True]:
        for mode in ("binary1", "binary3", "fixed3", "ml3", "walk", "walk_bound"):
            hits, cost = 0, 0
            for idx, x in enumerate(draws):
                visits = defaultdict(int)
                used = 0

                def channel(q):
                    nonlocal used
                    used += 1
                    visits[q] += 1
                    j = 1 if persistent else visits[q]
                    key = f"803/{K}/{idx}/{int(q.absolute)}/{q.i}/{q.threshold}/{j}"
                    u = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "big")
                    return q.read(x) ^ (u < 2**64 // 20)

                def vote(q):
                    return sum(channel(q) for _ in range(3)) >= 2

                if mode.startswith("binary"):
                    y = binary(channel if mode == "binary1" else vote, 3, K)
                elif mode == "fixed3":
                    y = fixed(vote, 3, K)
                elif mode == "ml3":
                    y = noisy_fixed(channel, 3, K, 3)
                else:
                    steps = (
                        4 * K.bit_length()
                        if mode == "walk"
                        else walk_budget(3, K, 0.05)
                    )
                    y = noisy_walk(channel, 3, K, steps)
                    assert used <= 9 * steps
                hits += abs(x[y]) == max(map(abs, x))
                cost += used
            yield dict(
                K=K,
                noise="copy" if persistent else "iid",
                flip=0.05,
                method=mode,
                trials=count,
                hits=hits,
                accuracy=hits / count,
                mean_reads=cost / count,
            )


if __name__ == "__main__":
    save("checks.csv", domains())
    save("scaling.csv", scaling())
    rows = list(replay())
    save("replay.csv", rows)
    save("tasks.csv", summary(rows))
    save("noise.csv", (r for K in [16, 64, 256] for r in stochastic(K)))
