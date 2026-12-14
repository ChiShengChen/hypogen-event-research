"""Single-answer transfer test. Fix every query before constructing disclosures."""

import argparse
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from random import Random

from research.decision_control import weighted
from research.decision_inputs import fingerprint
from research.decision_utility import save
from research.prior_probe import (
    ABC,
    CUES,
    KEYS,
    MODEL,
    PROMPTS,
    QUESTIONS,
    bit,
    digest,
    ev,
    request,
    schema_for,
    write_once,
)
from research.revenue_identification import leaders
from research.revenue_panel import packet

ROOT = Path("docs/experiments/issuer-transfer")
SOURCE = Path("benchmarks/issuer_transfer.csv")
SEED = 20261215
LABELS = {
    "BASF": "M=portfolio changes, F=currency",
    "GM": "M=mix, F=other sales effects",
    "Michelin": "M=tire mix, F=currency",
}
METHODS = ("astra", "price", "mix", "decision", "information", "falsify", "uniform")


def raw():
    with SOURCE.open() as f:
        return list(csv.DictReader(f))


def normalize(rows):
    out = {}
    checks = []
    for r in rows:
        i = r["id"]
        assert i not in out
        factor = D(100) / D(r["base"])
        parts = {k: D(r[k]) for k in KEYS}
        y = {
            k: int(
                (D(1000) * v / D(r["base"])).to_integral_value(rounding=ROUND_HALF_UP)
            )
            for k, v in parts.items()
        }
        gap = D(r["reported_change"]) - sum(parts.values()) - D(r["excluded"])
        if (
            abs(gap)
            > {"BASF": D("0.25"), "GM": D("201"), "Michelin": D("1")}[r["issuer"]]
        ):
            raise ValueError((i, gap))
        reject = " ".join(k for k in "PM" if abs(y[k]) > 200)
        checks.append(
            dict(
                id=i,
                issuer=r["issuer"],
                endpoint=r["endpoint"],
                window=r["window"],
                segment=r["segment"],
                **y,
                bridge=sum(y.values()),
                residual_pp=round(float(factor * gap), 6),
                actual=leaders(y),
                raw_actual=leaders(parts),
                out_of_range=reject,
            )
        )
        if not reject:
            out[i] = dict(
                issuer=r["issuer"], y=y, scale=10, total=sum(y.values()), eps=3
            )
    return out, checks


def masked(cases):
    return {
        i: dict(issuer=r["issuer"], bridge=packet(r, "VF", bound=20))
        for i, r in cases.items()
    }


def design(visible):
    rng = Random(SEED)
    result = {}
    for name in LABELS:
        ids = [i for i, r in visible.items() if r["issuer"] == name]
        rng.shuffle(ids)
        groups = (len(ids) + 6) // 7
        for j, i in enumerate(ids):
            qs = QUESTIONS.copy()
            rng.shuffle(qs)
            order = list(ABC)
            rng.shuffle(order)
            result[i] = dict(
                **visible[i],
                batch=f"{name[0]}{j%groups}",
                item=f"T{j//groups}",
                menu=dict(zip(ABC, qs)),
                order=order,
            )
    return result


def prompt(arm, issuer):
    return PROMPTS[arm].replace("M=mix, F=currency", LABELS[issuer])


def lock():
    cases, checks = normalize(raw())
    plan = design(masked(cases))
    write_once(
        ROOT / "design.json",
        dict(
            seed=SEED,
            model=MODEL,
            methods=list(METHODS),
            plan=plan,
            source=fingerprint(SOURCE),
            protocol=fingerprint(ROOT / "PLAN.md"),
            code=fingerprint(Path(__file__)),
            prompts={
                s: {k: prompt(k, s) for k in ("initial", "ordinary", "update")}
                for s in LABELS
            },
            suffix=ev.SUFFIX,
        ),
    )
    save(ROOT / "audit.csv", checks)
    return plan


