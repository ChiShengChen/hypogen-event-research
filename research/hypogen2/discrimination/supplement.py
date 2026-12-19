"""Exploratory independent answers to residual and falsification questions only.

Run after inspecting the primary and oracle results. Freeze all supplementary
booklets before issuing any of them. Keep the preceding exact simulated trajectory
fixed. Each responder sees at most one clause per notice, never the reference
formula, previous amounts, remaining candidates, proposed totals, or condition.
No retakes. Report invalid/missing answers separately and never add a correct
singleton on the basis of an alternative. This cannot revise the primary trial.
"""

from collections import Counter
from hashlib import sha256
from pathlib import Path

from research.hypogen2.hybrid import score as old
from research.hypogen2.p4.design import digest, read, require, write
from research.hypogen2.receipts.design import permute, summary
from research_app import receipt_challenge as guard

from .design import HERE, RESPOND, active, append_answers, build


def describe(p, rows):
    grid = tuple(tuple(int(r[f.symbol]) for f in p.fields) for r in rows)
    item = active.Probe(grid, ())
    choice = active.Choice(item, 0, 0, 0, 0, ())
    return active.describe(p, choice, (), ())["question"]


def records():
    previous = read(old.HERE / "results.json")
    single = read(old.HERE / "clarify.json")["hybrid"]["events"]
    source, state, *_ = old.restore(
        *(read(old.HERE / (name + ".json")) for name in ("cases", "answers", "usage"))
    )
    for q, all_worlds in read(HERE / "archive.json")["events"].items():
        r = source[q]
        p = state["pools"][q]["hybrid"]
        for w, x in all_worlds.items():
            if x["before"] != "unresolved":
                continue
            (rows,) = x["rows"]
            original = next(
                item["example"] for item in single[q] if item["active"] == x["initial"]
            )
            require(
                sorted(map(digest, original["rows"])) == sorted(map(digest, rows)),
                "prior input differs",
            )
            clause = r["proposal"]["rules"][int(w[1:]) - 1]["label"]
            yield (
                "archive",
                q,
                w,
                {
                    "event": r["view"]["event"],
                    "clause": clause,
                    "question": describe(p, rows),
                },
                {
                    "exact": x["answers"][0],
                    "predictions": original["predictions"],
                    "mapping": previous["events"][q]["hybrid"]["mapping"],
                },
            )
    trials = build(read(HERE / "cases.json"))
    for arm, d in read(HERE / "challenge.json").items():
        for q, worlds in d["events"].items():
            t = trials[q]
            for w, x in worlds.items():
                if x["asked"]:
                    yield (
                        arm,
                        q,
                        w,
                        {
                            "event": t.c["event"],
                            "clause": t.rules[t.ids.index(w)][0],
                            "question": describe(t.p, x["rows"]),
                        },
                        {"exact": x["amount"], "incumbent": x["expected"]},
                    )


def prepare():
    tasks = {}
    scoring = {}
    for arm, q, w, item, details in records():
        key = q, w, digest(item)
        tasks[key] = item
        scoring[arm, q, w] = key, details
    books = {}
    mapping = {}
    for n in range(4):
        name = "extra" + str(n)
        selected = [
            k
            for k in tasks
            if permute(["K1", "K2", "K3", "K4"], ["more", k[0]])[n] == k[1]
        ]
        mapping[name] = {
            f"U{i:02}": key for i, key in enumerate(permute(selected, name), 1)
        }
        books[name] = {
            "instruction": RESPOND,
            "items": {a: tasks[key] for a, key in mapping[name].items()},
        }
    paths = [
        Path(__file__),
        Path(guard.__file__),
        HERE / "archive.json",
        HERE / "challenge.json",
    ]
    stamp = {
        "sources": {p.name: sha256(p.read_bytes()).hexdigest() for p in paths},
        "books": summary(books),
        "mapping": digest(mapping),
        "grading": digest(list(scoring.items())),
    }
    return books, mapping, scoring, stamp


def score(raw, mapping, scoring):
    answers = {}
    append_answers(answers, raw, mapping)
    totals = {k: Counter() for k in ("archive", "full", "truth_absent")}
    log = {}
    for (arm, q, w), (key, d) in scoring.items():
        v = answers[key]
        if v is None:
            verdict = "missing"
        elif arm == "archive":
            kept = [k for k, x in d["predictions"].items() if x == v]
            require(len(kept) <= 1, "ambiguous predictions")
            verdict = (
                "conflict"
                if not kept
                else "correct"
                if d["mapping"][kept[0]] == w
                else "wrong"
            )
        else:
            verdict = "rejected" if v != d["incumbent"] else "consistent"
        counter = totals[arm]
        counter["n"] += 1
        counter["exact"] += v == d["exact"]
        counter[verdict] += 1
        log[f"{arm}/{q}/{w}"] = [v, d["exact"], verdict]
    return {
        "unique": len(answers),
        "digest": digest(raw),
        "outcomes": totals,
        "details": log,
    }


def run(folder=None, collect=False):
    books, mapping, scoring, stamp = prepare()
    path = HERE / "supplement_lock.json"
    if folder and not collect:
        write(path, stamp)
        for name, book in books.items():
            write(folder / (name + ".json"), book)
        return {k: len(v["items"]) for k, v in books.items()}
    require(read(path) == stamp, "supplement drift")
    out = HERE / "supplement.json"
    raw = (
        {k: read(folder / (k + "_out.json")) for k in books}
        if folder
        else read(out)["raw"]
    )
    result = score(raw, mapping, scoring)
    if folder:
        write(out, {"raw": raw, "result": result})
    else:
        require(result == read(out)["result"], "supplement score")
    return result["outcomes"]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path)
    parser.add_argument("--collect", action="store_true")
    args = parser.parse_args()
    print(run(args.folder, args.collect))
