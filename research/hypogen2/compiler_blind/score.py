"""Score precommitted generation, ranking and one truthful test invoice separately."""

from fractions import Fraction
from itertools import product
from random import Random

from research.hypogen2.compiler.replay import report
from research.hypogen2.p4.design import read, require, write
from research_app import mechanism_compiler as compiler
from research_app.earnings import EarningsError

from .design import HERE, PROMPT, sample, stamp, verify
from .families import SYMBOLS, check_catalog, target
from .probes import columns, math, signature


def holdouts():
    """One to four rows. Ties and zeros plus a wider magnitude range."""
    for row in product((0, 2, 5), repeat=4):
        yield (row,)
        yield (row, (2, 2, 2, 2))
        yield (row, tuple(5 - x for x in row), (0, 5, 2, 0))
    rng = Random(51971)
    for _ in range(257):
        yield tuple(
            tuple(rng.randrange(51) for _ in SYMBOLS) for _ in range(rng.randint(1, 4))
        )


def reference(key, ledger):
    return target(key["family"], key["flags"], key["permutation"], ledger)


def submit(view, answer):
    class Replay:
        def _generate(self, schema, prompt, packet):
            require(
                schema is compiler.Answer and prompt == compiler.PROMPT, "schema drift"
            )
            require(packet == view and PROMPT.startswith(prompt), "model packet drift")
            return answer

    return compiler.generate(report(view), Replay(), compiler.Generate())


def grade_open(view, key, answer):
    pool = submit(view, answer)
    row = {"compiled": pool["ready"], "hit": False, "equal": 0}
    if not pool["ready"]:
        return row | {"error": pool["suggestion"]["reason"]}
    p = compiler.verify(report(view), pool)
    row.update(
        formula=p.primary.render(),
        proxy=p.proxy.render(),
        stress=pool["compiler"]["stress"]["status"],
    )
    if (
        set(p.columns) != set(SYMBOLS)
        or p.constraints
        or any(
            v.kind != "row"
            or v.unit != "元"
            or v.quote != v.label
            or (s + "為" + v.label) not in view["event"].replace("。", "、").split("、")
            for s, v in p.columns.items()
        )
        or p.primary.unit != math.dimension("元")
    ):
        return row | {"error": "ledger schema"}
    for ledger in holdouts():
        expected = reference(key, ledger)
        try:
            actual = signature([p.primary], SYMBOLS, ledger)[0]
        except EarningsError:
            actual = None
        if actual == expected:
            row["equal"] += 1
        elif "failure" not in row:
            row["failure"] = {
                "ledger": list(map(list, ledger)),
                "expected": expected,
                "actual": str(actual),
            }
    row["hit"] = row["equal"] == 500
    return row


def grade_rank(view, key, first, second):
    options, fields = view["options"], key["fields"]
    trees = [math.parse(source, columns(fields)) for source in options.values()]
    same = set(options)
    for ledger in holdouts():
        outputs = signature(trees, fields, ledger)
        truth = reference(key, ledger)
        same.intersection_update(
            k for k, v in zip(options, outputs, strict=True) if v == truth
        )
    require(len(same) == 1, "missing or ambiguous correct option")
    gold = same.pop()
    test = sample(view, key)
    for label in ("diagnostic", "control", "followup"):
        invoice = test[label]
        if invoice is not None:
            require(
                Fraction(invoice["values"][gold]) == reference(key, invoice["rows"]),
                "bad probe",
            )
    trial = test[key["role"]]
    labels = list(trial["values"].values())
    freq = test["distinct_counts_by_rows"][str(len(trial["rows"]))]
    random_score = Fraction(
        sum(i * f for i, f in enumerate(freq)), len(options) * sum(freq)
    )
    one = test["diagnostic"]["values"]
    two = (test["followup"] or test["diagnostic"])["values"]
    return {
        "family": view["issuer"],
        "arm": key["role"],
        "gold": gold,
        "before": first,
        "after": second,
        "pre": int(first == gold),
        "post": int(second == gold),
        "example": trial,
        "distinct": len(set(labels)),
        "invoice_if_truthful": {
            "random": str(random_score),
            "one": str(Fraction(len(set(one.values())), len(options))),
            "two": str(Fraction(len({(one[k], two[k]) for k in one}), len(options))),
            "followup": test["followup"],
        },
    }


def changes(rows):
    return {
        "n": len(rows),
        "before": sum(r["pre"] for r in rows),
        "after": sum(r["post"] for r in rows),
        "fixed": sum(r["post"] > r["pre"] for r in rows),
        "spoiled": sum(r["post"] < r["pre"] for r in rows),
        "switched": sum(r["before"] != r["after"] for r in rows),
    }


def paired(rows):
    blocks = {}
    for row in rows:
        blocks.setdefault(row["family"], {})[row["arm"]] = row["post"] - row["pre"]
    differences = [b["diagnostic"] - b["control"] for b in blocks.values()]
    n = len(differences)
    total = sum(differences)
    trials = [
        sum(x * y for x, y in zip(signs, differences, strict=True))
        for signs in product((-1, 1), repeat=n)
    ]
    return {
        "blocks": n,
        "effect_percentage_points": round(100 * total / n, 3),
        "sign_flip_two_sided": sum(abs(t) >= abs(total) for t in trials) / len(trials),
    }


def score(draw, open_answers, before, after):
    raw, ranked = {}, {}
    ids = {i for i in draw if i.startswith("E")}
    require(
        set(open_answers) == ids and set(before) == set(after) == set(draw) - ids,
        "answer ids",
    )
    for code, (view, key) in draw.items():
        if code in ids:
            raw[code] = grade_open(view, key, open_answers[code])
        else:
            ranked[code] = grade_rank(view, key, before[code], after[code])
    rows = list(ranked.values())

    def mean(field):
        return round(
            float(
                sum(Fraction(x["invoice_if_truthful"][field]) for x in rows) / len(rows)
            ),
            6,
        )

    summary = {
        "catalog_checks": check_catalog(),
        "open": {
            "n": len(raw),
            "compiled": sum(x["compiled"] for x in raw.values()),
            "correct": sum(x["hit"] for x in raw.values()),
            "equal_invoices": sum(x["equal"] for x in raw.values()),
        },
        "all": changes(rows),
        **{
            role: changes([x for x in rows if x["arm"] == role])
            for role in ("control", "diagnostic")
        },
        "paired": paired(rows),
        "uniform_prior_truthful_invoice_only": {
            "none": 0.25,
            **{name: mean(name) for name in ("random", "one", "two")},
        },
    }
    return {"summary": summary, "generation": raw, "ranking": ranked}


def run():
    draw = verify()
    names = ("answers.json", "before.json", "after.json")
    for stage, count in (("first_lock.json", 2), ("second_lock.json", 3)):
        require(
            read(HERE / stage) == {k: stamp(HERE / k) for k in names[:count]},
            "response lock changed",
        )
    return score(draw, *(read(HERE / k) for k in names))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=str)
    args = parser.parse_args()
    result = run()
    if args.save:
        write(args.save, result)
    else:
        require(result == read(HERE / "results.json"), "snapshot mismatch")
    print(result["summary"])
