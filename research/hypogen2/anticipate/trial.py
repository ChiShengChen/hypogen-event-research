"""Freeze answers before measuring recovery or distributing blind reviews."""

import json
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

from research.hypogen2.synthesis.trial import d, formula, gen, old, probe, setup
from research_app import receipt_anticipate as anticipate

HERE = Path(__file__).parent
ARMS = ("prior", "detect", "capacity", "rare", "recover")
MAIN = ("prior", "recover")


def inputs():
    cases = d.read(HERE / "cases.json")
    d.require(len(cases) == len({c["event"] for c in cases}) == 24, "notices")
    return [
        (f"Q{i:02}", c)
        for i, c in enumerate(d.original.permute(cases, "active-queries"), 1)
    ]


def submit(report, game, trace):
    known = [(d.repair.old._values(x["rows"]), Fraction(x["amount"])) for x in trace]
    _, local = d.repair.propose(report, game, known)
    both = gen.search(
        game.p.fields, known, references=list(game.trees.values()), incumbents=local
    )
    return {
        "answers": both.selected,
        "origins": both.origins,
        "pool": [x["formula"] for x in both.pool],
        "capped": both.truncated,
    }


def evaluate(job):
    tag, c = job
    t = d.original.Trial(c, tag)
    d.require(
        len(t.rules) == 4
        and len(set(zip(*(b.outputs for b in t.bank), strict=True))) == 4,
        "rules",
    )
    records = {k: {} for k in t.ids}
    for drop in (None, *t.all):
        report, request = setup(t, drop)
        visible = [i for i in t.all if i != drop]
        reference = probe.Planner(report, request)
        for arm in ARMS:
            game = (
                reference
                if arm == "prior"
                else anticipate.Planner(report, request, objective=arm)
            )
            d.require(
                getattr(game, "candidates", ()) == getattr(reference, "candidates", ()),
                "bank changed",
            )
            for w, k in enumerate(t.ids):
                row, trace = old.play(game, report, request, t, w, visible)
                if drop is None:
                    records[k][arm] = {"full": row["state"], "retained": []}
                    continue
                if w != drop:
                    records[k][arm]["retained"].append(row["state"])
                    continue
                entry = records[k][arm]
                entry.update(row, trace=trace, design=game.detail)
                if row["state"] == "conflict":
                    entry.update(submit(report, game, trace))
    return tag, records


def run(jobs, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(evaluate, jobs))


def packets(events):
    books = {"odd": {}, "even": {}}
    items, methods, expected = {}, {}, {}
    for i, (q, c) in enumerate(inputs(), 1):
        t = d.original.Trial(c, q)
        k = next(
            (
                k
                for k, r in events[q].items()
                if any(r[a]["state"] == "conflict" for a in MAIN)
            ),
            t.ids[0],
        )
        visible = {"event": c["event"], "fields": c["fields"]}
        bills = {}
        for a in MAIN:
            r = events[q][k][a]
            for obs in r["trace"]:
                bills[d.digest(obs["rows"])] = obs
            if r.get("answers"):
                code = formula.normalize(t, r["answers"][0])
                uid = d.digest([q, code])
                items[uid] = visible | {"formula": code}
                methods[q + "/" + a] = uid
        obs = d.original.permute(list(bills.values()), ["bills", q])
        books["odd" if i % 2 else "even"][q] = visible | {
            "clause": t.rules[t.ids.index(k)][0],
            "bills": [x["rows"] for x in obs],
        }
        expected[q] = [x["amount"] for x in obs]
        if i <= 2:
            items[f"control{i}"] = visible | {
                "formula": ("SUM(F)", "SUM(A-A)-SUM(A)")[i - 1]
            }
    mapping = {}
    for role in ("dew", "pine"):
        order = d.original.permute(sorted(items), ["anticipate", role])
        mapping[role] = {f"J{i:02}": key for i, key in enumerate(order, 1)}
        books[role] = {k: items[v] for k, v in mapping[role].items()}
    stamp = {
        "cases": d.digest(d.read(HERE / "cases.json")),
        "events": d.digest(events),
        "methods": d.digest(methods),
        "books": {k: d.digest(v) for k, v in books.items()},
    }
    return books, mapping, methods, expected, stamp


if __name__ == "__main__":
    import sys

    output = Path(sys.argv[1])
    output.mkdir(exist_ok=True)
    events = run(inputs())
    with (output / "raw.json").open("x", encoding="utf8") as f:
        json.dump(events, f, ensure_ascii=False)
    books, _, _, _, lock = packets(events)
    for role, book in books.items():
        d.write(output / (role + ".json"), book)
    d.write(HERE / "lock.json", lock)
    print({k: len(v) for k, v in books.items()})
