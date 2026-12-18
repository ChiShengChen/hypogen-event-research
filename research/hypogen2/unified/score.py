"""Replay archived proposals and votes through the actual product. Never fill absent choices."""

import json
from collections import Counter

from research.hypogen2.p4.design import compact, read, require, tokens
from research_app import unified_pool as pool

from .audit import JUDGES, SELECTORS, generation, rows
from .study import HERE, LIMITS, packets


def play(t, ballot):
    calls = []

    class Replay:
        def _generate(self, schema, prompt, data):
            calls.append(prompt)
            if schema == pool.Choice:
                require(
                    prompt == pool.COMPARE and data == t["form"] and ballot is not None,
                    "different ballot",
                )
                return ballot
            route = next(arm for arm, code in pool.ROUTES.items() if code == prompt)
            require(
                data == {k: v for k, v in t["form"].items() if k != "options"},
                "private context",
            )
            return t["answers"][route]

    result = pool.generate(t["report"], Replay(), pool.Generate(max_calls=4))
    require(
        len(calls) == 3 + int(ballot is not None)
        and result["candidates"] == t["cards"],
        "replay mismatch",
    )
    return next(
        (
            c["route"]
            for c in result["candidates"]
            if c["id"] == result["suggestion"]["id"]
        ),
        None,
    )


def score():
    lock, sheets, trials, order = generation()
    require(lock == read(HERE / "review_lock.json"), "generation or ballots changed")
    votes = {}
    for judge in JUDGES:
        raw = rows(
            HERE / f"{judge}.json",
            [x["id"] for x in sheets[judge]],
            ["fit", "test", "reason"],
        )
        for idx, r in zip(order[judge], raw, strict=True):
            require(
                all(type(r[k]) is int and r[k] in (0, 1) for k in ["fit", "test"])
                and r["reason"].strip(),
                "vote",
            )
            votes.setdefault(idx, {})[judge] = r
    aliases, _ = packets()
    lookup = {v: k for k, v in aliases.items()}
    count = tokens()
    picks = {}
    sizes = []
    for name in SELECTORS:
        for r in rows(
            HERE / f"{name}.json", [x["id"] for x in sheets[name]], ["pick", "reason"]
        ):
            sizes.append(count(compact(r)))
            picks[lookup[r.pop("id")]] = r
    require(max(sizes, default=0) <= LIMITS["choose_output"], "choice length")
    cases = {}
    for k, t in trials.items():
        picked = play(t, picks.get(k))
        raw = [
            a
            for a in pool.ROUTES
            if all(r["fit"] and r["test"] for r in votes[k, a].values())
        ]
        ok = [a for a in raw if pool.collect(t["report"], [(a, t["answers"][a])])[0]]
        eligible = [c["route"] for c in t["cards"]]
        passed = [a for a in eligible if a in ok]
        cases[k] = {
            "kept": eligible,
            "raw": raw,
            "passed": passed,
            "picked": picked,
            "success": {
                **{a: a in ok for a in pool.ROUTES},
                "covered": bool(passed),
                "chosen": picked in passed,
            },
            "uniform": len(passed) / len(eligible) if len(eligible) >= 2 else 0,
        }
    totals = {}
    for a in [*pool.ROUTES, "covered", "chosen"]:
        hits = [k for k, t in cases.items() if t["success"][a]]
        totals[a] = {
            "hits": len(hits),
            "pairs": sum(
                f"{i:02}a" in hits and f"{i:02}b" in hits for i in range(1, 9)
            ),
        }
    totals["comparison"] = dict(
        Counter(
            "both"
            if x["chosen"] and x["switch"]
            else "chosen_only"
            if x["chosen"]
            else "switch_only"
            if x["switch"]
            else "neither"
            for x in (c["success"] for c in cases.values())
        )
    )
    totals["uniform_expected_hits"] = sum(c["uniform"] for c in cases.values())
    totals["raw_covered"] = sum(bool(c["raw"]) for c in cases.values())
    totals["raw_passed"] = sum(len(c["raw"]) for c in cases.values())
    totals["retained_passed"] = sum(len(c["passed"]) for c in cases.values())
    totals["decisions"] = sum(c["picked"] is not None for c in cases.values())
    totals["dual_agreement"] = {
        f: sum(v["u"][f] == v["v"][f] for v in votes.values()) for f in ["fit", "test"]
    }
    design = read(HERE / "design_lock.json")
    lengths = {
        a: sum(
            sum(design["inputs"][w]) + sum(lock["outputs"][w])
            for w, (route, _) in design["writers"].items()
            if route == a
        )
        for a in pool.ROUTES
    }
    lengths["chooser"] = sum(sizes) + sum(map(sum, lock["selector_inputs"].values()))
    lengths["all"] = sum(lengths.values())
    return {
        "summary": totals,
        "visible_tokens": lengths,
        "cases": cases,
        "votes": {k: {a: votes[k, a] for a in pool.ROUTES} for k in trials},
    }


def diagnose(result):
    """Post-hoc decomposition. Keep the preregistered score and denominators intact."""
    groups = {
        k: []
        for k in (
            "no_good_proposal",
            "filtered_all_good",
            "too_few",
            "all_pass",
            "mixed_hit",
            "mixed_miss",
        )
    }
    for case, row in result["cases"].items():
        if not row["raw"]:
            category = "no_good_proposal"
        elif not row["passed"]:
            category = "filtered_all_good"
        elif len(row["kept"]) < 2:
            category = "too_few"
        elif len(row["passed"]) == len(row["kept"]):
            category = "all_pass"
        elif row["success"]["chosen"]:
            category = "mixed_hit"
        else:
            category = "mixed_miss"
        groups[category].append(case)
    mixed = groups["mixed_hit"] + groups["mixed_miss"]
    return {
        "groups": groups,
        "mixed_uniform_expected_hits": sum(
            result["cases"][k]["uniform"] for k in mixed
        ),
    }


if __name__ == "__main__":
    result = score()
    require(result == read(HERE / "results.json"), "result mismatch")
    print(
        json.dumps(
            {"summary": result["summary"], "post_hoc": diagnose(result)}, indent=2
        )
    )
