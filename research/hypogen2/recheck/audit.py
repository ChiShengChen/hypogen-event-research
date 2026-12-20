"""Post-hoc checks only. Inspect overlap and separate unresolved first choices."""

import sys
from collections import Counter

from research.hypogen2.composition.verify import certify
from research.hypogen2.synthesis.sensitivity import program

from . import score, trial
from .trial import HERE, d, fit, method, old


def witness(t, top, target, known):
    for b in method.active.probes(t.p, {"top": top, "truth": target}, 3):
        x, y = b.outputs
        rows = [dict(zip(t.c["fields"], map(str, r), strict=True)) for r in b.rows]
        if any(r["rows"] == rows for r in known):
            continue
        return {"rows": rows, "first": x, "truth": y}
    raise ValueError("missing held-out witness")


def distribute(tree):
    """SUM is linear. Never push it through a floor, gate, peak or cap."""
    if tree.op == "SUM" and tree.args[0].op in ("+", "-"):
        child = tree.args[0]
        return method.node(
            child.op, *(distribute(method.node("SUM", a)) for a in child.args)
        )
    if tree.args:
        return method.node(tree.op, *(distribute(a) for a in tree.args))
    return tree


def audit():
    traces = d.read(HERE / "traces.json")
    data = {}
    previous = set()
    previous_sets = set()
    for batch in fit.batches().values():
        for q, c in batch:
            shapes = tuple(
                sorted(program(t) for t in d.original.Trial(c, q).trees.values())
            )
            previous.update(shapes)
            previous_sets.add(shapes)
    for group, items in (("development", old.inputs()), ("new", trial.inputs())):
        results = {}
        repeated = []
        shapes = set()
        seen = Counter()
        for q, c in items:
            t = d.original.Trial(c, q)
            shape = tuple(sorted(program(t) for t in t.trees.values()))
            if shape in previous_sets or shape in shapes:
                repeated.append(q)
            shapes.add(shape)
            for k, r in traces[group][q].items():
                target = t.trees[k]
                novel = program(target) not in previous
                seen["novel_targets"] += int(novel)
                if r["state"] != "wrong":
                    continue
                seen["novel_in_wrong"] += int(novel)
                row = r["submission"]
                follow = row["follow"][0]
                top = old.formula.parse(t, follow["proposals"][0])
                ledger = row["trace"] + [follow]
                d.require(
                    all(
                        d.answer(top, b) == b["amount"] == d.answer(target, b)
                        for b in ledger
                    ),
                    "known amounts",
                )
                matched = sum(
                    d.answer(old.formula.parse(t, f), follow) == follow["amount"]
                    for f in row["panel"]
                )
                record = {
                    "novel_target": novel,
                    "matching_panel": matched,
                    "first": top.render(),
                    "truth": target.render(),
                }
                if r["hits"]["designed"][0]:
                    seen["novel_recovered"] += int(novel)
                    cert = certify(top, target, tuple(c["fields"]))
                    d.require(cert["method"] != "counterexample", "unseen row failure")
                    if cert["method"] == "unchecked":
                        d.require(
                            program(distribute(top)) == program(distribute(target)),
                            "not proved",
                        )
                        cert["method"] = "linear_sum"
                    record.update(cert)
                else:
                    record.update(
                        method="first_missed", witness=witness(t, top, target, ledger)
                    )
                results[q + "/" + k] = record
        distinct = [
            r for q, g in traces[group].items() if q not in repeated for r in g.values()
        ]
        data[group] = {
            "distinct_first": {
                a: sum(score.first(r, a) for r in distinct) for a in score.ARMS
            },
            "distinct_n": len(distinct),
            "distinct_wrong": sum(r["state"] == "wrong" for r in distinct),
            "structure_repeats": repeated,
            **seen,
            "methods": dict(Counter(x["method"] for x in results.values())),
            "cases": results,
        }
        previous_sets.update(shapes)
        for shape in shapes:
            previous.update(shape)
    return data


if __name__ == "__main__":
    out = audit()
    path = HERE / "audit.json"
    if "--record" in sys.argv:
        d.write(path, out)
    else:
        d.require(out == d.read(path), "audit drift")
    for group, x in out.items():
        print(group, {k: v for k, v in x.items() if k != "cases"})
        for k, r in x["cases"].items():
            if "witness" in r:
                print(k, r["witness"])
