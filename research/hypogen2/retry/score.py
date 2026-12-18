"""Compare only the matched retry arms. An unchanged accepted draft shares one ballot."""

import json
from collections import Counter

from research.hypogen2.adaptive.audit import read_answers
from research.hypogen2.adaptive.score import sign_flip
from research.hypogen2.p4.design import compact, digest, read, require, write

from .audit import stage
from .design import FIRST, HERE, IDS

METHODS = ("original", "shared", "retry", "economic", "deployed")


def ballots(sheets, order):
    votes = {}
    hashes = {}
    for name, sheet in sheets.items():
        rows = read_answers(HERE / f"{name}.json", sheet, ("fit", "test", "reason"))
        hashes[name] = digest(rows)
        for idx, row in zip(order[name], rows, strict=True):
            require(
                all(type(row[f]) is int and row[f] in (0, 1) for f in ("fit", "test"))
                and isinstance(row["reason"], str)
                and row["reason"].strip(),
                "invalid vote",
            )
            panel = name[0]
            require(panel not in votes.setdefault(idx, {}), "duplicate review")
            votes[idx][panel] = dict(row, sheet=name)
    require(all(set(v) == {"u", "v"} for v in votes.values()), "incomplete review")
    return votes, hashes


def policy(rows, method):
    """Only an invalid draft allows spending another call. A null decision means no card."""
    require(method in METHODS, "method")
    rule = "initial" if method in ("original", "deployed") else "status"
    state = rows[FIRST][rule]
    attempts = [FIRST]
    if state == "invalid" and method in ("retry", "economic", "deployed"):
        attempts.append("direct" if method == "retry" else "focus")
        state = rows[attempts[-1]]["status"]
    selected = attempts[-1] if state == "accepted" else None
    return {
        "selected": selected,
        "calls": len(attempts),
        **{n: sum(rows[a][n] for a in attempts) for n in ("input", "output")},
        **{f: bool(selected and rows[selected][f]) for f in ("fit", "test", "hit")},
    }


def tally(cases):
    scores = {}
    for method in METHODS:
        seq = {k: c["outcomes"][method] for k, c in cases.items()}
        info = {
            f: sum(r[f] for r in seq.values())
            for f in ("calls", "input", "output", "fit", "test", "hit")
        }
        info["visible"] = info["input"] + info["output"]
        info["valid"] = sum(r["selected"] is not None for r in seq.values())
        info["complete_pairs"] = sum(
            all(seq[f"{i:02}{side}"]["hit"] for side in "ab") for i in range(1, 61)
        )
        info["sources"] = [
            sum(r["hit"] for k, r in seq.items() if (int(k[:2]) - 1) // 10 == i)
            for i in range(6)
        ]
        info["hits_per_10k"] = 10000 * info["hit"] / info["visible"]
        scores[method] = info
    return scores


def compare(cases):
    require(sorted(cases) == IDS, "denominator")
    scores = tally(cases)
    eligible = []
    changes = {}
    both = neither = 0
    raw_gain = []
    raw_loss = []
    for k, case in cases.items():
        out = case["outcomes"]
        a, b = out["retry"], out["economic"]
        require(
            (a["calls"], a["input"]) == (b["calls"], b["input"]), "unequal opportunity"
        )
        if a["calls"] == 2:
            eligible.append(k)
            require(not out["shared"]["selected"], "overwrote draft")
            both += int(a["hit"] and b["hit"])
            neither += int(not a["hit"] and not b["hit"])
        else:
            require(a == b == out["shared"], "split shared answer")
        changes[k] = int(b["hit"]) - int(a["hit"])
        if out["deployed"]["hit"] != b["hit"]:
            (raw_gain if b["hit"] else raw_loss).append(k)
    pairs = [changes[f"{i:02}a"] + changes[f"{i:02}b"] for i in range(1, 61)]
    nonzero = sum(x != 0 for x in pairs)
    union = scores["retry"]["hit"] + sum(d > 0 for d in changes.values())
    require(
        sum(pairs) == scores["economic"]["hit"] - scores["retry"]["hit"], "wrong effect"
    )
    comparison = {
        "triggered": eligible,
        "retry_only": [k for k, v in changes.items() if v < 0],
        "economic_only": [k for k, v in changes.items() if v > 0],
        "both_retries_hit": both,
        "both_retries_miss": neither,
        "change": sum(pairs),
        "pair_changes": pairs,
        "informative_pairs": nonzero,
        "exact_two_sided_p": sign_flip(pairs) if eligible else None,
        "minimum_two_sided_p": 2 ** (1 - nonzero) if nonzero else None,
        "union": union,
        "remaining_common_misses": len(IDS) - union,
        "shared_valid_but_missed": scores["shared"]["valid"] - scores["shared"]["hit"],
        "direct_quarter_vs_deployed": {"gains": raw_gain, "losses": raw_loss},
    }
    counts = {}
    for arm in (FIRST, "direct", "focus"):
        rows = [c["drafts"][arm] for c in cases.values() if arm in c["drafts"]]
        valid = [r for r in rows if r["status"] == "accepted"]
        counts[arm] = {
            "statuses": dict(Counter(r["status"] for r in rows)),
            "before": dict(Counter(r["initial"] for r in rows)),
            "votes": len(valid) * 2,
            "agreement": {
                f: sum(r["votes"]["u"][f] == r["votes"]["v"][f] for r in valid)
                for f in ("fit", "test")
            },
            "hit": sum(r["hit"] for r in valid),
        }
    return {"methods": scores, "comparison": comparison, "generation": counts}


def evaluate():
    lock, sheets, order, cases = stage()
    require(lock == read(HERE / "review_lock.json"), "review lock")
    votes, hashes = ballots(sheets, order)
    ledger = {}
    for k in IDS:
        rows = cases[k]["rows"]
        for arm, row in rows.items():
            pair = votes.pop((k, arm), {})
            require(
                bool(pair) == bool(row.pop("view")) == (row["status"] == "accepted"),
                "unreviewed",
            )
            row.pop("answer")
            row["votes"] = pair
            for f in ("fit", "test"):
                row[f] = bool(pair) and all(v[f] for v in pair.values())
            row["hit"] = row["fit"] and row["test"]
        ledger[k] = {"drafts": rows, "outcomes": {m: policy(rows, m) for m in METHODS}}
    require(not votes, "unmatched reviews")
    return {**compare(ledger), "ballots": hashes, "cases": ledger}


def verify_or_write(result):
    summary = {key: value for key, value in result.items() if key != "cases"}
    path = HERE / "results.json"
    ledger = HERE / "cases.jsonl"
    lines = "".join(
        compact({"id": k, **case}) + "\n" for k, case in result["cases"].items()
    )
    if not path.exists() and not ledger.exists():
        write(path, summary)
        with ledger.open("x", encoding="utf8") as output:
            output.write(lines)
    require(
        read(path) == summary and ledger.read_text(encoding="utf8") == lines,
        "result drift",
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(verify_or_write(evaluate()), ensure_ascii=False, indent=2))
