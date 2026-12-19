"""Exploratory controls for question choice conditional on the same challenge opportunity.

Fix the triggering history, number of questions and row count. Compare the chosen
input with exact averages over fresh valid inputs and over the subset that
separates the survivor from at least one extra rule. No sampling or fitting.
"""

from fractions import Fraction

from research.hypogen2.p4.design import read, require, write
from research_app import receipt_challenge as guard

from .design import HERE, active, build, live


def grid(p, audit, used, n):
    incumbent = p.rules[int(audit["pick"][1:]) - 1].formula
    formulas = [incumbent] + [r["formula"] for r in audit["matches"].values()]
    columns = {
        f.symbol: live.math.Input(**f.model_dump(), quote=f.label, kind="row")
        for f in p.fields
    }
    trees = [live.math.parse(f, columns) for f in formulas]

    def order(x):
        return sum(map(sum, x)), x

    candidates = {
        tuple(sorted(rows))
        for rows in active.single.examples(len(p.fields))
        if len(rows) == n and all(all(r) for r in rows)
    }
    for key in sorted(candidates - used, key=order):
        rows = [dict(zip(columns, map(Fraction, row), strict=True)) for row in key]
        try:
            predicted = [live.exact(live.math.evaluate(tree, rows)) for tree in trees]
        except active.EarningsError:
            continue
        yield rows, predicted[0], len(set(predicted)) > 1


def compare(t, w, drop, entry):
    report = {"target": t.c["issuer"], "event_text": t.c["event"], "horizon": "本期"}
    p = t.p.model_dump()
    if drop:
        p["rules"].pop(w)
    s = guard.Request(context=p)
    used = set()
    history = t.trace("active", w, excluded=w if drop else None)
    for value in history["answers"]:
        q = guard.inspect(report, s)["next"]
        used.add(tuple(tuple(int(r[f.symbol]) for f in t.p.fields) for r in q["rows"]))
        s.replies.append(live.Reading(key=q["key"], amount=value, source="模擬回覆"))
    audit = guard.inspect(report, s)["challenge"]
    require(audit["next"]["rows"] == entry["rows"], "different challenge")
    frozen = list(grid(s.context, audit, used, len(entry["rows"])))
    # Reference answers are read only after fixing both control sets.
    ref = t.trees[t.ids[w]]
    outcomes = [int(live.exact(live.math.evaluate(ref, r)) != v) for r, v, _ in frozen]
    separating = [y for y, (_, _, split) in zip(outcomes, frozen, strict=True) if split]
    require(bool(separating), "missing comparison")
    return {
        "chosen": int(entry["rejected"]),
        "all": [sum(outcomes), len(outcomes)],
        "separating": [sum(separating), len(separating)],
        "simplest": separating[0],
    }


def replay():
    trials = build(read(HERE / "cases.json"))
    out = {}
    for label, d in read(HERE / "challenge.json").items():
        records = {}
        for q, e in d["events"].items():
            t = trials[q]
            for w, x in e.items():
                if x["asked"]:
                    records[q + "/" + w] = compare(
                        t, t.ids.index(w), label == "truth_absent", x
                    )

        def average(k, records=records):
            return round(sum(Fraction(*r[k]) for r in records.values()), 6)

        out[label] = {
            "opportunities": len(records),
            "chosen": sum(r["chosen"] for r in records.values()),
            "simplest": sum(r["simplest"] for r in records.values()),
            "uniform": float(average("all")),
            "uniform_separating": float(average("separating")),
            "events": records,
        }
    return out


def verify():
    result = replay()
    require(result == read(HERE / "controls.json"), "changed controls")
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.record:
        result = replay()
        write(HERE / "controls.json", result)
    else:
        result = verify()
    for k, v in result.items():
        print(k, {a: b for a, b in v.items() if a != "events"})
