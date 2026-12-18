"""Paired, two-reviewer analysis. Recompute the public report without any model calls."""

import json
from collections import Counter
from math import comb
from statistics import median

from .design import ARMS, HERE, JUDGES, WRITERS, read, require
from .review import decisions, forms, review_lock


def sign_test(wins, losses):
    n = wins + losses
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def validate_votes(votes, mapping, books):
    require(set(votes) == set(JUDGES), "wrong judges")
    ratings = {tuple(k): {} for k in mapping.values()}
    for j in JUDGES:
        require(
            [x["id"] for x in votes[j]] == [x["id"] for x in books[j]],
            "missing, duplicate or reordered vote",
        )
        for row, entry in zip(votes[j], books[j], strict=True):
            require(
                set(row) == {"id", "fit", "test", "reason"}
                and isinstance(row["reason"], str)
                and row["reason"].strip(),
                "bad reason",
            )
            require(
                all(type(row[k]) is int and row[k] in (0, 1) for k in ("fit", "test")),
                "scores must be binary",
            )
            require(
                entry["proposal"] or not (row["fit"] or row["test"]),
                "an abstention cannot pass",
            )
            ratings[tuple(mapping[row["id"]])][j] = [row["fit"], row["test"]]
    return ratings


def tally(rows):
    pairs = {}
    for k in sorted({sid[:-1] for sid, _ in rows}):
        pairs[k] = {
            arm: all(rows[k + side, arm]["pass"] for side in "ab") for arm in ARMS
        }
    wins = [k for k, x in pairs.items() if x["switch"] and not x["direct"]]
    losses = [k for k, x in pairs.items() if x["direct"] and not x["switch"]]
    p = sign_test(len(wins), len(losses))
    pair_summary = {
        "n": len(pairs),
        **{a: sum(r[a] for r in pairs.values()) for a in ARMS},
        "switch_only": wins,
        "direct_only": losses,
        "both": [k for k, x in pairs.items() if all(x.values())],
        "neither": [k for k, x in pairs.items() if not any(x.values())],
        "exact_two_sided": p,
        "supports_switch": len(wins) > len(losses) and p < 0.05,
    }
    return pair_summary, pairs


def summarize(rows, arm, inputs):
    items = [r for (_, a), r in rows.items() if a == arm]
    lengths = [r["output_tokens"] for r in items]
    return {
        "n": len(items),
        "fit": sum(r["fit"] for r in items),
        "test": sum(r["test"] for r in items),
        "pass": sum(r["pass"] for r in items),
        "by_judge": {
            j: {
                "fit": sum(r["votes"][j][0] for r in items),
                "test": sum(r["votes"][j][1] for r in items),
                "pass": sum(all(r["votes"][j]) for r in items),
            }
            for j in JUDGES
        },
        "agreement": {
            label: sum(r["votes"]["u"][i] == r["votes"]["v"][i] for r in items)
            for i, label in enumerate(("fit", "test"))
        },
        "agreement_both_scores": sum(r["votes"]["u"] == r["votes"]["v"] for r in items),
        "rejected": dict(Counter(r["rejection"] for r in items if r["rejection"])),
        "input_tokens": sum(
            sum(inputs[w]) for w, (a, _) in WRITERS.items() if a == arm
        ),
        "output_tokens": {
            "sum": sum(lengths),
            "max": max(lengths),
            "median": median(lengths),
        },
    }


def evaluate(votes, *, audit_tokens=False):
    answers = read(HERE / "answers.json")
    lock = read(HERE / "review_lock.json")
    responses = decisions(answers, lock["sizes"], audit_tokens=audit_tokens)
    require(
        lock == review_lock(answers, lock["sizes"], responses),
        "changed decisions or review forms",
    )
    mapping, books = forms(responses)
    ratings = validate_votes(votes, mapping, books)
    rows = {}
    for code, key in mapping.items():
        k = tuple(key)
        data = responses[k]
        fit = all(row[0] for row in ratings[k].values())
        test = all(row[1] for row in ratings[k].values())
        rows[k] = {
            "review": code,
            "votes": ratings[k],
            "fit": fit,
            "test": test,
            "pass": fit and test and not data["rejection"],
            "rejection": data["rejection"],
            "metric": (data["visible"] or {}).get("metric"),
            "output_tokens": data["length"],
        }
    primary, pairs = tally(rows)
    inputs = read(HERE / "design_lock.json")["input_tokens"]
    return {
        "primary": primary,
        "secondary": {a: summarize(rows, a, inputs) for a in ARMS},
        "pairs": pairs,
        "cases": {
            sid: {a: rows[sid, a] for a in ARMS} for sid in sorted({s for s, _ in rows})
        },
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--audit-tokens",
        action="store_true",
        help="Independently recount with o200k_base",
    )
    result = evaluate(
        read(HERE / "ratings.json"), audit_tokens=parser.parse_args().audit_tokens
    )
    require(result == read(HERE / "results.json"), "result mismatch")
    print(
        json.dumps(
            {k: result[k] for k in ("primary", "secondary")},
            ensure_ascii=False,
            indent=2,
        )
    )
