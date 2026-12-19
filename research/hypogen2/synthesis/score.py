"""Score frozen submissions on hidden amounts. Commercial votes do not select formulae."""

import argparse
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from pathlib import Path

from research.hypogen2.hybrid.score import paired_effect
from research.hypogen2.rebuild import score as hidden

from . import trial
from .trial import ARMS, HERE, d, gen


def evaluate(item):
    q, c, records = item
    t = d.original.Trial(c, q)
    grid = hidden.bills(q, t)
    output = {}
    for i, k in enumerate(t.ids):
        x = records[k]
        row = {
            name: x[name]
            for name in ("state", "control", "questions", "rows", "joint", "trace")
        }
        output[k] = row
        if x["state"] != "conflict":
            continue
        test = cache(hidden.compare(t, i, x["trace"], grid))
        row["origins"] = x["origins"]
        row["capped"] = x["capped"]
        row["answers"] = x["answers"]
        for arm, fs in x["answers"].items():
            d.require(
                len(fs) <= 2 and all(test(f)["fit"] for f in fs),
                "inconsistent proposal",
            )
            flags = [test(f)["hit"] for f in fs]
            r = {"hit": any(flags), "first": bool(flags and flags[0])}
            if arm in x["pool"]:
                pool = x["pool"][arm]
                d.require(all(test(f)["fit"] for f in pool), "invalid retained pool")
                r.update(
                    any_hit=any(test(f)["hit"] for f in pool + fs),
                    size=len(pool),
                    examined=x["examined"][arm],
                )
            row[arm] = r
    return q, output


def summarize(events):
    rows = [r for e in events.values() for r in e.values()]
    fired = [r for r in rows if r["state"] == "conflict"]
    out = {
        "worlds": len(rows),
        "missing": dict(Counter(r["state"] for r in rows)),
        "control": dict(Counter(r["control"] for r in rows)),
        "questions": sum(r["questions"] for r in rows),
        "rows": sum(r["rows"] for r in rows),
        "joint": sum(r["joint"] for r in rows),
        "capped": sum(r["capped"] for r in fired),
    }
    for arm in ARMS:
        f = [len(r["answers"][arm]) for r in fired]
        out[arm] = {
            "hit": sum(r[arm]["hit"] for r in fired),
            "first": sum(r[arm]["first"] for r in fired),
            "empty": f.count(0),
            "formulas": sum(f),
        }
        if arm != "fill":
            out[arm].update(
                {
                    k: sum(r[arm][k] for r in fired)
                    for k in ("any_hit", "size", "examined")
                }
            )
    out["slots"] = dict(Counter(source for r in fired for source in r["origins"]))
    out["new_hits"] = sum(r["combined"]["hit"] and not r["prior"]["hit"] for r in fired)
    out["lost_hits"] = sum(
        r["prior"]["hit"] and not r["combined"]["hit"] for r in fired
    )

    def paired(b):
        deltas = [
            sum(
                int(r["combined"]["hit"]) - int(r[b]["hit"])
                for r in e.values()
                if "combined" in r
            )
            for e in events.values()
        ]
        return paired_effect(deltas)

    out["paired"] = paired("prior")
    out["versus_fill"] = paired("fill")
    return out


def reviews(events, answers):
    books, mapping, methods, expected, stamp = trial.packets(events)
    d.require(stamp == d.read(HERE / "lock.json"), "packet drift")
    d.require(set(books) == set(answers), "roles")
    for role, book in books.items():
        d.require(set(answers[role]) == set(book), "packet mismatch " + role)
    submitted = answers["even"] | answers["odd"]
    for k, v in expected.items():
        d.require(
            isinstance(submitted[k], list) and len(submitted[k]) == len(v), "bill count"
        )
    votes = {}
    for role, lookup in mapping.items():
        for tag, uid in lookup.items():
            a, b, note = answers[role][tag]
            d.require(
                all(type(v) is int and v in (0, 1) for v in [a, b]) and note.strip(),
                "vote",
            )
            votes.setdefault(uid, []).append(bool(a and b))
    counts = {}
    for arm in ("prior", "fields", "combined"):
        ids = [uid for k, uid in methods.items() if k.endswith("/" + arm)]
        counts[arm] = {
            "submitted": len(ids),
            "accepted": sum(all(votes[uid]) for uid in ids),
        }
    return {
        "amounts": sum(map(len, expected.values())),
        "different": {
            k: {"reference": v, "submitted": submitted[k]}
            for k, v in expected.items()
            if v != submitted[k]
        },
        "unique": len(votes) - 2,
        "disagree": sum(
            a != b for k, (a, b) in votes.items() if not k.startswith("control")
        ),
        "control_accepts": [sum(votes[f"control{i}"]) for i in (1, 2)],
        "votes": counts,
    }


def compute(jobs, raw, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        scored = dict(pool.map(evaluate, [(q, c, raw[q]) for q, c in jobs]))
    return summarize(scored), scored


def replay():
    data = {}
    details = {}
    for group, jobs in (
        ("fresh", trial.inputs()),
        ("probe", [(q, t.c) for q, t in trial.old.trials().items()]),
        ("rebuild", [(q, t.c) for q, t in d.trials().items()]),
    ):
        raw = trial.run(jobs)
        data[group], details[group] = compute(jobs, raw)
        if group == "fresh":
            data["review"] = reviews(raw, d.read(HERE / "answers.json"))
        else:
            previous = d.read(trial.old.HERE / "traces.json")[
                "fresh" if group == "probe" else "development"
            ]
            for q, rows in details[group].items():
                for k, r in rows.items():
                    prior = previous[q][k]["joint"]
                    d.require(
                        r["trace"] == prior["trace"]
                        and r.get("prior", {}).get("hit", False) == prior["hit"],
                        "baseline replay changed",
                    )
        print(group, data[group], flush=True)
    data["files"] = {
        p.name: sha256(p.read_bytes()).hexdigest()
        for p in [
            Path(gen.__file__),
            HERE / "answers.json",
            HERE / "PROTOCOL.md",
            HERE / "cases.json",
            HERE / "lock.json",
        ]
    }
    return data, details


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--record", action="store_true")
    opts = cli.parse_args()
    data, details = replay()
    if opts.record:
        d.write(HERE / "results.json", data)
        with (HERE / "traces.json").open("x", encoding="utf8") as f:
            json.dump(details, f, ensure_ascii=False, separators=(",", ":"))
            f.write("\n")
    else:
        d.require(data == d.read(HERE / "results.json"), "summary drift")
        d.require(details == d.read(HERE / "traces.json"), "trace drift")
