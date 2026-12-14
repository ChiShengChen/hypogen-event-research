"""One-shot four-stance comparison. Run from the repository root. Zero new calls by default."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from research import economic_eval as ev, statement_generation as gen
from research.counterfactual_run import write_once

FILES = ("earnings_residual_cases.csv", "earnings_turns_cases.csv")
PUBLIC = ("case", "outlook_date", "guide_low_m", "guide_high_m", "margin_low", "margin_high",
          "outlook_source", "mix_up")
GENERATOR = ev.MODELS["Terra"]
JUDGES = {k: ev.MODELS[k] for k in ("Sol", "Astra")}
SEED = "statement-v1-20261214"
ARM = "grounded"
CONTROL = "direct"


def rows(name):
    with (Path("benchmarks") / name).open(encoding="utf-8-sig", newline="") as fp:
        yield from csv.DictReader(fp)


def snapshot(row, ledger):
    issuer, year, _ = row["case"].split("-")
    cutoff = date.fromisoformat(row["outlook_date"])
    lo, hi = row["guide_low_m"], row["guide_high_m"]
    text = f"公司第三季合併營收指引為 {lo} 至 {hi} 百萬美元。"
    margin = None
    if row["margin_low"] and row["margin_high"]:
        a, b = Decimal(row["margin_low"]), Decimal(row["margin_high"])
        margin = (a + b) / 2
        text += f"第三季 GAAP 毛利率指引範圍 {100*a}% 至 {100*b}%。"
    evidence = {"G": gen.Source(source=row["outlook_source"], available=cutoff, text=text)}
    if row["mix_up"]:
        evidence["M"] = gen.Source(source=row["outlook_source"], available=cutoff, text=row["mix_up"])
    for i, entry in enumerate(e for e in ledger if e["case"] == row["case"]):
        evidence[f"D{i}"] = gen.Source(source=entry["source"], available=entry["available_on"],
                                      text=entry["observation"])
    return gen.Snapshot(id=row["case"], issuer=issuer, cutoff=cutoff, deadline=cutoff + timedelta(days=210),
                        target=f"{issuer} 在 {year} 年這次 Q2 公告所屬財年的第四季",
                        low_m=lo, high_m=hi, margin_reference=margin, evidence=evidence)


def inputs():
    # Positive allowlist. No actual release date, period-end surprise, realized value or target URL.
    ledger = list(rows("earnings_residual_driver_ledger.csv"))
    cases = [snapshot({k: r[k] for k in PUBLIC}, ledger) for name in FILES for r in rows(name)]
    if len(cases) != len({c.id for c in cases}):
        raise ValueError("duplicate event")
    return cases


def design(cases):
    rng = random.Random(SEED)
    order = {}
    for judge in JUDGES:
        indices = list(range(len(cases)))
        rng.shuffle(indices)
        for i, index in enumerate(indices):
            order[f"{cases[index].id}-{judge}"] = [CONTROL, ARM] if i % 2 else [ARM, CONTROL]
    return {"base": "602f259559d4a6bdfa1a25e1f5fa5399241f045e",
            "scripts": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (Path(__file__), Path(gen.__file__))},
            "generator": GENERATOR, "judges": JUDGES, "order": order, "prompts": gen.PROMPTS,
            "vote_rule": gen.JUDGE, "suffix": ev.SUFFIX, "vote_schema": gen.VOTE,
            "cases": [c.model_dump(mode="json") for c in cases],
            "schemas": {c.id: gen.response_schema(c) for c in cases},
            "plan": [
                "All 18 archival Q2 cases. One Terra answer per method, one simultaneous four-stance set per answer.",
                "Primary: per-event count /4 of pairs with distinct drivers/conditions and linked financial tests. "
                "Require two admissible paths, opposing p_high around 50, different driver families and both "
                "independent swap votes marking distinct and linked. Report judges separately.",
                "Also report four nonempty stances, all eight slots, distinct and opposite gates separately. "
                "Invalid or absent scenarios count zero. No padding, second drafts or post-outcome rewriting.",
                "Per judge, pair preference requires same choice on both presentations, else tie. "
                "Use issuer blocks in descriptive paired intervals. No confirmatory p-values.",
                "Freeze predictions before scoring Q4 revenue vs Q3 reference: below / inclusive within / above. "
                "RPS and top-zone accuracy. Invalid probabilities receive worst RPS and zero hits. "
                "Wait has no state probability. Reference comparisons are uniform and always within.",
                "Secondary tests use Q4 positive operating income, positive diluted EPS or gross margin above "
                "Q3 guide midpoint, conditional on availability. A financial match is not proof of a driver. "
                "Conditional p_high is for prospective question ranking, not an observed likelihood."
            ]}


def request(store, key, model, instruction, payload, schema):
    text = instruction + ev.SUFFIX + json.dumps(payload, ensure_ascii=False)
    expected = hashlib.sha256(text.encode()).hexdigest()
    response = store.call(key, model, text, schema)
    receipt = store.read(f"calls/{key}.json")
    if receipt["model"] != model or receipt["prompt_sha256"] != expected:
        raise ValueError(f"mismatched replay: {key}")
    return response


def run(out, workers=1, limit=0, seal_only=False):
    if workers < 1 or limit < 0:
        raise ValueError("invalid budget")
    cases = inputs()
    protocol = design(cases)
    write_once(out / "plan.json", protocol)
    print("Plan SHA256", hashlib.sha256((out / "plan.json").read_bytes()).hexdigest(), flush=True)
    if seal_only:
        return
    store = ev.Store(out, max_calls=limit)
    rng = random.Random(SEED)
    answers = {}

    def generate(job):
        c, arm = job
        return request(store, f"{c.id}-{arm}", GENERATOR, gen.PROMPTS[arm], c.packet(), gen.response_schema(c))

    def vote(job):
        c, judge, swap = job
        key = f"{c.id}-{judge}"
        order = protocol["order"][key][::-1 if swap else 1]
        data = {"packet": c.packet(), "A": answers[c.id, order[0]], "B": answers[c.id, order[1]]}
        return request(store, f"{key}-{swap}", JUDGES[judge], gen.JUDGE, data, gen.VOTE)

    def stage(jobs, fn):
        rng.shuffle(jobs)
        errors = []
        with ThreadPoolExecutor(workers) as pool:
            pending = [pool.submit(fn, j) for j in jobs]
            for i, (job, task) in enumerate(zip(jobs, pending), start=1):
                try:
                    response = task.result()
                    if fn is generate:
                        answers[job[0].id, job[1]] = response
                except Exception as exc:
                    errors.append(f"{job[0].id} {type(exc).__name__} {str(exc)[:160]}")
                if i % 6 == 0:
                    print(fn.__name__, i, "/", len(jobs), "pending retry", len(errors), flush=True)
        if errors:
            raise RuntimeError(f"{len(errors)} missing calls, resume in the same directory: {errors[:2]}")

    stage([(c, a) for c in cases for a in gen.PROMPTS], generate)
    write_once(out / "predictions.json", {c.id: {a: answers[c.id, a] for a in gen.PROMPTS} for c in cases})
    stage([(c, j, k) for c in cases for j in JUDGES for k in (0, 1)], vote)
    print("Verified all requests. New calls:", store.calls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--max-calls", type=int, default=0)
    parser.add_argument("--seal-only", action="store_true")
    args = parser.parse_args()
    run(args.out, args.workers, args.max_calls, args.seal_only)
