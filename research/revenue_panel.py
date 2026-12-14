"""Masked segment data and the repository's constrained no-tools evaluation."""

import csv
import hashlib
from decimal import Decimal
from pathlib import Path
from random import Random

ROOT = Path("docs/experiments/revenue-identification")
SOURCE = Path("benchmarks/revenue_drivers.csv")
KEYS = "PVMF"
STAGES = {
    "total": "",
    "fx": "F",
    "volume_fx": "VF",
    "coarse": "VF",
    "price": "PVF",
    "full": "PVMF",
}
TEST = ("volume_fx", "coarse")
COMMON = """Each anonymous sales bridge has integer contributions P (price), V (volume), M (mix), F (currency), in common units within each case. Every value inside each listed inclusive integer range is allowed. Their sum must be in the inclusive interval 'sum'. For each case return a four-bit string in P,V,M,F order. Set a bit to 1 iff there exists at least one permitted allocation in which that factor has the largest ABSOLUTE contribution, including ties. A negative drag can lead. Different bits can have different witnesses. Return ALL possible leaders, not only the likeliest one."""
PROMPTS = {
    "direct": COMMON,
    "check": COMMON
    + " Test each competing hypothesis separately. For a proposed leader value t, clip all other intervals to [-abs(t),abs(t)]. If any become empty it fails. Otherwise check whether t plus their possible sum interval overlaps the required total interval. Try both signs and boundary ties. Keep a hypothesis if any t works.",
}


def panel():
    with SOURCE.open() as f:
        for i, r in enumerate(csv.DictReader(f)):
            scale = 10 if r["issuer"] == "KMB" or r["quarter"] == "2026Q3" else 1

            def ticks(k):
                v = Decimal(r[k]) * scale
                if v != int(v):
                    raise ValueError(k)
                return int(v)

            y = {k: ticks(k) for k in KEYS}
            total = ticks("net") - ticks("other")
            yield dict(
                id=f"S{i+1:02}",
                issuer=r["issuer"],
                quarter=r["quarter"],
                segment=r["segment"],
                scale=scale,
                total=total,
                eps=3 if scale == 10 else 0,
                y=y,
            )


def packet(case, known, coarse=False, bound=8, exact=False):
    scale = case["scale"]
    slack = 0 if exact else case["eps"]
    t = case["total"]
    x = {"sum": [t - slack, t + slack]}
    for k in KEYS:
        if k in known:
            v = case["y"][k]
            x[k] = [v, v]
        else:
            x[k] = [-bound * scale, bound * scale]
    if coarse:
        if "P" in known:
            raise ValueError("price already known")
        lo = ((case["y"]["P"] + scale) // (2 * scale) * 2 - 1) * scale
        x["P"] = [max(lo, x["P"][0]), min(lo + 2 * scale - 1, x["P"][1])]
    return x


def batches():
    rows = list(panel())
    assert len(rows) == 56
    Random(261214).shuffle(rows)
    for s in TEST:
        for j in range(8):
            yield f"{s}-{j}", {
                f"T{i}": packet(c, STAGES[s], s == "coarse")
                for i, c in enumerate(rows[7 * j : 7 * j + 7])
            }, [c["id"] for c in rows[7 * j : 7 * j + 7]]


def run(limit, workers):
    from research.sector_forecast import ev, MODELS, request, write_once, digest
    from concurrent.futures import ThreadPoolExecutor

    tasks = list(batches())
    schema = ev._object(
        **{f"T{i}": {"type": "string", "pattern": "^[01]{4}$"} for i in range(7)}
    )
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    model = MODELS["Astra"]
    write_once(
        ROOT / "plan.json",
        dict(
            model=model,
            source=sha(SOURCE),
            spec=sha(ROOT / "PLAN.md"),
            generator=sha(Path(__file__)),
            tasks={k: t for k, t, _ in tasks},
            schema=schema,
            prompts=PROMPTS,
            suffix=ev.SUFFIX,
        ),
    )
    jobs = [(key, arm, x) for key, x, _ in tasks for arm in PROMPTS]
    Random(121401).shuffle(jobs)
    store = ev.Store(ROOT, max_calls=limit)

    def call(job):
        key, arm, x = job
        name = arm + "-" + key
        result = request(store, name, model, PROMPTS[arm], x, schema)
        print(name, flush=True)
        return name, result

    pending = [
        j for j in jobs if not (ROOT / "calls" / (j[1] + "-" + j[0] + ".json")).exists()
    ]
    if len(pending) > limit:
        for job in pending[:limit]:
            call(job)
        return
    with ThreadPoolExecutor(workers) as pool:
        records = dict(pool.map(call, jobs))
    write_once(
        ROOT / "seal.json", dict(plan=sha(ROOT / "plan.json"), answers=digest(records))
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.limit, args.workers)
