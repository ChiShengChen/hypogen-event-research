"""Post hoc error decomposition. Do not change submissions or the locked score."""

from collections import Counter

from research.hypogen2.compiler.replay import report
from research.hypogen2.compiler_blind.isolated import design, score
from research.hypogen2.compiler_blind.isolated.design import HERE, read, require, write
from research_app import mechanism_compiler as mc
from research_app.earnings import EarningsError


def hours(unit):
    """A lexical alias only. Do not convert scales or assume that 分 means minutes."""
    return "/".join("小時" if x == "時" else x for x in unit.split("/"))


def aliases(fields):
    return {k: [name, hours(unit)] for k, (name, unit) in fields.items()}


def run():
    records = design.build(read(HERE / "cases.json"))
    answers = design.answers(records, read(HERE / "responses.json"), "generate")
    first = read(HERE / "first_results.json")["cases"]
    now = read(HERE / "results.json")["cases"]
    rows = {}
    changed = []
    veto = Counter()
    for q, r in sorted(records.items()):
        answer = answers[q]
        original = answer["proposal"]
        view = r["view"]
        p = mc.Program.model_validate(original)
        try:
            mc._compile(report(view), p, calendar=False)
        except EarningsError as error:
            require(
                str(error) == first[q]["generation"]["issue"], "wrong original veto"
            )
        else:
            raise ValueError("unreproduced original veto")
        pool = score.submit(view, answer)
        spec = pool["compiler"]
        require(
            spec["program"] == original
            and first[q]["votes"] == now[q]["votes"]
            and first[q]["rank"] == now[q]["rank"],
            "draft or judgment changed",
        )
        require(len(spec["period_evidence"]) == 2, "calendar evidence missing")
        ref = r | {"fields": aliases(r["fields"])}
        diagnostic = score.check(
            answer, ref, score.truth(r), now[q]["generation"]["within_budget"]
        )
        if diagnostic["hit"] and not now[q]["generation"]["hit"]:
            changed.append(q)
        rows[q] = {
            "anchors": spec["period_evidence"],
            "verbatim_unit_hit": now[q]["generation"]["hit"],
            "equal_after_hour_alias": diagnostic["equal"],
            "alias_hit": diagnostic["hit"],
        }
        # Every original question in this draw targets Q3. None license these additions.
        for name, edit in (
            ("short_period", {"window": p.window.replace("9月30日", "9月29日")}),
            (
                "wrong_year",
                {
                    "baseline": p.baseline.replace("2025年", "2018年").replace(
                        "2026年", "2018年"
                    )
                },
            ),
            ("import_price", {"upper_reason": p.upper_reason + "，另加30元"}),
            ("import_count", {"assumption": p.assumption + "，僅限7件"}),
            ("import_duration", {"window": p.window + "，另延長30日"}),
        ):
            require(
                any(original[k] != v for k, v in edit.items()), "empty intervention"
            )
            require(
                not score.submit(view, {"proposal": original | edit, "gap": ""})[
                    "ready"
                ],
                "accepted " + name,
            )
            veto[name] += 1
    return {
        "calendar_recovered": len(rows),
        "hours_only": changed,
        "alias_hits": sum(row["alias_hit"] for row in rows.values()),
        "ledger_matches": sum(row["equal_after_hour_alias"] for row in rows.values()),
        "invalid_variants_blocked": dict(veto),
        "details": rows,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=str)
    args = parser.parse_args()
    result = run()
    if args.save:
        write(args.save, result)
    else:
        require(result == read(HERE / "audit.json"), "diagnosis drift")
    print({k: v for k, v in result.items() if k != "details"})
