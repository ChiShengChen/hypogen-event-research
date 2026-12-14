"""Reproduce PR 89's joint prompts with Astra and a common Sol/Luna judging panel."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from research import economic_eval as ev, identification as spec, identification_joint as joint
from research import statement_study as api
from research.counterfactual import digest
from research.counterfactual_run import write_once

BASE = "2686ab11c511067af74740b59331e910e63010a6"
ARCHIVE = Path("docs/experiments/statement-identification/audit.zip")
ARCHIVE_SHA = "254a8a20abb553ebfa7fe6e04d61abb46661b57b284576bda5bf50147e9729d4"
SEED = "astra-joint-same-packet-20261214"
GENERATORS = {k: ev.MODELS[k] for k in ("Astra", "Terra")}
PANEL = {k: ev.MODELS[k] for k in ("Sol", "Luna")}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def design(cases):
    if sha(ARCHIVE) != ARCHIVE_SHA or set(GENERATORS.values()) & set(PANEL.values()):
        raise ValueError("archive or panel mismatch")
    plan = joint.design(cases)
    with zipfile.ZipFile(ARCHIVE) as z:
        if json.loads(z.read("joint/plan.json")) != plan:
            raise ValueError("must run at published PR 89 revision")
    order = {k: v for k, v in plan["order"].items() if k.endswith("-Sol")}
    keys = [c.issuer + "-Luna" for c in cases]
    random.Random(SEED).shuffle(keys)
    for i, key in enumerate(keys):
        order[key] = list(spec.ARMS[:: 1 if i % 2 == 0 else -1])
    plan.pop("generator")
    plan["rules"][
        0
    ] = "Historical reuse of all eight joint-development cases, one set per method and generator."
    plan["scripts"]["run.py"] = sha(Path(__file__))
    plan.update(
        base=BASE,
        seed=SEED,
        generators=GENERATORS,
        judges=PANEL,
        order=order,
        archive=ARCHIVE_SHA,
        purpose="Primary comparison: joint prompt versus structured direct on gpt-6.2-astra. "
        "Use unmodified PR 89 joint packets, scoring rules, prompts and schemas. "
        "Re-use original Terra generations and Terra/Sol ballots only. "
        "Luna and Sol judge both backbones in balanced matched orders. No self-judging. "
        "No Astra vs Terra head-to-head preference inferred from within-model ballots. "
        "Strict pair rate is primary. Preference, RPS and joint hits are secondary.",
    )
    return plan


def prior(root, cases):
    # Materialize only historical Terra generations and corresponding Sol ballots.
    with zipfile.ZipFile(ARCHIVE) as z:
        old = json.loads(z.read("joint/answers.json"))
        votes = json.loads(z.read("joint/votes.json"))
        for c in cases:
            for tag in (*spec.ARMS, "Sol-0", "Sol-1"):
                name = c.issuer + "-" + tag
                r = json.loads(z.read("joint/calls/" + name + ".json"))
                target = old[c.issuer][tag] if tag in spec.ARMS else votes[name]
                if r["result"] != target:
                    raise ValueError(name)
                write_once(root / "calls" / ("Terra-" + name + ".json"), r)


def run(root, workers=1, limit=0, transport=ev.route):
    if workers < 1 or limit < 0:
        raise ValueError("invalid runtime settings")
    cases = spec.cases()
    plan = design(cases)
    write_once(root / "plan.json", plan)
    print("Plan sealed", digest(plan), flush=True)
    prior(root, cases)
    store = ev.Store(root, transport=transport, max_calls=limit)
    rng = random.Random(SEED + "-jobs")
    raw = {g: {c.issuer: {} for c in cases} for g in GENERATORS}

    def generate(job):
        g, c, m = job
        return api.request(
            store, f"{g}-{c.issuer}-{m}", GENERATORS[g], joint.PROMPTS[m], joint.packet(c), spec.REPLY
        )

    def vote(job):
        g, c, j, k = job
        tag = c.issuer + "-" + j
        x, y = plan["order"][tag][:: -1 if k else 1]
        d = raw[g][c.issuer]
        data = {"case": joint.packet(c), "left": d[x], "right": d[y]}
        return api.request(store, f"{g}-{tag}-{k}", PANEL[j], spec.JUDGE, data, spec.VOTE)

    def stage(jobs, fn):
        rng.shuffle(jobs)
        pending = {pool.submit(fn, job): job for job in jobs}
        errors = []
        for i, f in enumerate(as_completed(pending), 1):
            job = pending[f]
            try:
                yield job, f.result()
            except Exception as e:
                errors.append((job[0], job[1].issuer, type(e).__name__, str(e)[:140]))
            if i % 8 == 0:
                print(fn.__name__, i, "/", len(jobs), "errors", len(errors), flush=True)
        if errors:
            raise RuntimeError(errors[:3])

    with ThreadPoolExecutor(workers) as pool:
        for (g, c, m), result in stage(
            [(g, c, m) for c in cases for g in GENERATORS for m in spec.ARMS], generate
        ):
            raw[g][c.issuer][m] = result
        write_once(root / "answers.json", raw)
        write_once(root / "seal.json", dict(plan=digest(plan), answers=digest(raw)))
        print("Answers sealed", digest(raw), flush=True)
        jobs = [(g, c, j, k) for g in GENERATORS for c in cases for j in PANEL for k in (0, 1)]
        votes = {f"{g}-{c.issuer}-{j}-{k}": r for (g, c, j, k), r in stage(jobs, vote)}
        write_once(root / "votes.json", votes)
    print("Verified, new calls", store.calls, flush=True)
    return raw, votes, plan


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-calls", type=int, default=0)
    a = p.parse_args()
    run(a.root, a.workers, a.max_calls)
