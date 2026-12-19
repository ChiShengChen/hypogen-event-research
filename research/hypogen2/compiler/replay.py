"""Offline expressibility and arithmetic. Drafts were authored for these examples.

No new generations, no judges. Programs are fixed inputs. Expected calculations
and mutation checks run after the event-only generation interface returns.
"""

import argparse
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path

from research.hypogen2.p4.design import read, require, write
from research_app import mechanism_compiler as compiler
from research_app import mechanism_math, settlement

HERE = Path(__file__).resolve().parent
EVENTS_SHA = "dc74fb2cf2b1c7ca067681c410c24512ebe4410b054e28f881f9490a44ef8fd3"


def report(event):
    return {
        "target": event["issuer"],
        "horizon": event["period"],
        "event_text": event["event"],
    }


def replay(row):
    e, p = row["event"], row["program"]
    expected = {k: e[k] for k in ("issuer", "period", "event")}
    calls = []

    class Recorded:
        def _generate(self, schema, instruction, packet):
            require(
                packet == expected
                and schema is compiler.Answer
                and instruction == compiler.PROMPT,
                "model packet",
            )
            calls.append(packet)
            return {"proposal": deepcopy(p), "gap": ""}

    source = report(e)
    require(
        not settlement.generate(source)["ready"], "already covered by the old rules"
    )
    result = compiler.generate(source, Recorded(), compiler.Generate())
    require(
        len(calls) == result["calls"] == 1 and result["ready"], "draft did not compile"
    )
    manual = compiler.generate(source, None, compiler.Program.model_validate(p))
    require(
        manual["calls"] == 0 and manual["formula_id"] == result["formula_id"],
        "manual path mismatch",
    )
    program = compiler.verify(source, result)
    spec = result["compiler"]
    witness = spec["stress"]
    require(witness["status"] in ("missed", "opposite"), "no direction witness")

    # Replay exactly the proposed counterexample through the real two-period calculator.
    def rows(side):
        return [
            {"id": str(i), **{k: r[k] for k in spec["fields"]}}
            for i, r in enumerate(witness[side]["rows"])
        ]

    sheet = compiler.Calculate(
        formula_id=result["formula_id"],
        pool_key="a" * 64,
        complete=True,
        current=rows("current"),
        baseline=rows("baseline"),
    )
    calc = compiler.compute(source, result, sheet)
    require(calc["comparison"]["effect"] == witness["status"], "unreplayable example")
    a, b = (witness[k] for k in ("current", "baseline"))
    y = Fraction(a["primary"]) - Fraction(b["primary"])
    x = Fraction(a["proxy"]) - Fraction(b["proxy"])
    require(
        y != 0 and (x == 0 if witness["status"] == "missed" else x * y < 0),
        "incorrect witness",
    )
    for change in (
        {"clue": "此段引文並未出現在原始事件中"},
        {"unit": "英里"},
        {"formula": p["formula"] + "+10"},
        {"formula": "SUM(" + p["formula"] + ")"},
        {"proxy": p["formula"]},
    ):
        bad = compiler.generate(
            source, None, compiler.Program.model_validate(p | change)
        )
        require(not bad["ready"], "invalid variant accepted")
    return (
        program,
        result,
        {
            "formula_id": result["formula_id"],
            "formula": p["formula"],
            "proxy": p["proxy"],
            "unit": p["unit"],
            "proxy_unit": spec["proxy_unit"],
            "stress": witness,
        },
    )


def check_voyages(program, separate):
    # Independently compute fees by counting hours beyond the allowance.
    def overtime(t, allowed):
        return len(range(allowed, t))

    count = 0
    for a, b, c, d in product(range(5), repeat=4):
        rows = [{k: Fraction(x) for k, x in zip("ABCD", (a, b, c, d), strict=True)}]
        actual = mechanism_math.evaluate(program.primary, rows)
        expected = (
            overtime(a, b) + overtime(c, d) if separate else overtime(a + c, b + d)
        )
        require(actual == expected, "voyage excess hours")
        count += 1
    return count


def check_rebates(program, retro):
    count = 0
    for amount, margin in product(
        (1900000, 1999999, 2000000, 2000001, 2080000), range(61)
    ):
        q = amount - 1900000
        rows = [
            program.constants | {"A": Fraction(a), "D": Fraction(margin)}
            for a in (1900000, q)
        ]
        # One independent integer oracle for the entire quarter, including equality.
        eligible = (amount if retro else amount - 2000000) if amount > 2000000 else 0
        require(
            mechanism_math.evaluate(program.primary, rows)
            == amount * margin - 4 * eligible,
            "rebate",
        )
        count += 1
    return count


def run(events=None):
    examples = read(HERE / "programs.json")
    if events:
        require(
            sha256(events.read_bytes()).hexdigest() == EVENTS_SHA, "wrong events.json"
        )
        source = {x["id"]: x for x in read(events)}
        require(
            all(r["event"] == source[r["event"]["id"]] for r in examples),
            "changed event",
        )
    out = {}
    voyages = rebates = 0
    for row in examples:
        k = row["event"]["id"]
        program, pool, out[k] = replay(row)
        if k in ("23a", "23b"):
            voyages += check_voyages(program, k == "23a")
        if k in ("40a", "40b"):
            rebates += check_rebates(program, k == "40a")
            sheet = compiler.Calculate(
                formula_id=pool["formula_id"],
                pool_key="0" * 64,
                complete=True,
                current=[
                    {"id": "base", "A": "1900000", "D": "10"},
                    {"id": "extra", "A": "180000", "D": "10"},
                ],
                baseline=[{"id": "base", "A": "1900000", "D": "10"}],
            )
            result = compiler.compute(report(row["event"]), pool, sheet)
            require(
                result["delta"] == ("-6520000" if k == "40a" else "1480000"),
                "order margin",
            )
            require(
                result["break_even"][0]["exact"] == ("416/9" if k == "40a" else "16/9"),
                "root",
            )
            out[k]["illustration_at_ten"] = result
    require(
        set(out) == {p + s for p in ("01", "11", "23", "40") for s in "ab"},
        "example set",
    )
    return {
        "manual_examples": len(out),
        "live_generations": 0,
        "invalid_variants_rejected": len(out) * 5,
        "voyage_checks": voyages,
        "rebate_checks": rebates,
        "cases": out,
    }


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--events",
        type=Path,
        help="Verify the verbatim subset against the archived events",
    )
    args.add_argument(
        "--save",
        type=Path,
        help="Write a new snapshot without replacing existing results",
    )
    options = args.parse_args()
    results = run(options.events)
    if options.save:
        write(options.save, results)
    else:
        require(results == read(HERE / "results.json"), "snapshot changed")
    print({k: v for k, v in results.items() if k != "cases"})
