"""Score sealed submissions only. Keep an independent ledger for each random draw."""

from collections import Counter
from functools import cache
from hashlib import sha256
from pathlib import Path
from statistics import mean

from research.hypogen2.rebuild import score as hidden

from . import trial
from .trial import DRAWS, HERE, d, old

ARMS = ("old", "free", "designed", *(f"random{i}" for i in range(DRAWS)))


def mark(rows, formulas):
    flags = [rows(f) for f in formulas]
    d.require(len(flags) <= 2 and all(x["fit"] for x in flags), "incompatible proposal")
    return [x["hit"] for x in flags]


def evaluate(items, raw, prior=None):
    scored = {}
    for tag, c in items:
        t = d.original.Trial(c, tag)
        grid = hidden.bills(tag, t)
        winners = scored[tag] = {}
        for w, k in enumerate(t.ids):
            r = raw[tag]["worlds"][k]
            trace = r["trace"]
            if prior is not None:
                baseline = prior[tag][k]["recovery"]
                d.require(
                    (
                        baseline["trace"],
                        baseline["answers"]["combined"],
                        baseline["state"],
                    )
                    == (trace, r["old"], r["state"]),
                    "#185 changed",
                )
            test = cache(hidden.compare(t, w, trace, grid))
            flags = {a: mark(test, r[a]) for a in ("old", "free")}
            choices = r["follow"]
            if choices:
                d.require(len(choices) == 1 + DRAWS, "random controls")
                for arm, step in zip(ARMS[2:], choices, strict=True):
                    d.require(
                        len(step["rows"]) == len(choices[0]["rows"]) <= 3,
                        "unequal cost",
                    )
                    d.require(
                        step["amount"] == d.answer(t.trees[k], step),
                        "counterfactual drift",
                    )
                    check = hidden.compare(t, w, [*trace, step], grid)
                    flags[arm] = mark(check, step["proposals"])
            else:
                flags.update({a: flags["free"] for a in ARMS[2:]})
            winners[k] = {
                "state": r["state"],
                "first_rows": r["rows"],
                "questions": r["questions"],
                "expanded": r.get("expanded", False),
                "paired": "signal" in r,
                "in_panel": any(test(f)["hit"] for f in r.get("panel", [])),
                "extra": len(choices[0]["rows"]) if choices else 0,
                "rejected": [x["verdict"] == "contradicted" for x in choices],
                "hits": flags,
            }
    return scored


def first(r, a):
    return int(any(r["hits"][a][:1]))


def stats(records, raw):
    rows = [r for group in records.values() for r in group.values()]
    bad = [r for r in rows if r["state"] == "wrong"]

    def count(group, arm):
        return {
            "first": sum(first(r, arm) for r in group),
            "two": sum(any(r["hits"][arm]) for r in group),
        }

    def totals(group):
        arms = {a: count(group, a) for a in ARMS}
        return {
            **{k: arms[k] for k in ARMS[:3]},
            "random_average": {
                k: mean(arms[a][k] for a in ARMS[3:]) for k in ("first", "two")
            },
            "random_runs": [arms[a]["first"] for a in ARMS[3:]],
        }

    controls = {}
    for mode in ("full", "retained"):
        c = [x for case in raw.values() for x in case[mode]]
        controls[mode] = {
            "state": dict(Counter(x["state"] for x in c)),
            "n": len(c),
            "joint": sum("cost" in x for x in c),
            "expanded": sum(x.get("searched", False) for x in c),
            "queries": sum(bool(x.get("cost")) for x in c),
            "extra_rows": sum(x.get("cost", 0) for x in c),
        }
    pairs = [
        sum(
            first(r, "designed") - mean(first(r, a) for a in ARMS[3:])
            for r in g.values()
        )
        for g in records.values()
    ]
    return {
        "n": len(rows),
        "state": dict(Counter(r["state"] for r in rows)),
        "overall": totals(rows),
        "original_questions": sum(x["questions"] for x in rows),
        "original_rows": sum(x["first_rows"] for x in rows),
        "wrong_singletons": {
            "n": len(bad),
            "identical_evidence_pairs": sum(x["paired"] for x in bad),
            "expanded": sum(x["expanded"] for x in bad),
            "in_panel": sum(x["in_panel"] for x in bad),
            "queries": sum(x["extra"] > 0 for x in bad),
            "extra_rows": sum(x["extra"] for x in bad),
            "rejected": sum(any(x["rejected"][:1]) for x in bad),
            "random_rejected": sum(sum(x["rejected"][1:]) for x in bad) / DRAWS,
            **totals(bad),
        },
        "controls": controls,
        "paired_vs_random": hidden.paired_effect(pairs),
    }


def review(raw, answers):
    books, correct, index, sides, lock = trial.packets(raw)
    d.require(lock == d.read(HERE / "lock.json"), "unsealed inputs")
    d.require(
        answers.keys() == books.keys()
        and all(answers[r].keys() == b.keys() for r, b in books.items()),
        "incomplete responses",
    )
    submitted = answers["sum1"] | answers["sum2"]
    for k, values in submitted.items():
        d.require(
            len(values) == len(correct[k])
            and all(isinstance(v, str) and v.isdigit() for v in values),
            "amounts",
        )
    votes = {}
    for role, order in index.items():
        for label, uid in order.items():
            a, b, why = answers[role][label]
            d.require(
                all(type(x) is int and x in (0, 1) for x in (a, b)) and why.strip(),
                "review",
            )
            votes.setdefault(uid, []).append(bool(a and b))
    return {
        "bills": sum(map(len, correct.values())),
        "differences": {
            k: [v, submitted[k]] for k, v in correct.items() if v != submitted[k]
        },
        "unique_questions": len(votes) - 2,
        "agreed": sum(
            a == b for k, (a, b) in votes.items() if not k.startswith("control")
        ),
        "approved": {
            a: sum(all(votes[u]) for k, u in sides.items() if k.endswith("/" + a))
            for a in ("designed", "random")
        },
        "control_approvals": [sum(votes[f"control{i}"]) for i in (1, 2)],
    }


def summarize(dev, fresh):
    prior = d.read(old.HERE / "traces.json")
    source = trial.method.__file__
    result = {"engine_sha256": sha256(Path(source).read_bytes()).hexdigest()}
    traces = {}
    for group, items, raw, baseline in (
        ("development", old.inputs(), dev, prior),
        ("new", trial.inputs(), fresh, None),
    ):
        records = evaluate(items, raw, baseline)
        result[group] = stats(records, raw)
        # Keep all arm scores and enough information to inspect every prior wrong singleton.
        traces[group] = {
            q: {
                k: r
                | ({"submission": raw[q]["worlds"][k]} if r["state"] == "wrong" else {})
                for k, r in g.items()
            }
            for q, g in records.items()
        }
    result["review"] = review(fresh, d.read(HERE / "answers.json"))
    return result, traces


if __name__ == "__main__":
    result, traces = summarize(trial.run(old.inputs()), trial.run(trial.inputs()))
    d.require(result == d.read(HERE / "results.json"), "score drift")
    d.require(traces == d.read(HERE / "traces.json"), "submission drift")
    print("Verified development, held-out notices, all controls and blind review.")
