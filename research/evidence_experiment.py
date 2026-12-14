"""Build sealed benchmark packets. New inference requires explicit opt-in."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from random import Random
from dataclasses import asdict
import argparse
import csv
import hashlib
import json
from research.evidence_queries import KEYS, View, Test, menu
from research.filing_benchmark import dump, digest, frozen, obj, MODEL

ROOT = Path("docs/experiments/evidence-or-reasoning")
SRC = Path("benchmarks/evidence_transfer.csv")
ARMS = ("first", "repeat", "rephrase", "sign", "magnitude", "selected")
SEED = 20261221


def sources():
    records = []
    with SRC.open() as f:
        for r in csv.DictReader(f):
            factor = int(r["scale"])
            assert factor == dict(PEP=2, CL=10, KO=1, DOW=1)[r["issuer"]]
            assert Decimal(r["F"]) == Decimal(r["fx_as_printed"]) * (
                -1 if r["issuer"] == "PEP" else 1
            )
            scaled = [Decimal(r[k]) * factor for k in KEYS]
            if any(n != int(n) or abs(n) > 100 * factor for n in scaled):
                raise ValueError(r)
            records.append(
                dict(
                    id="-".join(r[k] for k in ("issuer", "year", "region")),
                    issuer=r["issuer"],
                    year=r["year"],
                    scale=factor,
                    x=list(map(int, scaled)),
                )
            )
    assert len({r["id"] for r in records}) == len(records) == 113
    return sorted(records, key=lambda r: r["id"])


def layout(data):
    rng = Random(SEED)
    out = {}
    j = 0
    for (firm, y), group in groupby(data, lambda r: (r["issuer"], r["year"])):
        rows = list(group)
        rng.shuffle(rows)
        items = {}
        for i, r in enumerate(rows):
            k = KEYS[j % 3]
            j += 1
            target = rng.choice(KEYS.replace(k, ""))
            scale = r["scale"]
            v = View(k, r["x"][KEYS.index(k)], target, sum(r["x"]), scale, 100 * scale)
            tests = menu(v)
            items[f"Q{i+1}"] = dict(
                id=r["id"],
                view=asdict(v),
                tests={a: asdict(t) for a, t in tests.items()},
            )
        out[firm + "-" + y] = items
    return out


def lookup(test, values):
    return bool(test.apply(values[KEYS.index(test.factor)]))


def clue(v, t, answer):
    return dict(
        known={v.known: v.value},
        total=list(v.bounds),
        check=dict(
            factor=t.factor, absolute=t.absolute, threshold=t.threshold, answer=answer
        ),
    )


def packet(items, truth, arm):
    prompt = (
        "Closed numerical study. No external facts or tools. Solve each row separately. "
        "P=price/mix, V=volume, F=currency. All three contributions are signed INTEGERS in ticks. "
        "Each ranges from -LIMIT to +LIMIT inclusive. Their signed sum lies in the inclusive total interval. "
        "known fixes one value. One truthful check is supplied. If absolute is true test abs(factor) >= threshold, "
        "otherwise test the signed value of factor >= threshold. The answer is the Boolean result of that test. "
        "For top predict one actual largest ABSOLUTE contribution among P,V,F. Ties count. Always make a choice. "
        "Mark guaranteed true if and only if your chosen top is a largest absolute contribution (ties allowed) "
        "in EVERY integer assignment satisfying the row. If there is a guaranteed choice, select it. "
    )
    if arm == "rephrase":
        prompt += (
            "Check each possible choice. For each value of one unknown, subtract it and the known value from both sum bounds "
            "to bound the remaining unknown. Intersect with all other restrictions. One legal assignment with a "
            "strictly larger rival refutes a guarantee, even if your guess remains likely. "
        )
    questions = {}
    limits = set()
    for key, r in items.items():
        v = View(**r["view"])
        t = Test(**r["tests"][arm])
        limits.add(v.limit)
        questions[key] = clue(v, t, lookup(t, truth[r["id"]]))
    assert len(limits) == 1
    prompt += f"LIMIT = {limits.pop()}.\n" + dump(questions)
    field = obj(
        top={"type": "string", "enum": list(KEYS)}, guaranteed={"type": "boolean"}
    )
    return dict(prompt=prompt, schema=obj(**{k: field for k in questions}))


def inputs():
    data = sources()
    truth = {r["id"]: r["x"] for r in data}
    design = layout(data)
    packets = {
        g + "-" + a: packet(rows, truth, a) for g, rows in design.items() for a in ARMS
    }
    assert len(design) == 24
    assert all(packets[g + "-first"] == packets[g + "-repeat"] for g in design)
    for name, z in [("design", design), ("packets", packets)]:
        frozen(ROOT / (name + ".json"), dump(z) + "\n")
    frozen(
        ROOT / "seal.json",
        dump(
            dict(
                model=MODEL,
                seed=SEED,
                design=digest(design),
                packets=digest(packets),
                sources=hashlib.sha256(SRC.read_bytes()).hexdigest(),
                plan=hashlib.sha256((ROOT / "PLAN.md").read_bytes()).hexdigest(),
            )
        )
        + "\n",
    )
    return design, packets


def validate(z, key, req):
    if z["model"] != MODEL or z["key"] != key or z["packet"] != digest(req):
        raise ValueError(key)
    ans = z["result"]
    assert set(ans) == set(req["schema"]["required"])
    for row in ans.values():
        if (
            set(row) != {"top", "guaranteed"}
            or row["top"] not in tuple(KEYS)
            or type(row["guaranteed"]) != bool
        ):
            raise ValueError(key)
    return ans


def live(reqs, cache, workers, filename="responses.jsonl"):
    from research.economic_eval import codex

    cache.mkdir(exist_ok=True, parents=True)

    def one(key):
        file = cache / (key + ".json")
        req = reqs[key]
        if not file.exists():
            at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            ans, receipt = codex(MODEL, req["prompt"], req["schema"], timeout=300)
            frozen(
                file,
                dump(
                    dict(
                        key=key,
                        at=at,
                        model=MODEL,
                        packet=digest(req),
                        result=ans,
                        receipt=receipt,
                    )
                )
                + "\n",
            )
        z = json.loads(file.read_text())
        validate(z, key, req)
        return z

    keys = sorted(reqs)
    Random(SEED + 10).shuffle(keys)
    out = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(one, key): key for key in keys}
        for job in as_completed(jobs):
            k = jobs[job]
            try:
                out[k] = job.result()
                print(f"{len(out)}/{len(keys)} {k}", flush=True)
            except Exception as e:
                print("failed", k, type(e).__name__, flush=True)
    if set(out) != set(reqs):
        raise RuntimeError("missing responses")
    frozen(ROOT / filename, "".join(dump(out[k]) + "\n" for k in sorted(out)))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--live-cache", type=Path)
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    des, req = inputs()
    print(len(des), "batches", len(req), "requests", flush=True)
    if args.live_cache:
        live(req, args.live_cache, args.workers)
