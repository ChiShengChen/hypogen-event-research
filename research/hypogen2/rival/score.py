"""Measure first place, top-two coverage, and the burden on true singletons."""

import json
from collections import Counter
from functools import cache
from hashlib import sha256
from pathlib import Path

from research.hypogen2.rebuild import score as hidden
from research.hypogen2.synthesis import trial as dev
from research.hypogen2.synthesis.sensitivity import program

from . import trial
from .trial import ARMS, HERE, d, rival


def evaluate(jobs, events):
    rows = {}
    for tag, c in jobs:
        t = d.original.Trial(c, tag)
        grid = hidden.bills(tag, t)
        rows[tag] = {}
        for w, k in enumerate(t.ids):
            row = events[tag]["worlds"][k]
            trace = row["trace"]
            test = cache(hidden.compare(t, w, trace, grid))
            first = row.get("answers", [])
            if "first" in row:
                first = [row["first"]]
            choices = {a: first + ([row[a]] if row.get(a) else []) for a in ARMS}
            entry = rows[tag][k] = dict(row)
            entry["first_hit"] = any(test(f)["hit"] for f in first[:1])
            entry["listed_hit"] = any(test(f)["hit"] for f in row.get("matched", []))
            for a, fs in choices.items():
                d.require(
                    len(fs) <= 2 and all(test(f)["fit"] for f in fs), "invalid answer"
                )
                entry[a + "_hit"] = any(test(f)["hit"] for f in fs)
            if row.get("example"):
                bill = {"rows": row["example"]}
                amounts = [
                    d.answer(trial.formula.parse(t, row[name]), bill)
                    for name in ("first", "rival")
                ]
                d.require(
                    amounts[0] != amounts[1]
                    and bill["rows"] not in [x["rows"] for x in trace],
                    "failed witness",
                )
                entry["illustration"] = amounts
    return rows


def summary(rows, events):
    records = [r for v in rows.values() for r in v.values()]

    def paired(other):
        return hidden.paired_effect(
            [
                sum(
                    int(r["rival_hit"]) - int(r[other + "_hit"]) for r in group.values()
                )
                for group in rows.values()
            ]
        )

    def control(group):
        return {
            "state": dict(Counter(r["state"] for r in group)),
            **{a: sum(r.get(a, False) for r in group) for a in ARMS[1:]},
        }

    return {
        "n": len(records),
        "states": dict(Counter(r["state"] for r in records)),
        "joint": sum(r["joint"] for r in records),
        "questions": sum(r["questions"] for r in records),
        "rows": sum(r["rows"] for r in records),
        "first_hit": sum(r["first_hit"] for r in records),
        "top_two": {a: sum(r[a + "_hit"] for r in records) for a in ARMS},
        "shown": {a: sum(bool(r.get(a)) for r in records) for a in ARMS[1:]},
        "any_listed_hit": sum(r["listed_hit"] for r in records),
        "extra_over_list": sum(
            r["rival_hit"] and not r["prior_hit"] and not r["listed_hit"]
            for r in records
        ),
        "paired": {a: paired(a) for a in ("simple", "prior")},
        "controls": {
            g: control([x for q in rows for x in events[q][g]])
            for g in ("full", "retained")
        },
    }


def sensitivity(rows, events):
    prior = trial.base
    known = set()
    for q, c in (
        prior.inputs()
        + dev.inputs()
        + [
            (q, t.c)
            for batch in (dev.old.trials(), d.trials())
            for q, t in batch.items()
        ]
    ):
        known.update(program(x) for x in d.original.Trial(c, q).trees.values())
    unique = {}
    seen = {}
    repeats = {}
    unseen = []
    for q, c in trial.inputs():
        t = d.original.Trial(c, q)
        shape = tuple(sorted(program(x) for x in t.trees.values()))
        if shape in seen:
            repeats[q] = seen[shape]
            continue
        seen[shape] = q
        unique[q] = rows[q]
        unseen.extend(
            rows[q][k] for k, tree in t.trees.items() if program(tree) not in known
        )
    return {
        "repeats": repeats,
        "deduplicated": summary(unique, events),
        "unseen": {
            "n": len(unseen),
            **{a: sum(x[a + "_hit"] for x in unseen) for a in ARMS},
        },
    }


def review(raw, answers):
    books, maps, methods, expected, stamp = trial.packets(raw)
    d.require(stamp == d.read(HERE / "lock.json"), "packet drift")
    d.require(set(answers) == set(books), "roles")
    for name, book in books.items():
        d.require(set(answers[name]) == set(book), "incomplete " + name)
    submitted = answers["even"] | answers["odd"]
    for q, v in expected.items():
        x = submitted[q]
        d.require(
            isinstance(x, list)
            and len(x) == len(v)
            and all(isinstance(a, str) and a.isdigit() for a in x),
            "amounts",
        )
    votes = {}
    for role, mapping in maps.items():
        for k, uid in mapping.items():
            p, c, reason = answers[role][k]
            d.require(
                all(type(s) is int and s in (0, 1) for s in (p, c)) and reason.strip(),
                "invalid vote",
            )
            votes.setdefault(uid, []).append(bool(p and c))
    stats = {}
    for arm in ARMS[1:]:
        ids = [uid for k, uid in methods.items() if k.endswith("/" + arm)]
        stats[arm] = {
            "submitted": len(ids),
            "approved": sum(all(votes[u]) for u in ids),
        }
    return {
        "bills": sum(map(len, expected.values())),
        "differences": {
            q: {"expected": v, "got": submitted[q]}
            for q, v in expected.items()
            if v != submitted[q]
        },
        "unique": len(votes) - 2,
        "disagreements": sum(
            a != b for k, (a, b) in votes.items() if not k.startswith("control")
        ),
        "control_accepts": [sum(votes[f"control{i}"]) for i in (1, 2)],
        "review": stats,
    }


def compute(raw, answers):
    results = {"independent": review(raw, answers)}
    rows = evaluate(trial.inputs(), raw)
    results["fresh"] = summary(rows, raw)
    results["sensitivity"] = sensitivity(rows, raw)
    files = [
        HERE / name
        for name in (
            "PROTOCOL.md",
            "score.py",
            "trial.py",
            "cases.json",
            "answers.json",
            "lock.json",
        )
    ] + [Path(rival.__file__)]
    results["files"] = {p.name: sha256(p.read_bytes()).hexdigest() for p in files}
    return results, rows


if __name__ == "__main__":
    import sys

    raw = trial.run(trial.inputs())
    results, rows = compute(raw, d.read(HERE / "answers.json"))
    a, b = HERE / "results.json", HERE / "traces.json"
    if "--record" in sys.argv:
        d.write(a, results)
        with b.open("x", encoding="utf8") as f:
            json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    else:
        d.require(results == d.read(a) and rows == d.read(b), "changed results")
    print(results["fresh"])