def jobs(plan, arm, initial=None, truth=None):
    if (arm == "update") != (truth is not None) or (arm == "initial") != (
        initial is None
    ):
        raise ValueError("invalid stage")
    out = {}
    for i, t in plan.items():
        for c in CUES:
            for j in range(6 if arm == "update" else 1):
                data = t["bridge"].copy()
                if c != "none":
                    data["analyst_tip"] = c
                if initial is not None:
                    data["first"] = initial["initial-" + t["batch"] + "-" + c][
                        t["item"]
                    ]
                key = arm + "-" + t["batch"] + "-" + c
                if arm == "ordinary":
                    data["menu"] = t["menu"]
                if arm == "update":
                    key += "-" + str(j)
                    y = truth[i]["y"]
                    q = t["menu"][t["order"][j]]
                    data.update(
                        disclosure=q,
                        answer=bit(q, y["P"], y["M"], max(abs(y["V"]), abs(y["F"]))),
                    )
                name, batch = out.setdefault(key, (t["issuer"], {}))
                assert name == t["issuer"] and t["item"] not in batch
                batch[t["item"]] = data
    return out


def stage(arm, all_jobs, limit=0, workers=1):
    store = ev.Store(ROOT, max_calls=limit)

    def one(key):
        issuer, data = all_jobs[key]
        answer = request(
            store, key, MODEL, prompt(arm, issuer), data, schema_for(arm, data)
        )
        if set(answer) != set(data):
            raise ValueError(key)
        if limit:
            print(key, flush=True)
        return key, answer

    keys = sorted(all_jobs)
    Random(SEED).shuffle(keys)
    if (
        limit
        and sum(not (ROOT / "calls" / (k + ".json")).exists() for k in keys) > limit
    ):
        raise ValueError("budget smaller than stage")
    with ThreadPoolExecutor(max_workers=workers) as ex:
        values = dict(ex.map(one, keys))
    write_once(
        ROOT / (arm + "_seal.json"),
        dict(prompts=digest(all_jobs), answers=digest(values), batches=len(keys)),
    )
    return values


def select(plan, initial, ordinary):
    rows = []
    for i, t in plan.items():
        for c in CUES:
            tag = t["batch"] + "-" + c
            first = initial["initial-" + tag][t["item"]]["top"]
            native = ordinary["ordinary-" + tag][t["item"]]
            g = weighted(t, 10, first, 2)
            u = weighted(t, 10, first, None)
            inv = {v: k for k, v in t["menu"].items()}
            sets = dict(
                astra=[native],
                price=[inv["abs(P) >= B"]],
                mix=[inv["abs(M) >= B"]],
                **g,
                uniform=u["decision"],
            )
            for m in METHODS:
                choices = sets[m]
                rows.append(
                    dict(
                        id=i,
                        cue=c,
                        first=first,
                        method=m,
                        letter=choices[0],
                        optimal="".join(choices),
                        question=t["menu"][choices[0]],
                    )
                )
    return rows


def run(through="update", limit=0, workers=1):
    plan = lock()
    print("Eligible", len(plan), flush=True)
    if through == "plan":
        return
    first = stage("initial", jobs(plan, "initial"), limit, workers)
    if through == "initial":
        return
    native = stage("ordinary", jobs(plan, "ordinary", first), limit, workers)
    choices = select(plan, first, native)
    write_once(ROOT / "choice_seal.json", dict(digest=digest(choices), n=len(choices)))
    save(ROOT / "choices.csv", choices)
    if through == "ordinary":
        return
    cases, _ = normalize(raw())
    batch = jobs(plan, "update", first, cases)
    after = stage("update", batch, limit, workers)
    return plan, first, choices, batch, after


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--through", choices=["plan", "initial", "ordinary", "update"], default="update"
    )
    cli.add_argument("--limit", type=int, default=0)
    cli.add_argument("--workers", type=int, default=1)
    run(**vars(cli.parse_args()))
