"""Recreate the exact #182 information, then generate without the held-out rule."""

import json
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

from research.hypogen2.probe import replay as old
from research.hypogen2.probe.packets import d, probe, setup
from research.hypogen2.rebuild import review as formula
from research_app import receipt_synthesis as gen

HERE = Path(__file__).parent
ARMS = ("prior", "fields", "fill", "combined")


def inputs():
    cases = d.read(HERE / "cases.json")
    d.require(len(cases) == len({c["event"] for c in cases}) == 24, "notices")
    return [
        (f"Q{i:02}", c)
        for i, c in enumerate(d.original.permute(cases, "active-queries"), 1)
    ]


def fill(fields, before, after):
    cols = gen.columns(fields)

    def sig(f):
        tree = gen.m.parse(f, cols)
        return tuple(gen.m.evaluate(tree, rows) for rows in gen.examples(fields))

    out = list(before)
    seen = {sig(f) for f in out}
    for f in after:
        if len(out) == 2:
            break
        key = sig(f)
        if key not in seen:
            seen.add(key)
            out.append(f)
    return out


def generate(report, game, trace):
    known = [(d.repair.old._values(x["rows"]), Fraction(x["amount"])) for x in trace]
    examined, local = d.repair.propose(report, game, known)
    prior = [x[1]["formula"] for x in local]
    fields = game.p.fields
    blank = gen.search(fields, known)
    both = gen.search(
        fields, known, references=list(game.trees.values()), incumbents=local
    )
    d.require(both.selected[: min(len(local), 2)] == prior[:2], "protected proposals")
    return {
        "answers": {
            "prior": prior[:2],
            "fields": blank.selected,
            "fill": fill(fields, prior[:2], blank.selected),
            "combined": both.selected,
        },
        "origins": both.origins,
        "examined": {
            "prior": examined,
            "fields": blank.programs,
            "combined": examined + both.programs,
        },
        "pool": {
            "prior": prior,
            "fields": [x["formula"] for x in blank.pool],
            "combined": [x["formula"] for x in both.pool],
        },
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
    report, s = setup(t, None)
    full = probe.Planner(report, s)
    records = {}
    for w, k in enumerate(t.ids):
        control, _ = old.play(full, report, s, t, w, t.all)
        report, req = setup(t, w)
        game = probe.Planner(report, req)
        visible = [i for i in t.all if i != w]
        out, trace = old.play(game, report, req, t, w, visible)
        records[k] = out | {
            "trace": trace,
            "control": control["state"],
            "joint": bool(game.detail),
        }
        if out["state"] == "conflict":
            records[k].update(generate(report, game, trace))
    return tag, records


def run(jobs, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(evaluate, jobs))


def packets(events):
    books = {"odd": {}, "even": {}}
    items = {}
    methods = {}
    expected = {}
    for i, (q, c) in enumerate(inputs(), 1):
        t = d.original.Trial(c, q)
        k = next(
            (key for key, r in events[q].items() if r["state"] == "conflict"), t.ids[0]
        )
        r = events[q][k]
        visible = {"event": c["event"], "fields": c["fields"]}
        books["odd" if i % 2 else "even"][q] = visible | {
            "clause": t.rules[t.ids.index(k)][0],
            "bills": [obs["rows"] for obs in r["trace"]],
        }
        expected[q] = [obs["amount"] for obs in r["trace"]]
        for arm in ("prior", "fields", "combined"):
            answers = r.get("answers", {}).get(arm, [])
            if not answers:
                continue
            code = formula.normalize(t, answers[0])
            uid = d.digest([q, code])
            items[uid] = visible | {"formula": code}
            methods[q + "/" + arm] = uid
        if i <= 2:
            items[f"control{i}"] = visible | {
                "formula": ("SUM(F)", "SUM(A-A)-SUM(A)")[i - 1]
            }
    mapping = {}
    for role in ("clay", "lake"):
        order = d.original.permute(sorted(items), ["synthesis", role])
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
