"""Replay first drafts unchanged. Direct numerical evaluation and independent votes."""

from collections import Counter
from fractions import Fraction
from itertools import product
from random import Random

from research.hypogen2.compiler.replay import report
from research.hypogen2.compiler_blind.probes import columns, math, signature
from research.hypogen2.compiler_blind.score import submit
from research.hypogen2.p4.design import compact, read, require, tokens, write
from research_app import mechanism_compiler as mc
from research_app.earnings import EarningsError

from .design import (
    ARMS,
    HERE,
    ROLES,
    answers,
    build,
    lock,
    lock_review,
    packets,
    reviews,
)


def ledgers(width):
    for x in product((0, 2), repeat=width):
        yield (x,)
        yield (x, tuple(2 - z for z in x))
        yield (x, (1,) * width, (3,) * width)
    rng = Random(71463 + width)
    for _ in range(500 - 3 * 2**width):
        yield tuple(
            tuple(rng.randrange(37) for _ in range(width))
            for _ in range(rng.randint(1, 5))
        )


def truth(r):
    fields = r["fields"]
    inputs = columns(fields)
    trees = [math.parse(x, inputs) for x in [r["reference"], *r["options"].values()]]
    ys = [signature(trees, fields, ledger) for ledger in ledgers(len(fields))]
    signals = list(zip(*ys, strict=True))
    require(len(set(signals[1:])) == 4, "indistinguishable options")
    require(
        signals[0] == signals[int(r["correct"][1:])], "display transform changed truth"
    )
    return signals[0]


def check(proposal, r, expected, budget):
    result = submit(r["view"], proposal)
    info = {"ready": result["ready"], "hit": False, "equal": 0, "within_budget": budget}
    if not result["ready"]:
        return info | {"issue": result["suggestion"]["reason"]}
    p = mc.verify(report(r["view"]), result)
    info["stress"] = result["compiler"]["stress"]["status"]
    fields = r["fields"]
    mapping = {label: (k, unit) for k, (label, unit) in fields.items()}
    if (
        p.primary.unit != math.dimension(r["unit"])
        or any(
            x.kind != "row" or x.quote not in mapping or mapping[x.quote][1] != x.unit
            for x in p.columns.values()
        )
        or len({x.quote for x in p.columns.values()}) != len(p.columns)
    ):
        return info | {"issue": "field quote, unit or source mismatch"}
    translate = {k: mapping[x.quote][0] for k, x in p.columns.items()}
    for ledger, gold in zip(ledgers(len(fields)), expected, strict=True):
        rows = []
        for row in ledger:
            data = dict(zip(fields, map(Fraction, row), strict=True))
            rows.append({k: data[v] for k, v in translate.items()})
        try:
            actual = (
                math.evaluate(p.primary, rows)
                if all(p.feasible(r) for r in rows)
                else None
            )
        except EarningsError:
            actual = None
        if actual == gold:
            info["equal"] += 1
        elif "failure" not in info:
            info["failure"] = {
                "rows": list(map(list, ledger)),
                "columns": list(fields),
                "target": str(gold),
                "submitted": str(actual),
            }
    info["hit"] = budget and info["equal"] == 500
    return info


def decisions(raw, mapping):
    require(set(raw) == set(mapping), "incomplete ballots")
    out = {}
    for code, row in raw.items():
        require(
            set(row) == {"fit", "test", "reason"}
            and all(type(row[k]) is int and row[k] in (0, 1) for k in ("fit", "test"))
            and 0 < len(row["reason"]) <= 80,
            "vote schema",
        )
        out[mapping[code]] = row
    return out


def compare(rows, a, b):
    by_pair = Counter()
    gains = losses = switched = 0
    for row in rows:
        x, y = row["rank"][a], row["rank"][b]
        switched += x != y
        gain = int(y == row["gold"]) - int(x == row["gold"])
        gains += gain > 0
        losses += gain < 0
        by_pair[row["pair"]] += gain
    effect = sum(by_pair.values())
    null = [
        sum(x * s for x, s in zip(by_pair.values(), signs, strict=True))
        for signs in product((-1, 1), repeat=len(by_pair))
    ]
    return {
        "gains": gains,
        "losses": losses,
        "switched": switched,
        "effect_pp": 100 * effect / len(rows),
        "descriptive_sign_flip": sum(abs(t) >= abs(effect) for t in null) / len(null),
    }


def score(pairs, raw, ballots, *, count):
    records = build(pairs)
    books = packets(records)
    require(lock(pairs, books) == read(HERE / "lock.json"), "design changed")
    responses = {arm: answers(records, raw, arm) for arm in ROLES}
    sheets, mapping = reviews(records, responses["generate"])
    require(
        lock_review(raw, sheets) == read(HERE / "review_lock.json"), "response changed"
    )
    votes = {j: decisions(ballots[j], mapping[j]) for j in ("a", "b")}
    rows = {}
    for q, r in sorted(records.items()):
        proposal = responses["generate"][q]
        size = count(compact({q: proposal}))
        grade = check(proposal, r, truth(r), size <= 1200)
        decisions_by_judge = {j: xs[q] for j, xs in votes.items()}
        dual = all(x["fit"] and x["test"] for x in decisions_by_judge.values())
        rank = {arm: responses[arm][q] for arm in ARMS}
        rows[q] = {
            "pair": r["pair"] + 1,
            "side": r["side"],
            "issuer": r["view"]["issuer"],
            "gold": r["correct"],
            "reference": r["reference"],
            "generation": grade,
            "tokens": size,
            "votes": decisions_by_judge,
            "dual": dual,
            "joint": dual and grade["hit"],
            "rank": rank,
            "distinct": {
                a: len(set(r["example"][a]["values"].values()))
                for a in ("control", "diagnostic")
            },
        }

    def totals(fn):
        wins = Counter(r["pair"] for r in rows.values() if fn(r))
        return {
            "cases": sum(wins.values()),
            "pairs": sum(n == 2 for n in wins.values()),
        }

    summary = {
        "n": len(rows),
        "pairs": len(pairs),
        "compiled": totals(lambda r: r["generation"]["ready"]),
        "numerical": totals(lambda r: r["generation"]["hit"]),
        "double_review": totals(lambda r: r["dual"]),
        "joint": totals(lambda r: r["joint"]),
        "judges_agree": {
            k: sum(r["votes"]["a"][k] == r["votes"]["b"][k] for r in rows.values())
            for k in ("fit", "test")
        },
        "rank": {a: totals(lambda r, a=a: r["rank"][a] == r["gold"]) for a in ARMS},
        "changes": {
            a: compare(rows.values(), a, "diagnostic") for a in ("plain", "control")
        },
        "distinct": {
            a: dict(Counter(str(r["distinct"][a]) for r in rows.values()))
            for a in ("control", "diagnostic")
        },
        "adjustment_form": sum(r["adjustment_form"] for r in records.values()),
        "max_response": max(row["tokens"] for row in rows.values()),
        "visible_tokens": {
            arm: sum(
                count(b["instruction"] + "\n" + compact(item))
                + count(compact({item["id"]: responses[arm][item["id"]]}))
                for name, b in books.items()
                if name.startswith(arm)
                for item in b["items"]
            )
            for arm in ROLES
        },
    }
    return {"summary": summary, "cases": rows}


def run():
    return score(
        *(read(HERE / f) for f in ("cases.json", "responses.json", "votes.json")),
        count=tokens(),
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=str)
    args = parser.parse_args()
    result = run()
    if args.save:
        write(args.save, result)
    else:
        require(result == read(HERE / "results.json"), "snapshot changed")
    print(result["summary"])
