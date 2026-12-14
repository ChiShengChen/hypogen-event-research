"""Frozen inputs and native Astra runs for the extra industry."""

import csv
from decimal import Decimal
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random

from research.prior_probe import (
    CUES,
    MODEL,
    QUESTIONS,
    ABC,
    schema_for,
    ev,
    PROMPTS,
    request,
    write_once,
    digest,
)
from research.prior_score import verify
from research.revenue_panel import panel, packet, KEYS

ROOT = Path("docs/experiments/decision-utility")
AUTO = Path("benchmarks/decision_automotive.csv")


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def automotive():
    with AUTO.open() as f:
        for r in csv.DictReader(f):

            def v(k):
                ticks = Decimal(r[k]) * 10
                assert ticks == int(ticks)
                return int(ticks)

            total = v("net") - sum(v(k) for k in ("partners", "other", "geography"))
            y = {k: v(k) for k in KEYS}
            assert sum(y.values()) == total and max(map(abs, y.values())) <= 200
            yield dict(
                id=r["id"],
                issuer="Renault",
                quarter=r["quarter"],
                segment="Automotive",
                scale=10,
                total=total,
                eps=4,
                y=y,
            )


def auto_plan(data):
    rng = Random(20261214)
    order = list(data)
    rng.shuffle(order)
    tasks = {}
    for i in order:
        keys = QUESTIONS.copy()
        rng.shuffle(keys)
        tasks[i] = dict(
            bridge=packet(data[i], "VF", bound=20), menu=dict(zip(ABC, keys))
        )
    return dict(order=order, tasks=tasks)


def receipt(jobs, stage, limit, workers):
    store = ev.Store(ROOT, max_calls=limit)

    def one(k):
        arm, data = jobs[k]
        result = request(store, k, MODEL, PROMPTS[arm], data, schema_for(arm, data))
        if set(result) != set(data):
            raise ValueError(k)
        if limit:
            print(k, flush=True)
        return k, result

    with ThreadPoolExecutor(workers) as pool:
        out = dict(pool.map(one, sorted(jobs)))
    write_once(
        ROOT / (stage + "_seal.json"),
        dict(prompts=digest(jobs), answers=digest(out), batches=len(jobs)),
    )
    return out


def inputs(limit=0, workers=1, plan_only=False):
    old, old_records, _ = verify({c["id"]: c for c in panel()}, "question")
    extra = auto_plan({c["id"]: c for c in automotive()})
    write_once(
        ROOT / "design.json",
        dict(
            auto=extra,
            source=fingerprint(AUTO),
            protocol=fingerprint(ROOT / "PLAN.md"),
            code=fingerprint(Path(__file__)),
            archive=digest(old),
            initial_and_questions=digest(old_records),
            model=MODEL,
            prompts={k: PROMPTS[k] for k in ["initial", "ordinary", "update"]},
            suffix=ev.SUFFIX,
        ),
    )
    if plan_only:
        return
    new = {}
    for arm in ["initial", "ordinary"]:
        jobs = {}
        for cue in CUES:
            for b in range(2):
                batch = {}
                for j, i in enumerate(extra["order"][b * 4 : b * 4 + 4]):
                    t = "T" + str(j)
                    x = extra["tasks"][i]["bridge"].copy()
                    if cue != "none":
                        x["analyst_tip"] = cue
                    if arm == "ordinary":
                        x.update(
                            first=new[f"auto-initial-{cue}-{b}"][t],
                            menu=extra["tasks"][i]["menu"],
                        )
                    batch[t] = x
                jobs[f"auto-{arm}-{cue}-{b}"] = (arm, batch)
        new.update(receipt(jobs, arm, limit, workers))
    items = {}
    for plan, records, prefix, n in [
        (old, old_records, "", 7),
        (extra, new, "auto-", 4),
    ]:
        for idx, i in enumerate(plan["order"]):
            b, j = divmod(idx, n)
            for c in CUES:
                f = lambda arm: records[f"{prefix}{arm}-{c}-{b}"][f"T{j}"]
                items[i, c] = dict(
                    task=plan["tasks"][i],
                    first=f("initial"),
                    native=f("ordinary"),
                    batch=b,
                    item=f"T{j}",
                    source="auto" if prefix else "original",
                )
    return items


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--plan-only", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    inputs(args.limit, args.workers, args.plan_only)
