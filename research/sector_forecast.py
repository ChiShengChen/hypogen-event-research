"""Single-issuer sector transfer. Generation never opens a target filing."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from hashlib import sha256
from pathlib import Path
from random import Random

from research import economic_eval as ev
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_evaluation import read
from research.statement_study import request

ROOT = Path("docs/experiments/cross-sector")
NAMES = "TXN INTC MPWR ON HD LOW TGT BBY HAL NOV LBRT NINE ITW MMM CMI WHR".split()
MODELS = {k: ev.MODELS[k] for k in ("Astra", "Terra", "Sol", "Luna")}
FIELDS = ("R", "C", "E", "O")
SCHEMA = ev._object(
    **{k: {"type": "number"} for k in FIELDS},
    mechanism={"type": "string"},
    falsifier={"type": "string"},
)
TASK = """Forecast one anonymous firm's next reported quarter using only these data. No calendar or company guessing, tools, or invented facts. USD millions, quarterly levels. R is revenue, C is reported cost of sales/services, O is operating profit, E = R - C - O is residual net operating burden. E and O may be negative. p and last are the previous quarter a year ago and now. prior is the target quarter one year ago. anchor carries over the last year-on-year R and C ratios and absolute change in E to prior. Forecast absolute R,C,E,O, one most likely scenario. Minimize combined absolute revenue and profit errors. Also aim to get each direction relative to anchor (flat within 1% of prior R) and both amounts within 3% and 2% of prior R respectively. Supply a short mechanism and a numerical condition that would refute it, in Traditional Chinese, one short sentence each."""
PROMPTS = {
    "direct": TASK + " Use your best direct estimates.",
    "economic": TASK
    + " First contrast seasonality against recent growth. Check whether cost intensity or the residual burden reflects a potentially temporary shock. Quantify how an incremental revenue dollar translates to profit. Identify the break-even cost or margin that could reverse your hypothesis. Compute O from R minus C minus E. Do not assume price, volume or one-off events were observed.",
}


def source(year, q):
    rows = read(Path(f"benchmarks/sector_{year}q{q}.json"))
    if [r["ticker"] for r in rows] != NAMES:
        raise ValueError("different cohort")
    for r in rows:
        end, reported = map(date.fromisoformat, [r["period"], r["filed"]])
        if (
            (r["year"], r["q"]) != (year, q)
            or not 0 < (reported - end).days < 90
            or end.year != year
            or abs(end.month - 3 * q) > 2
        ):
            raise ValueError("filing timing")
        if (
            not r["url"].startswith("https://www.sec.gov/Archives/")
            or end.strftime("%Y%m%d") not in r["url"]
        ):
            raise ValueError("source date")
        for v in (r["values"], r["comparative"]):
            if not (v["R"] > 0 and v["C"] > 0 and v["O"] <= v["R"]):
                raise ValueError("check units")
    return rows


def full(v):
    return dict(v, E=round(v["R"] - v["C"] - v["O"], 8))


def cases(q):
    if q not in (2, 3):
        raise ValueError(q)
    out = {}
    for x, t in zip(source(2025, q - 1), source(2024, q), strict=True):
        if not t["filed"] < x["filed"] or x["sector"] != t["sector"]:
            raise ValueError("future info")
        p, l, b = map(full, (x["comparative"], x["values"], t["values"]))
        a = {k: b[k] * l[k] / p[k] for k in ("R", "C")}
        a["E"] = b["E"] + l["E"] - p["E"]
        a["O"] = a["R"] - a["C"] - a["E"]
        out[x["ticker"]] = dict(
            sector=x["sector"],
            p=p,
            last=l,
            prior=b,
            anchor={k: round(v, 6) for k, v in a.items()},
        )
    return out


def freeze(q, limit=0, workers=1):
    data = cases(q)
    folder = ROOT / f"q{q}"
    plan = dict(
        cases=data,
        models=MODELS,
        prompts=PROMPTS,
        schema=SCHEMA,
        suffix=ev.SUFFIX,
        protocol=(ROOT / "PLAN.md").read_text(),
        code=sha256(Path(__file__).read_bytes()).hexdigest(),
        sources=digest([source(2025, q - 1), source(2024, q)]),
    )
    write_once(folder / "plan.json", plan)
    store = ev.Store(folder, max_calls=limit)
    jobs = [(name, k, m) for name in MODELS for k in data for m in PROMPTS]
    Random(1214 + q).shuffle(jobs)

    def one(job):
        name, k, m = job
        key = f"{name}-{k}-{m}"
        return key, request(store, key, MODELS[name], PROMPTS[m], data[k], SCHEMA)

    results = {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, j) for j in jobs]
        for job in as_completed(futures):
            key, answer = job.result()
            results[key] = answer
            if limit:
                print(len(results), key, flush=True)
    ordered = dict(sorted(results.items()))
    write_once(folder / "answers.json", ordered)
    write_once(folder / "seal.json", dict(plan=digest(plan), answers=digest(ordered)))
    return ordered


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("q", type=int)
    p.add_argument("--max-calls", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    freeze(a.q, a.max_calls, a.workers)
