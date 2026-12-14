"""Paired center versus width transfer on preselected issuers. No Q2 outcome input."""

import argparse
import hashlib
import random
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from research import (
    joint_forecast as jf,
    joint_distribution as d,
    joint_diagnostics as aux,
)
from research import (
    identification as sp,
    identification_joint as joint,
    economic_eval as ev,
)
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_study import request

ROOT = Path("docs/experiments/joint-forecast-transfer")
INPUT = Path("benchmarks/joint_transfer_2026.json")
SCHEMA = {"numeric": jf.NUMREPLY, "direct": sp.REPLY}
ISSUERS = ("MSFT", "NVDA", "META", "TSLA", "AMD", "PEP", "KO", "PG")
METHODS = {
    "direct": "direct",
    "numeric_native": "numeric",
    "numeric_joint": "numeric",
    "fixed_width": "numeric",
    "prior": "numeric",
}


def design(root, cases):
    if tuple(c.issuer for c in cases) != ISSUERS:
        raise ValueError("incorrect cohort")
    return dict(
        protocol=(root / "protocol.md").read_text(),
        base="44657332e39ba31824bdc16f4154ffc5676ced5a",
        model=jf.MODEL,
        seed=jf.SEED,
        cases=[joint.packet(c) for c in cases],
        schemas=SCHEMA,
        prompts={k: jf.PROMPTS[k] for k in SCHEMA},
        suffix=ev.SUFFIX,
        scripts={
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (
                Path(__file__),
                Path(jf.__file__),
                Path(d.__file__),
                Path(aux.__file__),
            )
        },
    )


def project(c, answer):
    shifts = answer["numeric"]["shift"]
    if d.params(shifts)[1]:
        raise ValueError("invalid growth quantiles")
    laws = {
        "numeric_joint": d.distribution(c, shifts),
        "fixed_width": d.distribution(c, aux.ablate(shifts, True, False)),
        "prior": d.distribution(c),
    }
    out = {}
    for m, arm in METHODS.items():
        a = answer[arm]
        law = laws.get(m, laws["numeric_joint"] if arm == "numeric" else laws["prior"])
        fc = d.Forecast.model_validate(a["forecast"])
        probs = law["total"] if m in laws else [getattr(fc, k) / 100 for k in d.ZONES]
        states = {s: d.candidates(c, a, s, law) for s in jf.S}
        for state in states.values():
            state["pick"] = state["rerank" if m in laws else "first"]
        out[m] = dict(arm=arm, probs=probs, states=states)
    return dict(laws=laws, methods=out)


def freeze(root=ROOT, limit=0, workers=1):
    cases = sp.cases(INPUT)
    plan = design(root, cases)
    write_once(root / "plan.json", plan)
    print("Plan", digest(plan), flush=True)
    store = ev.Store(root, max_calls=limit)
    jobs = [(c, m) for c in cases for m in SCHEMA]
    random.Random(jf.SEED).shuffle(jobs)

    def one(c, m):
        return request(
            store,
            f"{c.issuer}-{m}",
            jf.MODEL,
            jf.PROMPTS[m],
            joint.packet(c),
            SCHEMA[m],
        )

    replies = {}
    with ThreadPoolExecutor(workers) as pool:
        jobs = {pool.submit(one, c, m): (c.issuer, m) for c, m in jobs}
        for f in as_completed(jobs):
            replies[jobs[f]] = f.result()
            print(len(replies), jobs[f], flush=True)
    ans = {c.issuer: {m: replies[c.issuer, m] for m in SCHEMA} for c in cases}
    write_once(root / "answers.json", ans)
    pred = {c.issuer: project(c, ans[c.issuer]) for c in cases}
    write_once(root / "predictions.json", pred)
    seal = dict(plan=digest(plan), answers=digest(ans), predictions=digest(pred))
    write_once(root / "forecast_seal.json", seal)
    print("Locked", seal, "new calls", store.calls)
    return pred, ans


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--max-calls", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    freeze(limit=a.max_calls, workers=a.workers)
