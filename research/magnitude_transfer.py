"""Precommitted one-bit replication. Replay is offline unless --limit is set."""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from random import Random

from research.decision_inputs import fingerprint
from research.decision_utility import save
from research.issuer_questions import substitute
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

ROOT = Path("docs/experiments/magnitude-transfer")
SOURCE = Path("benchmarks/magnitude_transfer.csv")
SEED = 20261216
PRICE = "abs(P) >= B"
LABELS = {
    "Nestle": "V=real internal growth (includes mix), M=net acquisitions and divestments",
    "LANXESS": "V=volume, M=portfolio changes",
}
ARMS = ("native", "threshold", "price")


def ticks(x):
    t = Decimal(x) * 10
    if not t.is_finite() or int(t) != t:
        raise ValueError(x)
    return int(t)


def read_cases():
    with SOURCE.open() as f:
        raw = list(csv.DictReader(f))
    if len({r["id"] for r in raw}) != len(raw):
        raise ValueError("case key reused")
    cases, audit = {}, []
    for r in raw:
        key = r["id"]
        common = {k: r[k] for k in ("id", "issuer", "year", "window", "segment")}
        row = dict(**common, actual="", residual_pp="", status="missing")
        if all(r[k] for k in KEYS):
            y = {k: ticks(r[k]) for k in KEYS}
            total = sum(y.values())
            gap = ticks(r["reported_pct"]) - total
            if abs(gap) > (3 if r["issuer"] == "Nestle" else 12):
                raise ValueError((key, gap))
            out = max(abs(y[k]) for k in "PM") > 200
            row.update(
                actual=leaders(y),
                residual_pp=gap / 10,
                status="outside" if out else "ok",
            )
            if not out:
                cases[key] = dict(**common, y=y, total=total, scale=10, eps=3)
        audit.append(row)
    return cases, audit


def prompt(arm, issuer):
    return PROMPTS[arm].replace("V=volume, M=mix", LABELS[issuer])


def design(visible):
    rng = Random(SEED)
    plan = {}
    for issuer in LABELS:
        ids = [i for i, (name, x) in visible.items() if name == issuer]
        rng.shuffle(ids)
        n = (len(ids) + 6) // 7
        for j, i in enumerate(ids):
            menu = QUESTIONS.copy()
            rng.shuffle(menu)
            # Each batch contains at most one presentation of a given source row.
            plan[i] = dict(
                issuer=issuer,
                batch=f"{issuer[0]}{j%n}",
                item=f"T{j//n}",
                bridge=visible[i][1],
                menu=dict(zip(ABC, menu)),
            )
    if set(plan) != set(visible):
        raise ValueError("unknown source")
    return plan


def lock():
    cases, audit = read_cases()
    visible = {i: (r["issuer"], packet(r, "VF", bound=20)) for i, r in cases.items()}
    plan = design(visible)
    write_once(
        ROOT / "design.json",
        dict(
            model=MODEL,
            seed=SEED,
            plan=plan,
            source=fingerprint(SOURCE),
            protocol=fingerprint(ROOT / "PLAN.md"),
            code=fingerprint(Path(__file__)),
            suffix=ev.SUFFIX,
            instructions={
                s: {a: prompt(a, s) for a in ("initial", "ordinary", "update")}
                for s in LABELS
            },
        ),
    )
    save(ROOT / "audit.csv", audit)
    return plan


def decisions(plan, ordinary):
    selected = {}
    for i, t in plan.items():
        for c in CUES:
            key = f"ordinary-{t['batch']}-{c}"
            q = t["menu"][ordinary[key][t["item"]]]
            selected[i, c] = dict(native=q, threshold=substitute(q), price=PRICE)
    return selected


def jobs(plan, arm, first=None, choices=None, truth=None):
    if (arm == "initial") != (first is None) or (arm == "update") != (
        choices is not None and truth is not None
    ):
        raise ValueError("stage mismatch")
    if arm != "update" and (truth is not None or choices is not None):
        raise ValueError("early reveal")
    rng = Random(SEED + 1)
    groups = {}
    index = {}
    for i, t in plan.items():
        for c in CUES:
            tag = t["batch"] + "-" + c
            item = t["item"]
            data = t["bridge"].copy()
            if c != "none":
                data["analyst_tip"] = c
            if first is not None:
                data["first"] = first["initial-" + tag][item]
            if arm == "ordinary":
                data["menu"] = t["menu"]
            qs = [None] if choices is None else sorted(set(choices[i, c].values()))
            rng.shuffle(qs)
            for j, q in enumerate(qs):
                key = arm + "-" + tag
                single = data.copy()
                if q is not None:
                    key += "-" + str(j)
                    y = truth[i]["y"]
                    single.update(
                        disclosure=q,
                        answer=bit(q, y["P"], y["M"], max(abs(y["V"]), abs(y["F"]))),
                    )
                    index[i, c, q] = (key, item)
                name, batch = groups.setdefault(key, (t["issuer"], {}))
                if name != t["issuer"] or item in batch:
                    raise ValueError("collision")
                batch[item] = single
    return groups, index


def stage(arm, groups, workers, limit):
    store = ev.Store(ROOT, max_calls=limit)
    keys = sorted(groups)
    Random(SEED).shuffle(keys)
    missing = sum(not (ROOT / "calls" / (k + ".json")).exists() for k in keys)
    if missing > limit:
        raise ValueError(f"offline replay needs {missing} more {arm} responses")

    def one(key):
        issuer, data = groups[key]
        out = request(
            store, key, MODEL, prompt(arm, issuer), data, schema_for(arm, data)
        )
        if set(out) != set(data):
            raise ValueError(key)
        for result in out.values():
            if arm == "ordinary":
                if result not in list(ABC):
                    raise ValueError(key)
            elif (
                result["top"] not in list(KEYS)
                or not 0 <= result["Confidence"] <= 100
                or len(result["feasible"]) != 4
                or set(result["feasible"]) - set("01")
            ):
                raise ValueError(key)
        if missing:
            print(key, flush=True)
        return key, out

    with ThreadPoolExecutor(max_workers=workers) as pool:
        answers = dict(pool.map(one, keys))
    write_once(
        ROOT / (arm + "_seal.json"),
        dict(prompts=digest(groups), answers=digest(answers), batches=len(keys)),
    )
    return answers


def run(through="update", limit=0, workers=1):
    plan = lock()
    print("eligible", len(plan), flush=True)
    if through == "plan":
        return

    def execute(arm, groups):
        return stage(arm, groups, workers, limit if through == arm else 0)

    first = execute("initial", jobs(plan, "initial")[0])
    if through == "initial":
        return
    native = execute("ordinary", jobs(plan, "ordinary", first)[0])
    choices = decisions(plan, native)
    write_once(
        ROOT / "choices.json", [dict(id=i, cue=c, **s) for (i, c), s in choices.items()]
    )
    if through == "ordinary":
        return
    truth, _ = read_cases()
    groups, index = jobs(plan, "update", first, choices, truth)
    after = execute("update", groups)
    return plan, first, choices, groups, index, after


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("through", choices=["plan", "initial", "ordinary", "update"])
    cli.add_argument("--workers", type=int, default=1)
    cli.add_argument(
        "--limit", type=int, default=0, help="new requests for the named stage only"
    )
    run(**vars(cli.parse_args()))
