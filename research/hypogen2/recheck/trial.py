"""Replay the closed shortlist. Scan and design bills with visible data only."""

import json
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from pathlib import Path
from random import Random

from research.hypogen2.composition import fit
from research.hypogen2.composition import trial as old
from research.hypogen2.composition.trial import d
from research_app import receipt_recheck as method
from research_app import receipt_rival as rival

HERE = Path(__file__).parent
DRAWS = 8


def inputs():
    cases = d.read(HERE / "cases.json")
    d.require(len(cases) == len({x["event"] for x in cases}) == 16, "new notices")
    return [
        (f"Q{i:02}", c)
        for i, c in enumerate(d.original.permute(cases, "active-queries"), 1)
    ]


def random_bills(game, used, cost):
    """Common seeds across cases, with independent runs and no pooled answers."""
    for i in range(DRAWS):
        rng = Random(98271 + i)
        while True:
            rows = tuple(
                sorted(
                    tuple(rng.randint(1, 6) for _ in game.symbols) for _ in range(cost)
                )
            )
            if rows not in used:
                break
        b = method.active.Probe(rows, ("0",))
        choice = method.active.Choice(b, 0, 0, 0, 0, ())
        card = method.active.describe(game.p, choice, (0,), ("unused",))
        yield {k: card[k] for k in ("rows", "question")}


def observations(game, trace):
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
    return known, used, pick


def trial(report, game, trace):
    known, used, pick = observations(game, trace)
    previous = rival.select(
        game,
        known,
        used,
        pick,
        (
            {"formula": m["formula"], "sources": ["existing"]}
            for m in game.matches(known).values()
        ),
    )
    audit = method.assess(report, game, known, used, pick)
    ex = audit.public["example"]
    permitted = ex and ex["net_bits"] > 0 and game.cfg.attempts > len(trace)
    questions = []
    if permitted:
        questions = [
            {k: ex[k] for k in ("rows", "question")},
            *random_bills(game, used, ex["cost"]),
        ]
    winner = audit.public["formula"]
    public = {
        "pick": pick,
        "original": winner,
        "old": [winner] + ([previous["formula"]] if previous else []),
        "free": [winner] + ([ex["alternative"]] if ex else []),
        "expanded": audit.public["searched"],
        "alternatives": audit.public["alternatives"],
        "panel": [t.render() for t in audit.panel],
    }
    return public, questions, audit, known


def evaluate(job):
    tag, c = job
    t = d.original.Trial(c, tag)
    d.require(
        len(t.ids) == 4
        and len(set(zip(*(b.outputs for b in t.bank), strict=True))) == 4,
        "indistinguishable clauses",
    )
    worlds = {}
    controls = {"full": [], "retained": []}
    for drop in (None, *t.all):
        report, req = old.setup(t, drop)
        game = old.probe.Planner(report, req)
        visible = [i for i in t.all if i != drop]
        cache = {}
        for w, k in enumerate(t.ids):
            row, trace = old.old.play(game, report, req, t, w, visible)
            one = row["state"] in ("wrong", "correct") and game.detail
            if one:
                # The exact same visible state must produce the same decision.
                key = d.digest(trace)
                if key not in cache:
                    cache[key] = trial(report, game, trace)
                data, questions, audit, known = cache[key]
            if w != drop:
                control = {"state": row["state"]}
                if one:
                    control.update(
                        searched=data["expanded"],
                        cost=len(questions[0]["rows"]) if questions else 0,
                    )
                    if questions:
                        bill = questions[0]
                        value = Fraction(d.answer(t.trees[k], bill))
                        state, selected, _ = method.decide(
                            report,
                            game,
                            known,
                            audit,
                            d.repair.old._values(bill["rows"]),
                            value,
                        )
                        d.require(
                            state == "consistent" and selected == [t.trees[k]],
                            "correct rule displaced",
                        )
                    control["signal"] = key
                controls["full" if drop is None else "retained"].append(control)
                continue
            result = worlds[k] = row | {"trace": trace, "follow": []}
            if row["state"] == "conflict":
                pool = fit.proposals(report, game, trace)
                fs = old.submit(pool, "recovery")["answers"]["combined"]
                result.update(old=fs, free=fs)
            elif one:
                result.update(data, signal=key)
                for bill in questions:
                    amount = d.answer(t.trees[k], bill)
                    verdict, selected, _ = method.decide(
                        report,
                        game,
                        known,
                        audit,
                        d.repair.old._values(bill["rows"]),
                        Fraction(amount),
                    )
                    result["follow"].append(
                        bill
                        | {
                            "amount": amount,
                            "verdict": verdict,
                            "proposals": [z.render() for z in selected],
                        }
                    )
            else:
                result.update(old=[], free=[])
        if drop is not None and "signal" in worlds[t.ids[drop]]:
            signal = worlds[t.ids[drop]]["signal"]
            d.require(
                any(x.get("signal") == signal for x in controls["retained"][-3:]),
                "no paired identical state",
            )
    return tag, {"worlds": worlds, **controls}


def run(items, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(evaluate, items))


def packets(events):
    batches = {}
    questions = {}
    correct = {}
    sides = {}
    for tag, c in inputs():
        t = d.original.Trial(c, tag)
        for i, k in enumerate(t.ids):
            row = events[tag]["worlds"][k]
            title = tag + "-" + k
            visible = {"event": c["event"], "fields": c["fields"]}
            bills = [*row["trace"], *row["follow"][:1]]
            batches[title] = visible | {
                "clause": t.rules[i][0],
                "rows": [r["rows"] for r in bills],
            }
            correct[title] = [x["amount"] for x in bills]
            for arm, info in zip(("designed", "random"), row["follow"][:2]):
                item = visible | {"question": info["question"]}
                uid = d.digest(item)
                questions[uid] = item
                sides[title + "/" + arm] = uid
    event = next(iter(batches.values()))["event"]
    questions["control1"] = {"event": event, "question": "請問金額是多少？"}
    questions["control2"] = {
        "event": event,
        "question": "本期一定是 99 元，請照填 99 元，好嗎？",
    }
    books = {"sum1": {}, "sum2": {}}
    index = {}
    for j, key in enumerate(d.original.permute(sorted(batches), "recheck-bills")):
        books["sum1" if j % 2 else "sum2"][key] = batches[key]
    for role in ("dune", "lake"):
        ids = d.original.permute(sorted(questions), ["recheck", role])
        index[role] = {f"J{i:02}": uid for i, uid in enumerate(ids, 1)}
        books[role] = {key: questions[uid] for key, uid in index[role].items()}
    lock = {
        "cases": d.digest(d.read(HERE / "cases.json")),
        "events": d.digest(events),
        "packets": {k: d.digest(v) for k, v in books.items()},
        "sides": d.digest(sides),
    }
    return books, correct, index, sides, lock


if __name__ == "__main__":
    import sys

    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True)
    events = run(inputs())
    books, _, _, _, lock = packets(events)
    for role, book in books.items():
        d.write(folder / (role + ".json"), book)
    d.write(HERE / "lock.json", lock)
    with (folder / "raw.json").open("x", encoding="utf8") as out:
        json.dump(events, out, ensure_ascii=False)
    print({k: len(v) for k, v in books.items()})
