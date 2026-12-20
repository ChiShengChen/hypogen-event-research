"""One immutable trace per world. Collect submissions before scoring held-out bills."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from research.hypogen2.rebuild import review as formula

from . import fit
from .fit import HERE, d, engine, old, probe, rival, setup

ARMS = ("previous", "rerank", "fill", "combined")
TASKS = ("recovery", "fields")


def inputs():
    cases = d.read(HERE / "cases.json")
    d.require(len(cases) == len({c["event"] for c in cases}) == 32, "notices")
    return [
        (f"Q{i:02}", c)
        for i, c in enumerate(d.original.permute(cases, "active-queries"), 1)
    ]


def submit(pool, task):
    old_forms = [x["formula"] for x in pool.prior.pool] + pool.prior.selected
    additions = pool.rows[pool.previous :]

    def ranked(previous):
        return [x["formula"] for x in engine.ranked(pool, task, previous_only=previous)]

    return {
        "old": list(dict.fromkeys(old_forms)),
        "new": [x["formula"] for x in additions],
        "answers": {
            "previous": pool.prior.selected,
            "rerank": ranked(True),
            "fill": (pool.prior.selected + [x["formula"] for x in additions])[:2],
            "combined": ranked(False),
        },
        "scanned": pool.examined,
        "capped": pool.capped,
    }


def evaluate(job):
    q, c = job
    t = d.original.Trial(c, q)
    d.require(
        len(t.rules) == 4
        and len(set(zip(*(b.outputs for b in t.bank), strict=True))) == 4,
        "rules",
    )
    out = {}
    report, req = setup(t, None)
    full = probe.Planner(report, req)
    for w, k in enumerate(t.ids):
        control, _ = old.play(full, report, req, t, w, t.all)
        report2, req2 = setup(t, w)
        game = probe.Planner(report2, req2)
        visible = [i for i in t.all if i != w]
        row, trace = old.play(game, report2, req2, t, w, visible)
        recovery = row | {"trace": trace, "control": control["state"]}
        if row["state"] == "conflict":
            recovery.update(submit(fit.proposals(report2, game, trace), "recovery"))
        else:
            # Protect the #184 top position and optional existing same-total rival.
            answers = []
            if row["state"] == "wrong" and game.detail:
                prior = rival.submit(report2, game, trace)
                answers = [x for x in (prior["first"], prior["simple"]) if x]
            recovery.update(old=answers, new=[], answers={a: answers for a in ARMS})
        ledger, cold = fit.from_fields(t, q, k)
        out[k] = {
            "recovery": recovery,
            "fields": {"trace": ledger, **submit(cold, "fields")},
        }
    return q, out


def run(jobs, workers=6):
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(evaluate, jobs))


def packets(events):
    books = {"odd": {}, "even": {}}
    items, methods, expected = {}, {}, {}
    for i, (q, c) in enumerate(inputs(), 1):
        t = d.original.Trial(c, q)
        rows = events[q]
        k = next(
            (k for k in t.ids if rows[k]["recovery"]["state"] == "conflict"), t.ids[0]
        )
        visible = {"event": c["event"], "fields": c["fields"]}
        observations = [obs for task in TASKS for obs in rows[k][task]["trace"]]
        observations = d.original.permute(observations, ["ledgers", q])
        books["odd" if i % 2 else "even"][q] = visible | {
            "clause": t.rules[t.ids.index(k)][0],
            "bills": [x["rows"] for x in observations],
        }
        expected[q] = [x["amount"] for x in observations]
        for arm in ("previous", "combined"):
            fs = rows[k]["recovery"]["answers"][arm]
            if fs:
                code = formula.normalize(t, fs[0])
                uid = d.digest([q, code])
                items[uid] = visible | {"formula": code}
                methods[q + "/" + arm] = uid
        if i <= 2:
            items[f"control{i}"] = visible | {
                "formula": ("SUM(F)", "SUM(A-A)-SUM(A)")[i - 1]
            }
    mapping = {}
    for role in ("maple", "cedar"):
        order = d.original.permute(sorted(items), ["composition", role])
        mapping[role] = {f"J{i:02}": k for i, k in enumerate(order, 1)}
        books[role] = {k: items[uid] for k, uid in mapping[role].items()}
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
