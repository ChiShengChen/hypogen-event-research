"""Conditionally sampled equal-profit worlds. Receipts, labels and plans are separate."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from research.sector_forecast import (
    ROOT,
    MODELS,
    source,
    ev,
    request,
    digest,
    write_once,
)

DIR = ROOT / "sets"
KINDS = ("missing", "coarse", "fine", "noise")
RULES = """A firm has six possible mechanisms, in list order. All match the same quarterly revenue R=100 and operating profit O=100-C-E to 0.00001. Each gives units Q, price P, variable cost per unit v and fixed cost F. Revenue is PQ, cost is vQ+F+H(Q), H(q)=lambda*max(q-100,0)^2/100. A disclosure X is incremental cost of ten more units: 10v+H(Q+10)-H(Q). Y is sales after 4% price cut and eight more units: 0.96*P*(Q+8). Reports give inclusive ranges. Missing disclosures do not constrain. Office codes are independent. Return a six-character binary string in list order, 1 for EVERY feasible mechanism and 0 for every excluded one. Multiple answers are allowed. """
INSTR = {
    "direct": RULES + "Find the feasible set.",
    "filter": RULES
    + "For each row separately check capacity before and after the increase, keep unrounded values and intersect the constraints that are present. Preserve all ties. Check each rejected row violates a stated bound.",
}
SCHEMA = ev._object(
    **{f"T{i}": {"type": "string", "pattern": "^[01]{6}$"} for i in range(4)}
)


def penalty(q, lam):
    return lam * max(q - 100, 0) ** 2 / 100


def clues(m, lam):
    q = m["Q"]
    return {
        "X": 10 * m["v"] + penalty(q + 10, lam) - penalty(q, lam),
        "Y": 0.96 * m["P"] * (q + 8),
    }


def solve(task, linear=False):
    mask = ""
    for row in task["candidates"]:
        vals = clues(row, 0 if linear else task["lambda"])
        mask += str(
            int(all(lo <= vals[k] <= hi for k, (lo, hi) in task["ranges"].items()))
        )
    return mask


def draw(rng, reported):
    c = round(100 * reported["C"] / reported["R"], 6)
    o = round(100 * reported["O"] / reported["R"], 6)
    for _ in range(50000):
        lam = rng.choice([1, 1.5, 2])
        rows = []
        for q in rng.sample(range(70, 131), 6):
            amt = c - penalty(q, lam)
            v = round(amt * rng.uniform(0.5, 0.9) / q, 8)
            rows.append(dict(Q=q, P=round(100 / q, 8), v=v, F=round(amt - q * v, 8)))
        i = rng.randrange(6)
        truth = clues(rows[i], lam)
        bands = {}
        for k, width in zip("XY", [6, 2.2]):
            lo = truth[k] - width * rng.uniform(0.1, 0.9)
            bands[k] = [round(lo, 4), round(lo + width, 4)]
        fine = {
            k: [round(truth[k] - a, 4), round(truth[k] + a, 4)]
            for k, a in zip("XY", [0.03, 0.06])
        }
        template = {
            "C": c,
            "O": o,
            "E": round(100 - c - o, 6),
            "lambda": lam,
            "candidates": rows,
        }
        tasks = {
            kind: dict(template, ranges=ranges)
            for kind, ranges in zip(
                KINDS, [{"X": bands["X"]}, bands, fine, bands], strict=True
            )
        }
        tasks["noise"]["office"] = rng.randrange(100, 1000)
        masks = [solve(tasks[k]) for k in KINDS]
        m, b, f, _ = [mask.count("1") for mask in masks]
        if (
            f == 1
            and 2 <= b < m < 6
            and any(solve(t, True) != solve(t) for t in tasks.values())
        ):
            assert all(mask[i] == "1" for mask in masks)
            return tasks, i
    raise RuntimeError("rejection sampler failed")


def panel():
    rng = Random(121416)
    return [draw(rng, row["values"]) for row in source(2024, 2)]


def batch(data, kind, b):
    return {f"T{i}": data[4 * b + i][0][kind] for i in range(4)}


def freeze(limit=0, workers=1):
    data = panel()
    plan = dict(
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        spec=(ROOT / "SETS.md").read_text(),
        tasks=[t for t, i in data],
        truth_commit=digest([i for t, i in data]),
        instructions=INSTR,
        models=MODELS,
        schema=SCHEMA,
        suffix=ev.SUFFIX,
    )
    write_once(DIR / "plan.json", plan)
    store = ev.Store(DIR, max_calls=limit)
    jobs = [
        (name, arm, kind, b)
        for name in MODELS
        for arm in INSTR
        for kind in KINDS
        for b in range(4)
    ]
    Random(121417).shuffle(jobs)

    def one(job):
        name, arm, kind, b = job
        key = f"{name}-{arm}-{kind}-{b}"
        a = request(store, key, MODELS[name], INSTR[arm], batch(data, kind, b), SCHEMA)
        if set(a) != set(SCHEMA["properties"]) or any(
            len(x) != 6 or set(x) - set("01") for x in a.values()
        ):
            raise ValueError("invalid binary response")
        return key, a

    answers = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, j) for j in jobs]
        for f in as_completed(futures):
            key, a = f.result()
            answers[key] = a
            if limit:
                print(len(answers), key, flush=True)
    answers = dict(sorted(answers.items()))
    write_once(DIR / "answers.json", answers)
    write_once(DIR / "seal.json", dict(plan=digest(plan), answers=digest(answers)))
    return answers


def local_texts():
    return {
        f"{arm}-{kind}-{i}": ins
        + " Output only six digits.\n"
        + json.dumps(tasks[kind], separators=(",", ":"))
        for i, (tasks, truth) in enumerate(panel())
        for arm, ins in INSTR.items()
        for kind in KINDS
    }


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--max-calls", type=int, default=0)
    a.add_argument("--workers", type=int, default=1)
    args = a.parse_args()
    freeze(args.max_calls, args.workers)
