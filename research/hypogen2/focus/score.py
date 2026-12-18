"""Verify both ballots and reproduce the predeclared paired first-pass comparison."""

import json
from collections import Counter

from research.hypogen2.adaptive.audit import read_answers
from research.hypogen2.adaptive.score import sign_flip
from research.hypogen2.p4.design import digest, read, require, write

from .audit import stage
from .design import HERE, PROMPTS


def load_votes(sheets, order):
    votes = {}
    hashes = {}
    for name, sheet in sheets.items():
        answers = read_answers(HERE / f"{name}.json", sheet, ("fit", "test", "reason"))
        hashes[name] = digest(answers)
        for idx, vote in zip(order[name], answers, strict=True):
            require(
                all(type(vote[x]) is int and vote[x] in (0, 1) for x in ("fit", "test"))
                and isinstance(vote["reason"], str)
                and vote["reason"].strip(),
                "vote",
            )
            panel = name[0]
            require(panel not in votes.setdefault(idx, {}), "duplicate vote")
            votes[idx][panel] = dict(vote, reviewer=name)
    require(all(set(row) == {"u", "v"} for row in votes.values()), "missing panel")
    return votes, hashes


def summarize(cases):
    totals = {}
    by_source = {"01–17": (1, 17), "18–34": (18, 34), "35–50": (35, 50)}
    for arm in PROMPTS:
        rows = [case[arm] for case in cases.values()]
        info = {
            key: sum(r[key] for r in rows)
            for key in ("raw_valid", "valid", "fit", "test", "hit", "input", "output")
        }
        info["visible"] = info["input"] + info["output"]
        info["complete_pairs"] = sum(
            all(cases[f"{i:02}{s}"][arm]["hit"] for s in "ab") for i in range(1, 51)
        )
        info["by_source"] = {
            name: sum(
                case[arm]["hit"] for k, case in cases.items() if lo <= int(k[:2]) <= hi
            )
            for name, (lo, hi) in by_source.items()
        }
        info["agreement"] = {
            key: sum(
                r["votes"]["u"][key] == r["votes"]["v"][key] for r in rows if r["valid"]
            )
            for key in ("fit", "test")
        }
        info["single_reviewer"] = {
            panel: sum(
                r["votes"][panel]["fit"] * r["votes"][panel]["test"]
                for r in rows
                if r["valid"]
            )
            for panel in ("u", "v")
        }
        info["failures"] = dict(Counter(r["failure"] for r in rows if not r["valid"]))
        totals[arm] = info
    gained, lost = [], []
    for k, r in cases.items():
        if r["direct"]["hit"] != r["focus"]["hit"]:
            (gained if r["focus"]["hit"] else lost).append(k)
    changes = [
        sum((k in gained) - (k in lost) for k in (f"{i:02}a", f"{i:02}b"))
        for i in range(1, 51)
    ]
    direct, focus = totals["direct"], totals["focus"]
    require(sum(changes) == focus["hit"] - direct["hit"], "delta")
    comparison = {
        "change": sum(changes),
        "paired_sign_flip_p": sign_flip(changes),
        "pair_changes": changes,
        "gained": gained,
        "lost": lost,
        "overlap": direct["hit"] - len(lost),
        "union": direct["hit"] + len(gained),
        "visible_ratio": focus["visible"] / direct["visible"],
        "focus_targets": {
            "hits": focus["hit"] >= 75,
            "coverage": focus["hit"] >= 90,
            "budget": focus["visible"] <= 2 * direct["visible"],
        },
    }
    return {"arms": totals, "comparison": comparison}


def evaluate():
    record, sheets, order, cases = stage()
    require(record == read(HERE / "review_lock.json"), "changed review assignments")
    votes, hashes = load_votes(sheets, order)
    for k, case in cases.items():
        for arm, r in case.items():
            r["votes"] = votes.get((k, arm), {})
            require(bool(r["votes"]) == r["valid"], "unexpected review")
            for field in ("fit", "test"):
                r[field] = r["valid"] and all(v[field] for v in r["votes"].values())
            r["hit"] = r["fit"] and r["test"]
    return {**summarize(cases), "ballots": hashes, "cases": cases}


if __name__ == "__main__":
    result = evaluate()
    output = HERE / "results.json"
    if output.exists():
        require(read(output) == result, "results mismatch")
    else:
        write(output, result)
    print(
        json.dumps(
            {k: result[k] for k in ("arms", "comparison")}, ensure_ascii=False, indent=2
        )
    )
