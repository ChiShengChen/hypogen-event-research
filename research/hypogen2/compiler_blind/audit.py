"""Post-unmask diagnostics only. Keep the first observation and draft unchanged."""

from collections import Counter
from itertools import permutations

from research.hypogen2.compiler.replay import report
from research.hypogen2.p4.design import read, require, write
from research_app import mechanism_compiler as compiler

from .design import HERE
from .families import BOOK, SYMBOLS, instantiate, oracle
from .probes import columns, math


def exchange_case():
    p = compiler.Program.model_validate(read(HERE / "answers.json")["E02"]["proposal"])
    event = read(HERE / "packets.json")["open"]["items"][1]
    require(event["id"] == "E02", "wrong example")
    r = report(event)
    pool = compiler.generate(r, None, p)
    program = compiler.verify(r, pool)
    old = math.stress(program, exchange=False)
    witness = pool["compiler"]["stress"]
    require(
        witness.get("exchanged") and old["status"] == "unresolved", "no new witness"
    )

    def side(name):
        return [dict(id=str(i), **row) for i, row in enumerate(witness[name]["rows"])]

    checked = compiler.compute(
        r,
        pool,
        compiler.Worksheet(
            formula_id=pool["formula_id"],
            complete=True,
            current=side("current"),
            baseline=side("baseline"),
        ),
    )
    require(checked["comparison"]["effect"] == "missed", "worksheet mismatch")
    return {"before": old, "after": witness, "delta": checked["delta"]}


def contrasts():
    """All ordered pairs of distinct variants, independent of the original draw."""
    counts = Counter()
    recovered = []
    types = Counter()
    for idx, contract in enumerate(BOOK):
        _, fields, variants = instantiate(idx, (0, 0), SYMBOLS)
        variables = list(columns(fields).values())
        for i, j in permutations(range(4), 2):
            prog = math.Compiled(variables, [], variants[i], variants[j], {})
            old = math.stress(prog, exchange=False)
            current = math.stress(prog)
            counts[old["status"] + " -> " + current["status"]] += 1
            types[current["status"]] += 1
            if old["status"] != "unresolved":
                require(old == current, "existing witness changed")
            if "baseline" not in current:
                continue
            require(current["tested"] <= 1024, "sample bound")
            data = []
            for name in ("baseline", "current"):
                point = current[name]
                rows = [tuple(int(row[k]) for k in SYMBOLS) for row in point["rows"]]
                a, b = (oracle(idx, divmod(v, 2), rows) for v in (i, j))
                require(
                    (str(a), str(b)) == (point["primary"], point["proxy"]),
                    "arithmetic mismatch",
                )
                data.append((a, b))
            (a, b), (c, d) = data
            require(
                {
                    "missed": b == d and a != c,
                    "opposite": (a - c) * (b - d) < 0,
                    "vanished": a == c and b != d,
                    "magnitude": (a - c) != (b - d),
                }[current["status"]],
                "incorrect comparison",
            )
            if old["status"] != current["status"]:
                recovered.append(
                    {
                        "issuer": contract.issuer,
                        "primary": variants[i],
                        "proxy": variants[j],
                        "witness": current,
                    }
                )
    return {
        "ordered_pairs": sum(counts.values()),
        "transitions": dict(counts),
        "current": dict(types),
        "recovered": recovered,
    }


def run():
    return {"exchange_case": exchange_case(), "comparisons": contrasts()}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=str)
    args = parser.parse_args()
    result = run()
    if args.save:
        write(args.save, result)
    else:
        require(read(HERE / "audit.json") == result, "changed audit")
    print(result["exchange_case"])
    print(result["comparisons"]["transitions"])
