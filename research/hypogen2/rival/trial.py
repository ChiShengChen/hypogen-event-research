"""Falsification after the old three-row question. Isolate the illustrative bill."""

import json
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path

from research.hypogen2.anticipate import trial as base
from research.hypogen2.anticipate.trial import d, formula, old, probe, setup
from research_app import receipt_rival as rival

HERE = Path(__file__).parent
ARMS = ("prior", "simple", "rival")


def inputs():
    cases = d.read(HERE / "cases.json")
    d.require(len(cases) == len({c["event"] for c in cases}) == 24, "notices")
    return [
        (f"Q{i:02}", c)
        for i, c in enumerate(d.original.permute(cases, "active-queries"), 1)
    ]


def submit(report, game, trace):
    known = [(d.repair.old._values(x["rows"]), Fraction(x["amount"])) for x in trace]
    used = {
        tuple(sorted(tuple(r[k] for k in game.symbols) for r in rows))
        for rows, _ in known
    }
    (pick,) = [
        k
        for k, tree in game.trees.items()
        if all(d.live.math.evaluate(tree, rows) == v for rows, v in known)
    ]
    matched = [v["formula"] for v in game.matches(known).values()]
    simple = rival.select(
        game,
        known,
        used,
        pick,
        ({"formula": f, "sources": ["existing"]} for f in matched),
    )
    second = rival.propose(report, game, known, used, pick)
    return {
        "first": game.trees[pick].render(),
        "matched": matched,
        "simple": simple and simple["formula"],
        "rival": second and second["formula"],
        "example": second and second["example"]["rows"],
    }


def evaluate(job):
    tag, c = job
    t = d.original.Trial(c, tag)
    d.require(
        len(t.rules) == 4
        and len(set(zip(*(b.outputs for b in t.bank), strict=True))) == 4,
        "rules",
    )
    records = {}
    controls = {"full": [], "retained": []}
    for drop in (None, *t.all):
        report, req = setup(t, drop)
        game = probe.Planner(report, req)
        visible = [i for i in t.all if i != drop]
        for w, k in enumerate(t.ids):
            line, trace = old.play(game, report, req, t, w, visible)
            if w != drop:
                group = "full" if drop is None else "retained"
                control = {"state": line["state"]}
                if game.detail and line["state"] == "correct":
                    proposals = submit(report, game, trace)
                    control.update({a: bool(proposals[a]) for a in ARMS[1:]})
                controls[group].append(control)
                continue
            row = records[k] = line | {"trace": trace, "joint": bool(game.detail)}
            if line["state"] == "conflict":
                row["answers"] = base.submit(report, game, trace)["answers"]
            elif line["state"] == "wrong" and game.detail:
                row.update(submit(report, game, trace))
    return tag, {"worlds": records, **controls}


def run(jobs, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(evaluate, jobs))


def packets(events):
    books = {"odd": {}, "even": {}}
    items, methods, expected = {}, {}, {}
    for i, (q, c) in enumerate(inputs(), 1):
        t = d.original.Trial(c, q)
        records = events[q]["worlds"]
        k = next((k for k, r in records.items() if r.get("rival")), t.ids[0])
        r = records[k]
        visible = {"event": c["event"], "fields": c["fields"]}
        bills = [x["rows"] for x in r["trace"]]
        if r.get("example"):
            bills.append(r["example"])
        bills = d.original.permute(bills, ["witness", q])
        books["odd" if i % 2 else "even"][q] = visible | {
            "clause": t.rules[t.ids.index(k)][0],
            "bills": bills,
        }
        expected[q] = [d.answer(t.trees[k], {"rows": rows}) for rows in bills]
        for a in ARMS[1:]:
            if r.get(a):
                code = formula.normalize(t, r[a])
                uid = d.digest([q, code])
                items[uid] = visible | {"formula": code}
                methods[q + "/" + a] = uid
        if i <= 2:
            items[f"control{i}"] = visible | {
                "formula": ("SUM(F)", "SUM(A-A)-SUM(A)")[i - 1]
            }
    mapping = {}
    for role in ("kite", "mist"):
        order = d.original.permute(sorted(items), ["rival", role])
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
