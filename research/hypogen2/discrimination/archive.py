"""Conditional simulation on the preceding 24 hybrid notices. No new model replies."""

from collections import Counter
from fractions import Fraction

from research.hypogen2.compiler.replay import report
from research.hypogen2.hybrid import score as old
from research.hypogen2.p4.design import digest, read, require, write
from research.hypogen2.receipts.design import live, sheets, table
from research_app import receipt_alternatives as extra
from research_app import receipt_discrimination as active

from .design import HERE


def follow(r, p, reference, totals, w, record):
    rep = report(r["view"])
    tx = {
        f.symbol: next(k for k, v in r["fields"].items() if v == [f.label, f.unit])
        for f in p.fields
    }
    body = extra.Inquiry(
        proposal=p.model_dump(), batches=sheets(r, fields=tx), complete=True, budget=2
    )
    before, tickets, kept, _alerts = record["traces"]["archive"][w]
    for ticket in tickets:
        q = live.plan(rep, body)["next"]
        require(q["ticket"] == ticket, "archive ticket")
        body.readings.append(
            live.Reading(
                key=q["key"], amount=totals[ticket][w], source="模擬結清單 " + ticket
            )
        )
    original = live.plan(rep, body)
    require(original["active"] == kept and not original["next"], "archive trace")
    result = {
        "before": before,
        "after": before,
        "tickets": tickets,
        "initial": kept,
        "rows": [],
        "answers": [],
    }
    if before != "unresolved":
        return result
    session = active.Session(context=body)
    while True:
        state = active.plan(rep, session)
        q = state["next"]
        if not q:
            break
        # Only now ask the reference for a payment on this particular input.
        tree = reference[w]
        if not {x.op for x in tree.walk() if not x.args} <= set(tx.values()):
            return result | {"skip": "reference uses unavailable fields"}
        rows = [{tx[k]: Fraction(v) for k, v in row.items()} for row in q["rows"]]
        amount = live.exact(live.math.evaluate(tree, rows))
        session.replies.append(
            live.Reading(key=q["key"], amount=amount, source="條款模擬")
        )
        result["rows"].append(q["rows"])
        result["answers"].append(amount)
    survivors = state["active"]
    if not survivors:
        after = "conflict"
    elif len(survivors) > 1:
        after = "unresolved"
    else:
        after = "correct" if record["mapping"][survivors[0]] == w else "wrong"
    return result | {"after": after, "keep": survivors, "stop": state["status"]}


def replay():
    cases, answers, usage, base = (
        read(old.HERE / (k + ".json")) for k in ("cases", "answers", "usage", "results")
    )
    records, state, *_ = old.restore(cases, answers, usage)
    require(
        base["answers"] == digest(answers) and base["usage"] == digest(usage),
        "archive inputs",
    )
    results = {}
    for q, r in records.items():
        reference = live.compile_rules(
            r["view"]["event"], live.Proposal(**r["proposal"])
        )
        totals = table(r)
        p = state["pools"][q]["hybrid"]
        record = base["events"][q]["hybrid"]
        results[q] = {w: follow(r, p, reference, totals, w, record) for w in reference}
    all_rows = [row for e in results.values() for row in e.values()]

    def counts(rows, key):
        counter = Counter(x[key] for x in rows)
        return {k: counter[k] for k in ("correct", "wrong", "unresolved", "conflict")}

    before = counts(all_rows, "before")
    require(
        len(all_rows) == 96
        and all(
            v == base["summary"]["hybrid"]["archive"][k] for k, v in before.items()
        ),
        "hybrid baseline",
    )
    residual = [x for x in all_rows if x["before"] == "unresolved"]
    return {
        "original": digest(base),
        "before": before,
        "after": counts(all_rows, "after"),
        "residual": counts(residual, "after"),
        "skips": sum("skip" in x for x in residual),
        "questions": sum(len(x["answers"]) for x in residual),
        "rows": sum(len(rs) for x in residual for rs in x["rows"]),
        "events": results,
    }


def verify():
    result = replay()
    require(result == read(HERE / "archive.json"), "changed archive replay")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.record:
        result = replay()
        write(HERE / "archive.json", result)
    else:
        result = verify()
    print({k: v for k, v in result.items() if k != "events"})
