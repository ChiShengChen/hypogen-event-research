"""Evaluate committed submissions with a held-out oracle, then join blind votes."""

import json
from collections import Counter
from functools import cache
from hashlib import sha256
from pathlib import Path

from research.hypogen2.rebuild import score as hidden
from research.hypogen2.synthesis.sensitivity import program

from . import fit, trial
from .trial import ARMS, HERE, TASKS, d, engine


def evaluate(raw):
    events = {}
    for q, c in trial.inputs():
        t = d.original.Trial(c, q)
        grid = hidden.bills(q, t)
        records = events[q] = {}
        for w, k in enumerate(t.ids):
            records[k] = {}
            for task in TASKS:
                row = dict(raw[q][k][task])
                test = cache(hidden.compare(t, w, row["trace"], grid))
                before, after = row.pop("old"), row.pop("new")
                d.require(
                    all(test(f)["fit"] for f in before + after), "incompatible fit"
                )
                old_hit = any(test(f)["hit"] for f in before)
                added = any(test(f)["hit"] for f in after)
                row.update(
                    previous_size=len(before),
                    extra_size=len(after),
                    old_hit=old_hit,
                    expanded_hit=old_hit or added,
                )
                d.require(tuple(row["answers"]) == ARMS, "missing arm")
                for arm, fs in row["answers"].items():
                    available = (
                        before if arm in ("previous", "rerank") else before + after
                    )
                    d.require(
                        len(fs) <= 2 and all(f in available for f in fs),
                        "unsubmitted answer",
                    )
                    row[arm] = [test(f)["hit"] for f in fs]
                records[k][task] = row
    return events


def first(r, arm):
    return any(r[arm][:1])


def counts(rows):
    before = [r for r in rows if not r["old_hit"]]
    return {
        "n": len(rows),
        **{
            a: {
                "first": sum(first(r, a) for r in rows),
                "two": sum(any(r[a]) for r in rows),
                "blank": sum(not r[a] for r in rows),
                "submitted": sum(len(r[a]) for r in rows),
            }
            for a in ARMS
        },
        **{
            k: sum(r.get(k, 0) for r in rows)
            for k in (
                "old_hit",
                "expanded_hit",
                "previous_size",
                "extra_size",
                "scanned",
                "capped",
            )
        },
        "new_pool": sum(r["expanded_hit"] for r in before),
        "new_first": sum(first(r, "combined") for r in before),
        "new_two": sum(any(r["combined"]) for r in before),
        "gained": sum(first(r, "combined") and not first(r, "previous") for r in rows),
        "lost": sum(not first(r, "combined") and first(r, "previous") for r in rows),
    }


def summary(events):
    result = {}
    for task in TASKS:
        groups = [[row[task] for row in group.values()] for group in events.values()]
        rows = [r for group in groups for r in group]
        result[task] = counts(rows)
        result[task]["paired"] = hidden.paired_effect(
            [
                sum(
                    int(first(r, "combined")) - int(first(r, "previous")) for r in group
                )
                for group in groups
            ]
        )
        result[task]["bills"] = sum(len(r["trace"]) for r in rows)
        result[task]["rows"] = sum(len(x["rows"]) for r in rows for x in r["trace"])
        if task == "recovery":
            result[task]["state"] = dict(Counter(r["state"] for r in rows))
            result[task]["control"] = dict(Counter(r["control"] for r in rows))
    return result


def sensitivity(events):
    seen = set()
    for group in fit.batches().values():
        for q, c in group:
            seen.update(program(t) for t in d.original.Trial(c, q).trees.values())
    shapes = {}
    unique = {}
    unseen = []
    repeats = {}
    for q, c in trial.inputs():
        t = d.original.Trial(c, q)
        shape = tuple(sorted(program(x) for x in t.trees.values()))
        if shape in shapes:
            repeats[q] = shapes[shape]
            continue
        shapes[shape] = q
        unique[q] = events[q]
        unseen.extend(
            events[q][k] for k, x in t.trees.items() if program(x) not in seen
        )
    return {
        "repeats": repeats,
        "dedup": summary(unique),
        "unseen": {task: counts([r[task] for r in unseen]) for task in TASKS},
    }


def review(raw, answers):
    books, maps, methods, expected, stamp = trial.packets(raw)
    d.require(stamp == d.read(HERE / "lock.json"), "packet drift")
    d.require(set(books) == set(answers), "roles")
    for role, items in books.items():
        d.require(items.keys() == answers[role].keys(), "incomplete " + role)
    submitted = answers["odd"] | answers["even"]
    for q, bills in expected.items():
        nums = submitted[q]
        d.require(
            isinstance(nums, list)
            and len(nums) == len(bills)
            and all(isinstance(x, str) and x.isdigit() for x in nums),
            "amounts",
        )
    votes = {}
    for role, order in maps.items():
        for i, k in order.items():
            a, b, reason = answers[role][i]
            d.require(
                all(type(x) is int and x in (0, 1) for x in (a, b)) and reason.strip(),
                "invalid vote",
            )
            votes.setdefault(k, []).append(bool(a and b))
    result = {}
    for arm in ("previous", "combined"):
        keys = [uid for k, uid in methods.items() if k.endswith("/" + arm)]
        result[arm] = {
            "submitted": len(keys),
            "approved": sum(all(votes[k]) for k in keys),
        }
    return result | {
        "bills": sum(map(len, expected.values())),
        "differences": {
            q: [v, submitted[q]] for q, v in expected.items() if v != submitted[q]
        },
        "unique": len(votes) - 2,
        "disagreements": sum(
            a != b for k, (a, b) in votes.items() if not k.startswith("control")
        ),
        "control_accepts": [sum(votes[f"control{i}"]) for i in (1, 2)],
    }


def compute(raw, answers):
    independent = review(raw, answers)
    events = evaluate(raw)
    files = [
        HERE / f
        for f in (
            "PROTOCOL.md",
            "cases.json",
            "fit.py",
            "development.json",
            "trial.py",
            "score.py",
            "answers.json",
            "lock.json",
        )
    ] + [Path(engine.__file__), engine.WEIGHTS]
    return {
        "fresh": summary(events),
        "independent": independent,
        "sensitivity": sensitivity(events),
        "files": {p.name: sha256(p.read_bytes()).hexdigest() for p in files},
    }, events


if __name__ == "__main__":
    import sys

    raw = trial.run(trial.inputs())
    data, events = compute(raw, d.read(HERE / "answers.json"))
    a, b = HERE / "results.json", HERE / "traces.json"
    if "--record" in sys.argv:
        d.write(a, data)
        with b.open("x", encoding="utf8") as f:
            json.dump(events, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    else:
        d.require(data == d.read(a) and events == d.read(b), "replay failed")
    print(data["fresh"]["recovery"]["paired"])
