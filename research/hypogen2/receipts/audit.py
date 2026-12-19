"""Diagnostics after unmasking: fair fixed schedules, thresholds and example requests."""

from itertools import permutations

from research.hypogen2.compiler.replay import report
from research.hypogen2.p4.design import compact, read, require, write
from research_app import receipt_alternatives as extra
from research_app import receipt_boundary as boundary

from .design import HERE, LEDGERS, SLOTS, build, live, retrieve, sheets, table


def cost_matched(ys):
    """Fix order but skip any read that cannot split the remaining candidates."""

    def evaluate(order):
        reads, hits = 0, 0
        leaves = set()
        for truth in SLOTS:
            keep = SLOTS
            for q in order:
                if len({ys[q][k] for k in keep}) == 1:
                    continue
                reads += 1
                keep = tuple(k for k in keep if ys[q][k] == ys[q][truth])
            hits += len(keep) == 1
            leaves.add(keep)
        return hits, len(leaves), -reads

    order = max(permutations(LEDGERS, 2), key=evaluate)
    hits, groups, negative = evaluate(order)
    return {
        "schedule": list(order),
        "correct": hits,
        "groups": groups,
        "reads": -negative,
    }


def exercise(record, p, ys, world):
    p = extra.Candidates.model_validate(p)
    col = {v[0]: k for k, v in record["fields"].items()}
    source = report(record["view"])
    b = extra.Inquiry(
        proposal=p,
        batches=sheets(record, fields={f.symbol: col[f.label] for f in p.fields}),
        complete=True,
        budget=2,
    )
    log = []
    while True:
        result = boundary.plan(source, b)
        action = result["next"]
        if not action:
            return result, log
        ticket = action["ticket"]
        amount = ys[ticket][world]
        b.readings.append(
            live.Reading(key=action["key"], source="合成測試 " + ticket, amount=amount)
        )
        log.append(
            {"id": ticket, "predictions": action["predictions"], "amount": amount}
        )


def run():
    records = build(read(HERE / "cases.json"))
    drafts = retrieve(records, read(HERE / "first.json"), "open")
    baseline = read(HERE / "results.json")
    rows = {}
    alerts = {"correct": 0, "wrong": 0}
    for q, r in records.items():
        ys = table(r)
        fixed = cost_matched(ys)
        plan = baseline["cases"][q]["closed"]["plan2"]
        require(fixed["correct"] <= plan["correct"], "policy bound")
        warnings = {}
        for world in SLOTS:
            result, log = exercise(r, drafts[q]["proposal"], ys, world)
            state, trace, active = baseline["cases"][q]["traces"]["two"][world]
            require(
                [x["id"] for x in log] == trace and result["active"] == active,
                "changed frozen path",
            )
            if result["boundary_questions"]:
                alerts[state] += 1
                warnings[world] = result["boundary_questions"]
        rows[q] = {
            "fixed": fixed,
            "adaptive_reads": plan["reads"],
            "boundary": warnings,
        }
    sample = records["E07"]
    answer, log = exercise(
        sample, sample["proposal"], table(sample), baseline["cases"]["E07"]["truth"]
    )
    return {
        "summary": {
            "fixed_correct": sum(v["fixed"]["correct"] for v in rows.values()),
            "fixed_reads": sum(v["fixed"]["reads"] for v in rows.values()),
            "adaptive_reads": sum(v["adaptive_reads"] for v in rows.values()),
            "alerts": alerts,
        },
        "example": {"id": "E07", "queries": log, "remaining": answer["active"]},
        "cases": rows,
    }


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("--save", action="store_true")
    args = p.parse_args()
    result = run()
    if args.save:
        write(HERE / "audit.json", result)
    else:
        require(result == read(HERE / "audit.json"), "diagnostic drift")
    print(compact(result["summary"]))
