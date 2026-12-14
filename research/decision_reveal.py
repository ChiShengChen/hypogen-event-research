"""Resolve selected binary disclosures; never rerun a previously archived answer."""

import csv
from random import Random
from research import prior_score as old
from research.prior_rule_update import follow
from research.prior_probe import bit, digest, write_once
from research.decision_inputs import ROOT, panel, automotive, receipt
from research.decision_utility import freeze, save


def cache():
    jobs, _, _ = follow()
    seal = old.read("rule_update_seal.json")
    assert seal["requests"] == digest(jobs)
    assert seal["answers"] == digest(
        {k: old.read("calls/" + k + ".json")["result"] for k in jobs}
    )
    refs = {}
    for name in ("decisions", "rule_updates"):
        with (old.ROOT / (name + ".csv")).open() as f:
            for r in csv.DictReader(f):
                key = r["id"], r["cue"], r["letter"]
                pair = (r["receipt"], r["item"])
                assert refs.setdefault(key, pair) == pair
    return refs


def prepare(items, picks, cases, refs):
    jobs = {}
    index = {}
    needed = {}
    for r in picks:
        key = (r["id"], r["cue"])
        needed.setdefault(key, set()).add(r["letter"])
    rng = Random(261214)
    for (i, c), letters in needed.items():
        item = items[i, c]
        pending = []
        for letter in sorted(letters):
            key = i, c, letter
            if key in refs:
                index[key] = ("prior", *refs[key])
            else:
                pending.append(letter)
        rng.shuffle(pending)
        for slot, l in enumerate(pending):
            x = item["task"]["bridge"].copy()
            if c != "none":
                x["analyst_tip"] = c
            q = item["task"]["menu"][l]
            y = cases[i]["y"]
            x.update(
                first=item["first"],
                disclosure=q,
                answer=bit(q, y["P"], y["M"], max(abs(y["V"]), abs(y["F"]))),
            )
            name = f"{item['source']}-{c}-{item['batch']}-{slot}"
            batch = jobs.setdefault(name, ("update", {}))[1]
            assert item["item"] not in batch
            batch[item["item"]] = x
            index[i, c, l] = ("new", name, item["item"])
    return jobs, index


def resolve(limit=0, workers=1, preview=False):
    items, picks, tables = freeze()
    cases = {c["id"]: c for c in [*panel(), *automotive()]}
    jobs, index = prepare(items, picks, cases, cache())
    print(
        "Batches",
        len(jobs),
        "additional answers",
        sum(len(d) for _, d in jobs.values()),
        "total unique",
        len(index),
        flush=True,
    )
    if preview:
        return
    responses = receipt(jobs, "update", limit, workers)
    out = {}
    for key, (where, name, item) in index.items():
        result = (
            responses[name]
            if where == "new"
            else old.read(f"calls/{name}.json")["result"]
        )[item]
        out[key] = dict(archive=where, receipt=name, item=item, **result)
    write_once(ROOT / "answers.json", {"-".join(k): v for k, v in out.items()})
    return items, picks, tables, cases, out


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--preview", action="store_true")
    resolve(**vars(p.parse_args()))
