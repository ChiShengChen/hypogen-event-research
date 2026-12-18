"""Replay each arm and calculate paired differences without treating siblings as independent."""

import json
from collections import Counter

from research.hypogen2.p4.design import read, require

from .audit import read_answers, stage_two
from .design import HERE


def sign_flip(differences):
    """Two-sided exact distribution of the change in hits under within-pair arm swaps."""
    dist = Counter({0: 1})
    for delta in differences:
        nxt = Counter()
        for k, n in dist.items():
            nxt[k + delta] += n
            nxt[k - delta] += n
        dist = nxt
    return sum(n for k, n in dist.items() if abs(k) >= abs(sum(differences))) / sum(
        dist.values()
    )


def compare(answers, base):
    rescued = []
    lost = []
    for k, row in answers.items():
        if row["pass"]["adaptive"] != row["pass"][base]:
            (rescued if row["pass"]["adaptive"] else lost).append(k)
    changes = [
        sum((k in rescued) - (k in lost) for k in [f"{p:02}a", f"{p:02}b"])
        for p in range(1, 51)
    ]
    return {"rescued": rescued, "lost": lost, "paired_sign_flip_p": sign_flip(changes)}


def evaluate():
    lock, sheets, order, cases = stage_two()
    require(lock == read(HERE / "review_lock.json"), "review manifest")
    votes = {}
    for name, sheet in sheets.items():
        ballot = read_answers(HERE / f"{name}.json", sheet, ["fit", "test", "reason"])
        for idx, row in zip(order[name], ballot, strict=True):
            require(
                all(type(row[x]) is int and row[x] in (0, 1) for x in ("fit", "test"))
                and row["reason"].strip(),
                "vote",
            )
            votes.setdefault(idx, {})[name[0]] = row
    require(all(set(row) == {"u", "v"} for row in votes.values()), "incomplete panel")
    result = {}
    for k, t in sorted(cases.items()):
        methods = t["methods"]
        arms = set(t["kept"]) | {a for a in methods.values() if a}
        approved = [
            a
            for a in sorted(arms)
            if all(m["fit"] and m["test"] for m in votes[k, a].values())
        ]
        good = [a for a in t["kept"] if a in approved]
        passed = {m: a in approved for m, a in methods.items()}
        passed["covered"] = bool(good)
        result[k] = {
            "pass": passed,
            "methods": methods,
            "kept": t["kept"],
            "uniform": len(good) / len(t["kept"]) if t["kept"] else 0,
            "action": t["log"]["action"],
            "routing": t["log"]["routing"],
            "decision": t["log"]["decision"],
            "votes": {a: votes[k, a] for a in sorted(arms)},
            "structural_gaps": {
                x["id"]: [q["name"] for q in x["checks"] if q["status"] == "gap"]
                for x in t["log"]["audits"]
            },
            "edits": [e for x in t["log"]["audits"] for e in x["edits"]],
            "tokens": [
                t.get(field, 0)
                for field in ("direct_in", "direct_out", "follow_in", "follow_out")
            ],
        }
    metrics = {}
    for m in ("direct", "normalized", "adaptive", "covered"):
        hits = [k for k, r in result.items() if r["pass"][m]]
        metrics[m] = {
            "hits": len(hits),
            "pairs": sum(
                f"{p:02}a" in hits and f"{p:02}b" in hits for p in range(1, 51)
            ),
        }
    metrics["vs_direct"] = compare(result, "direct")
    metrics["vs_normalized"] = compare(result, "normalized")
    n = metrics["covered"]["hits"]
    metrics["conditional"] = metrics["adaptive"]["hits"] / n if n else None
    metrics["uniform"] = sum(t["uniform"] for t in result.values())
    metrics["agreement"] = {
        k: sum(pair["u"][k] == pair["v"][k] for pair in votes.values())
        for k in ["fit", "test"]
    }
    metrics["reviewed"] = len(votes)
    metrics["actions"] = dict(Counter(t["action"] for t in result.values()))
    metrics["calls"] = 100 + sum("follow" in t for t in cases.values())
    metrics["visible_tokens"] = dict(
        zip(
            ["direct_in", "direct_out", "follow_in", "follow_out"],
            [sum(x) for x in zip(*(t["tokens"] for t in result.values()), strict=True)],
            strict=True,
        )
    )
    counts = metrics["visible_tokens"]
    metrics["token_ratio"] = sum(counts.values()) / (
        counts["direct_in"] + counts["direct_out"]
    )
    metrics["thresholds"] = {
        "hits": metrics["adaptive"]["hits"] >= 75,
        "coverage": n >= 90,
        "conditional": (metrics["conditional"] or 0) >= 0.85,
        "tokens": metrics["token_ratio"] <= 2,
    }
    return {"summary": metrics, "cases": result}


if __name__ == "__main__":
    result = evaluate()
    require(result == read(HERE / "results.json"), "result changed")
    print(json.dumps(result["summary"], indent=2))
