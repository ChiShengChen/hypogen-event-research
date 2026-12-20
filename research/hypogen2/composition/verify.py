"""Post-hoc checks for the first-place recoveries outside the old retained pool.

No ranking, generation or label decisions depend on this module. The row proof
only applies to two sums of row expressions over the specified integer domain.
"""

from collections import Counter
from fractions import Fraction
from itertools import product

from research.hypogen2.rebuild import score as hidden
from research.hypogen2.synthesis.sensitivity import program

from . import fit, trial
from .trial import HERE, d, engine, formula


def certify(left, right, symbols):
    if program(left) == program(right):
        return {"method": "same_tree", "rows": 0}
    if left.op != "SUM" or right.op != "SUM":
        return {"method": "unchecked", "rows": 0}
    checked = 0
    for values in product(range(1, 7), repeat=len(symbols)):
        bill = [dict(zip(symbols, map(Fraction, values), strict=True))]
        if engine.m.evaluate(left, bill) != engine.m.evaluate(right, bill):
            return {"method": "counterexample", "rows": checked, "bill": list(values)}
        checked += 1
    return {"method": "sum_by_rows", "rows": checked}


def earlier_formulas(t, task, w):
    fields = t.p.fields
    cols = engine.gen.columns(fields)
    yield from engine.gen.grammar(fields)
    if task == "recovery":
        report, req = trial.setup(t, w)
        game = trial.probe.Planner(report, req)
        yield from engine.gen.scopes(list(game.trees.values()), cols)
        for *_, tree in d.repair._pool(game.trees, cols):
            yield tree
        for tree, _ in game.outside.values():
            yield tree


def audit(events):
    evidence = {}
    old = set()
    for batch in fit.batches().values():
        for q, c in batch:
            old.update(program(t) for t in d.original.Trial(c, q).trees.values())
    for q, c in trial.inputs():
        t = d.original.Trial(c, q)
        for w, k in enumerate(t.ids):
            for task, entry in events[q][k].items():
                if entry["old_hit"] or not any(entry["combined"][:1]):
                    continue
                top = formula.parse(t, entry["answers"]["combined"][0])
                target = t.trees[k]
                result = certify(top, target, tuple(c["fields"]))
                result["target_seen"] = program(target) in old
                # Even a pre-truncation formula must match the known bills.
                seen = set()
                hits = []
                check = hidden.compare(t, w, entry["trace"], hidden.bills(q, t))
                known = [
                    (d.repair.old._values(x["rows"]), Fraction(x["amount"]))
                    for x in entry["trace"]
                ]
                for x in earlier_formulas(t, task, w):
                    if x in seen or x.unit != engine.gen.MONEY:
                        continue
                    seen.add(x)
                    if any(engine.m.evaluate(x, b) != a for b, a in known):
                        continue
                    if check(x.render())["hit"]:
                        hits.append(x.render())
                result.update(earlier_examined=len(seen), earlier_hits=hits)
                evidence[f"{task}/{q}/{k}"] = result
    return evidence


if __name__ == "__main__":
    import sys

    records = audit(d.read(HERE / "traces.json"))
    path = HERE / "verify.json"
    if "--record" in sys.argv:
        d.write(path, records)
    else:
        d.require(records == d.read(path), "post-hoc audit drift")
    for task in trial.TASKS:
        group = [v for k, v in records.items() if k.startswith(task + "/")]
        print(
            task,
            Counter(x["method"] for x in group),
            sum(x["rows"] for x in group),
            sum(x["target_seen"] for x in group),
            sum(bool(x["earlier_hits"]) for x in group),
        )
