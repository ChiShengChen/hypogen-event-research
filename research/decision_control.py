"""Complete neutral six-query panel. Each update is an isolated, one-bit replay."""

from collections import Counter, defaultdict
from math import fsum, log2
from statistics import mean
import json
from pathlib import Path
from research.decision_utility import (
    ROOT,
    KEYS,
    freeze,
    worlds,
    best,
    mass,
    action,
    save,
)
from research.decision_reveal import cache, prepare
from research.decision_inputs import panel, automotive, receipt, fingerprint
from research.prior_probe import ABC, QUESTIONS, bit, digest, write_once
from research.prior_score import read, assess
from research.revenue_identification import leaders


def prepare_control():
    items, picks, tables = freeze()
    items = {k: v for k, v in items.items() if k[1] == "none"}
    cases = {c["id"]: c for c in [*panel(), *automotive()]}
    need = [dict(id=i, cue=c, letter=l) for i, c in items for l in ABC]
    refs = cache()
    main = json.loads((ROOT / "answers.json").read_text())
    for key, r in main.items():
        i, c, l = key.split("-")
        if c == "none":
            refs[i, c, l] = ("main", key)
    jobs, pointers = prepare(items, need, cases, refs)
    jobs = {"neutral-" + k: v for k, v in jobs.items()}
    # Each model batch contains disjoint segment-quarter ids.
    write_once(
        ROOT / "control_plan.json",
        dict(
            spec=fingerprint(ROOT / "CONTROL.md"),
            code=fingerprint(Path(__file__)),
            requests=digest(jobs),
            n=len(jobs),
            needed=sum(len(d) for _, d in jobs.values()),
            pointers=digest(list(pointers.values())),
        ),
    )
    print(
        "Extra batches",
        len(jobs),
        "responses",
        sum(len(d) for _, d in jobs.values()),
        flush=True,
    )
    return items, tables, cases, main, jobs, pointers


def matrix(prepared, limit=0, workers=1):
    items, tables, cases, main, jobs, pointers = prepared
    obs = receipt(jobs, "control", limit, workers)
    rows = []
    for (i, _, l), (source, name, key) in pointers.items():
        if source == "new":
            name = "neutral-" + name
            pred = obs[name][key]
        elif name == "main":
            pred = main[key]
            source = "main"
            name, key = pred["receipt"], pred["item"]
        else:
            pred = read("calls/" + name + ".json")["result"][key]
        o = tables[i][l]
        y = cases[i]["y"]
        ans = bit(o["question"], y["P"], y["M"], max(abs(y["V"]), abs(y["F"])))
        gold = "".join(o["yes" if ans else "no"]["examples"])
        actual = leaders(y)
        assert set(actual) <= set(gold)
        rows.append(
            dict(
                id=i,
                source=items[i, "none"]["source"],
                letter=l,
                question=o["question"],
                answer=int(ans),
                actual=actual,
                receipt=name,
                item=key,
                origin=source,
                **assess(pred, actual, gold)
            )
        )
    save(ROOT / "matrix.csv", rows)
    return rows


def weighted(task, scale, first, sigma):
    x = task["bridge"]
    b = max(abs(x[k][0]) for k in "VF")
    ws = worlds(x)
    weights = mass(ws, scale, sigma)

    def counts(idx):
        res = Counter()
        for j in idx:
            res[ws[j]["label"]] += weights[j]
        return res

    total = counts(range(len(ws)))
    metrics = {"decision": {}, "information": {}, "falsify": {}}
    for l, q in task["menu"].items():
        parts = {True: [], False: []}
        for j, w in enumerate(ws):
            parts[bit(q, w["P"], w["M"], b)].append(j)
        acc = inf = kill = 0.0
        for idx in parts.values():
            if not idx:
                continue
            joint = counts(idx)
            prob = fsum(joint.values())
            if prob == 0:
                continue
            inf += fsum(
                v * (log2(v) - log2(total[k]) - log2(prob))
                for k, v in joint.items()
                if v > 0
            )
            if all(first not in s for s in joint):
                kill += prob
            acc += max(fsum(v for s, v in joint.items() if k in s) for k in KEYS)
        for metric, value in zip(metrics, (acc, inf, kill)):
            metrics[metric][l] = value
    return {key: best(scores) for key, scores in metrics.items()}


def evaluate(prepared, rows):
    items, _, cases, *_ = prepared
    hit = {(r["id"], r["letter"]): r["hit"] for r in rows}
    policies = []
    for (i, _), item in items.items():

        def record(name, sigma, choices):
            vals = [hit[i, l] for l in choices]
            policies.append(
                dict(
                    id=i,
                    source=item["source"],
                    name=name,
                    sigma=sigma,
                    ties="".join(choices),
                    first=vals[0],
                    random_tie=mean(vals),
                    worst=min(vals),
                    best=max(vals),
                )
            )

        for l, q in item["task"]["menu"].items():
            record(q, "-", l)
        record("astra", "-", item["native"])
        record("random", "-", ABC)
        for sigma in (None, 0.5, 1, 1.5, 2, 3, 4, 6, 8):
            results = weighted(
                item["task"], cases[i]["scale"], item["first"]["top"], sigma
            )
            for key, choices in results.items():
                record(key, sigma or "uniform", choices)
    save(ROOT / "controls.csv", policies)
    d = defaultdict(list)
    for r in policies:
        d[r["source"], r["name"], r["sigma"]].append(r)
    save(
        ROOT / "control_summary.csv",
        [
            dict(
                source=s,
                name=m,
                sigma=t,
                n=len(v),
                **{
                    k: sum(r[k] for r in v)
                    for k in ("first", "random_tie", "worst", "best")
                }
            )
            for (s, m, t), v in d.items()
        ],
    )


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    data = prepare_control()
    if not a.plan:
        evaluate(data, matrix(data, a.limit, a.workers))
