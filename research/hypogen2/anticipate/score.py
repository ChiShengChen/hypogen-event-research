"""Replay locked submissions. Blind judgments never choose questions or answers."""

import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from pathlib import Path

from research.hypogen2.rebuild import score as hidden
from research.hypogen2.synthesis import trial as dev
from research.hypogen2.synthesis.sensitivity import program

from . import trial
from .trial import ARMS, HERE, MAIN, anticipate, d


def score_notice(item):
    tag, c, records = item
    t = d.original.Trial(c, tag)
    grid = hidden.bills(tag, t)
    output = {}
    for w, k in enumerate(t.ids):
        output[k] = {}
        for arm in ARMS:
            row = dict(records[k][arm])
            output[k][arm] = row
            if row["state"] != "conflict":
                d.require("answers" not in row, "early generation")
                continue
            check = cache(hidden.compare(t, w, row["trace"], grid))
            fs = row["answers"]
            pool = row.pop("pool")
            d.require(len(fs) <= 2 and len(fs) == len(row["origins"]), "capacity")
            d.require(all(check(f)["fit"] for f in fs + pool), "replay mismatch")
            hits = [check(f)["hit"] for f in fs]
            row.update(
                first=any(hits[:1]),
                hit=any(hits),
                size=len(pool),
                any_hit=any(hits) or any(check(f)["hit"] for f in pool),
            )
    return tag, output


def count(rows):
    return {
        "n": len(rows),
        "state": dict(Counter(r["state"] for r in rows)),
        "full": dict(Counter(r["full"] for r in rows)),
        "retained": dict(Counter(x for r in rows for x in r["retained"])),
        "joint": sum(r["design"] is not None for r in rows),
        **{
            k: sum(r.get(k, 0) for r in rows)
            for k in ("questions", "rows", "first", "hit", "any_hit", "size", "capped")
        },
        "empty": sum(r.get("answers") == [] for r in rows),
        "formulas": sum(len(r.get("answers", [])) for r in rows),
    }


def paired(events, other="prior"):
    deltas = []
    changes = Counter()
    for e in events.values():
        delta = 0
        for r in e.values():
            h = int(r["recover"].get("hit", False)) - int(r[other].get("hit", False))
            changes[h] += 1
            delta += h
        deltas.append(delta)
    return hidden.paired_effect(deltas) | {"gained": changes[1], "lost": changes[-1]}


def summary(events):
    rows = [r for e in events.values() for r in e.values()]
    return {
        "arms": {a: count([r[a] for r in rows]) for a in ARMS},
        "paired": {a: paired(events, a) for a in ARMS if a != "recover"},
        "changed_bills": sum(
            r["prior"]["trace"] != r["recover"]["trace"] for r in rows
        ),
    }


def compute(jobs, raw, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        output = dict(pool.map(score_notice, [(q, c, raw[q]) for q, c in jobs]))
    return summary(output), output


def sensitivity(events):
    known = set()
    for q, c in dev.inputs() + [
        (q, t.c) for batch in (dev.old.trials(), d.trials()) for q, t in batch.items()
    ]:
        t = d.original.Trial(c, q)
        known.update(program(x) for x in t.trees.values())
    first = {}
    unique = {}
    repeats = {}
    unseen = []
    for q, c in trial.inputs():
        t = d.original.Trial(c, q)
        shape = tuple(sorted(program(x) for x in t.trees.values()))
        if shape in first:
            repeats[q] = first[shape]
            continue
        first[shape] = q
        unique[q] = events[q]
        for k, tree in t.trees.items():
            if program(tree) not in known:
                unseen.append(events[q][k])
    return {
        "repeats": repeats,
        "deduplicated": summary(unique),
        "unseen": {a: count([r[a] for r in unseen]) for a in ARMS},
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
    for arm in MAIN:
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


def replay():
    raw = trial.run(trial.inputs())
    results = {"independent": review(raw, d.read(HERE / "answers.json"))}
    results["fresh"], traces = compute(trial.inputs(), raw)
    results["sensitivity"] = sensitivity(traces)
    development = dev.inputs()
    results["development"], other = compute(development, trial.run(development))
    prior = d.read(dev.HERE / "traces.json")["fresh"]
    for q, rows in other.items():
        for k, r in rows.items():
            control = prior[q][k]
            d.require(
                control["trace"] == r["prior"]["trace"]
                and control.get("answers", {}).get("combined")
                == r["prior"].get("answers"),
                "prior answer drift",
            )
    files = [
        HERE / name
        for name in (
            "PROTOCOL.md",
            "trial.py",
            "score.py",
            "cases.json",
            "lock.json",
            "answers.json",
        )
    ] + [Path(anticipate.__file__)]
    results["files"] = {f.name: sha256(f.read_bytes()).hexdigest() for f in files}
    return results, traces


if __name__ == "__main__":
    import sys

    result, events = replay()
    a, b = HERE / "results.json", HERE / "traces.json"
    if "--record" in sys.argv:
        d.write(a, result)
        with b.open("x", encoding="utf8") as f:
            for_json = json.dumps(events, ensure_ascii=False, separators=(",", ":"))
            f.write(for_json + "\n")
    else:
        d.require(result == d.read(a) and events == d.read(b), "changed results")
    print(result["fresh"]["paired"]["prior"])
