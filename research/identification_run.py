"""Seal matched inputs, generate one simultaneous set per arm, and judge anonymized swaps."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from research import economic_eval as ev, identification as exp, statement_study as study
from research.counterfactual import digest
from research.counterfactual_run import write_once

SEED = "two-business-lines-20261214"
RULES = [
    "Eight issuers unseen in #89, historical development only. Q1 -> fiscal Q2. One set per arm.",
    "Same evidence, thresholds, computed table, schema, model and call count. No repairs.",
    "A,B and residual Q2 references carry forward each line's own Q1 YoY.",
    "Revenue zone: delta vs total reference divided by prior Q2 total, bands +/-1pp inclusive.",
    "Line signatures: deltas divided by prior Q2 total, bands +/-0.25pp inclusive.",
    "Structural pair: two verified note quotes (>=6 chars) on different focus lines, nonempty hypotheses, different mechanisms and signatures.",
    "Primary: share of all 4 slots per event passing structural checks and both orderings for both judges marking distinct and linked. Missing fails. Also report per judge.",
    "Secondary: swapped preference by judge; disagree=tie. RPS for revenue and fractional top credit. Invalid forecast worst RPS.",
    "Check both signatures on the realized revenue stance only, excluding wait. Keep neither and missing. First path is prechosen, never count post-hoc matching as a hit.",
    "Report strict matches separately. Event paired differences, exact sign flips and descriptive issuer bootstrap, no tuning or generalization claims.",
]


def design(cases):
    rng = random.Random(SEED)
    order = {}
    for judge in study.JUDGES:
        ids = [c.issuer for c in cases]
        rng.shuffle(ids)
        for n, issuer in enumerate(ids):
            order[issuer + "-" + judge] = list(exp.ARMS[:: 1 if n % 2 == 0 else -1])
    return dict(
        seed=SEED,
        order=order,
        generator=study.GENERATOR,
        judges=study.JUDGES,
        prompts=exp.PROMPTS,
        suffix=ev.SUFFIX,
        judge=exp.JUDGE,
        rules=RULES,
        schema=exp.REPLY,
        vote_schema=exp.VOTE,
        cases=[c.packet() for c in cases],
        scripts={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), Path(exp.__file__)]
        },
    )


def run(root, cases, workers=1, limit=0, stop="votes", transport=ev.route):
    if workers < 1 or limit < 0 or stop not in ("plan", "answers", "votes"):
        raise ValueError("invalid runtime settings")
    plan = design(cases)
    write_once(root / "plan.json", plan)
    print("Plan digest", digest(plan), flush=True)
    if stop == "plan":
        return
    store = ev.Store(root, transport=transport, max_calls=limit)
    rng = random.Random(SEED + "-jobs")

    def generate(job):
        c, method = job
        return study.request(
            store, c.issuer + "-" + method, study.GENERATOR, exp.PROMPTS[method], c.packet(), exp.REPLY
        )

    def vote(job):
        c, j, k = job
        tag = c.issuer + "-" + j
        a, b = plan["order"][tag][:: -1 if k else 1]
        payload = {"case": c.packet(), "left": raw[c.issuer][a], "right": raw[c.issuer][b]}
        return study.request(store, tag + "-" + str(k), study.JUDGES[j], exp.JUDGE, payload, exp.VOTE)

    with ThreadPoolExecutor(workers) as pool:
        jobs = [(c, m) for c in cases for m in exp.ARMS]
        rng.shuffle(jobs)
        raw = {c.issuer: {} for c in cases}
        for (c, m), answer in zip(jobs, pool.map(generate, jobs), strict=True):
            raw[c.issuer][m] = answer
        write_once(root / "answers.json", raw)
        write_once(root / "seal.json", dict(plan=digest(plan), answers=digest(raw)))
        print("Answers sealed", digest(raw), flush=True)
        if stop == "votes":
            jobs = [(c, j, k) for c in cases for j in study.JUDGES for k in (0, 1)]
            rng.shuffle(jobs)
            results = dict(
                ("-".join((c.issuer, j, str(k))), r)
                for (c, j, k), r in zip(jobs, pool.map(vote, jobs), strict=True)
            )
            write_once(root / "votes.json", results)
    print("New model calls", store.calls, flush=True)
    return raw


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--inputs", type=Path, default=exp.INPUTS)
    p.add_argument("--until", choices=("plan", "answers", "votes"), default="votes")
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--max-calls", type=int, default=0)
    args = p.parse_args()
    run(args.root, exp.cases(args.inputs), args.workers, args.max_calls, args.until)
