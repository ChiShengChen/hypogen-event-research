"""Separate exploratory stress test for the six complete bridges outside ±20 pp."""

import argparse
import csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from research.magnitude_transfer import (
    ROOT,
    SOURCE,
    KEYS,
    MODEL,
    jobs,
    decisions,
    design,
    packet,
    read_cases,
    ticks,
    prompt,
    schema_for,
    request,
    ev,
    write_once,
    digest,
    save,
    fingerprint,
)
from research.magnitude_score import collect

EXTRA = ROOT / "stress"


def extreme():
    _, audit = read_cases()
    ids = {r["id"] for r in audit if r["status"] == "outside"}
    cases = {}
    with SOURCE.open() as f:
        for row in csv.DictReader(f):
            if row["id"] not in ids:
                continue
            y = {k: ticks(row[k]) for k in KEYS}
            assert 200 < max(abs(y[k]) for k in "PM") <= 1000
            cases[row["id"]] = dict(**row, y=y, total=sum(y.values()), scale=10, eps=3)
    assert set(cases) == ids and len(cases) == 6
    return cases


def run_tail(through="update", limit=0, workers=1):
    cases = extreme()
    plan = design(
        {i: (r["issuer"], packet(r, "VF", bound=100)) for i, r in cases.items()}
    )
    write_once(
        EXTRA / "design.json",
        dict(
            plan=plan,
            model=MODEL,
            source=fingerprint(SOURCE),
            protocol=fingerprint(EXTRA / "PLAN.md"),
            code=fingerprint(Path(__file__)),
        ),
    )
    if through == "plan":
        return
    store = ev.Store(EXTRA, max_calls=limit)

    def stage(arm, batches):
        def one(key):
            issuer, data = batches[key]
            out = request(
                store, key, MODEL, prompt(arm, issuer), data, schema_for(arm, data)
            )
            if set(out) != set(data):
                raise ValueError(key)
            return key, out

        todo = sum(not (EXTRA / "calls" / (k + ".json")).is_file() for k in batches)
        if (arm == "update" and through != "update") or todo > limit - store.calls:
            raise ValueError("request limit or stage")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            answers = dict(pool.map(one, sorted(batches)))
        write_once(
            EXTRA / (arm + "_seal.json"),
            dict(
                prompts=digest(batches), answers=digest(answers), batches=len(batches)
            ),
        )
        print(arm, len(batches), flush=True)
        return answers

    first = stage("initial", jobs(plan, "initial")[0])
    ordinary = stage("ordinary", jobs(plan, "ordinary", first)[0])
    choices = decisions(plan, ordinary)
    write_once(
        EXTRA / "choices.json",
        [dict(id=i, cue=c, **a) for (i, c), a in choices.items()],
    )
    if through == "ordinary":
        return
    groups, index = jobs(plan, "update", first, choices, cases)
    after = stage("update", groups)
    out = list(collect((plan, first, choices, groups, index, after), cases))
    save(EXTRA / "outcomes.csv", out)
    for cue in ("all", "none", "M", "P"):
        t = [r for r in out if cue == "all" or r["cue"] == cue]
        print(
            cue,
            tuple(
                sum(r[k + "_hit"] for r in t) for k in ("native", "threshold", "price")
            ),
        )
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("through", choices=("plan", "ordinary", "update"))
    cli.add_argument("--limit", type=int, default=0)
    cli.add_argument("--workers", type=int, default=1)
    run_tail(**vars(cli.parse_args()))
