"""Replay the sealed P2 study. No model calls, writes, or external dependencies."""

import json
from collections import Counter
from fractions import Fraction
from math import comb
from random import Random
from statistics import mean

from .blind import forms, outputs, require, validate_votes
from .design import (
    ARMS,
    CODES,
    HERE,
    airlines,
    assignments,
    bridge,
    h,
    packets,
    public_cases,
    read,
)

PAIRS = (("full", "links"), ("links", "off"), ("full", "off"))


def outcomes(cases):
    # Called only after the study, input packets, decisions and both ballots validate.
    result = {}
    for row in read(HERE / "scenarios.json"):
        values = row["values"]
        require(
            set(values) == set(CODES) and all(type(x) is int for x in values.values()),
            "bad simulated filing",
        )
        require(
            set(row["missing"]) <= set(CODES) and len(row["missing"]) <= 2,
            "bad suppression",
        )
        result[row["id"]] = (values, row["missing"])
    current = airlines("inputs", 2025)
    future = airlines("outcomes", 2025)
    for sid, case in cases.items():
        if sid.startswith("A"):
            name = case["issuer"]
            final = future[name]
            require(
                final["source"]["reported"] > case["date"], "outcome already available"
            )
            result[sid] = (bridge(current[name]["q2_prior"], final["actual"]), [])
    require(set(result) == set(cases), "outcome panel changed")
    return result


def credit(code, values, missing, *, sign=None):
    total = sum(abs(x) for x in values.values())
    require(total > 0, "all-zero case")
    available = code not in missing
    x = values[code]
    size = abs(x)
    earned = available and 4 * size >= total
    data = {
        "hit": int(earned),
        "available": int(available),
        "largest": int(available and size == max(map(abs, values.values()))),
        "share": float(Fraction(size, total)) if available else 0.0,
        "at20": int(available and 5 * size >= total),
        "at30": int(available and 10 * size >= 3 * total),
        "ignoring_missing": int(4 * size >= total),
    }
    if sign is not None:
        data["signed_hit"] = int(earned and (x > 0) == (sign == "+"))
    return data


def matched(diffs):
    """Exact paired sign test on discordances, percentile bootstrap over cases."""
    win, loss = diffs.count(1), diffs.count(-1)
    n = len(diffs)
    discord = win + loss
    p = min(
        1, 2 * sum(comb(discord, i) for i in range(min(win, loss) + 1)) / (2**discord)
    )
    rng = Random(20261218)
    draws = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(10000))
    return {
        "win": win,
        "tie": n - discord,
        "loss": loss,
        "delta": round(mean(diffs), 6),
        "exact_p": round(p, 6),
        "ci95": [round(draws[i], 6) for i in (249, 9749)],
    }


def average(seq):
    return round(mean(seq), 6)


def count(data, keys):
    return {m: sum(d[m] for d in data) for m in keys}


def summarize(rows):
    pairs = {}
    by_arm = {}
    for arm in ARMS:
        group = [r["actions"][arm] for r in rows]
        by_arm[arm] = {
            **count(
                group,
                (
                    "hit",
                    "available",
                    "largest",
                    "at20",
                    "at30",
                    "ignoring_missing",
                    "signed_hit",
                ),
            ),
            "share": average(g["share"] for g in group),
            "blind": average(g["vote"] for g in group),
            "pick_counts": dict(
                sorted(Counter(g["pick"] for g in group).items())
            ),
            "tokens": {
                k: average(g["tokens"][k] for g in group) for k in ("in", "out")
            },
        }
    for a, b in PAIRS:
        pairs[a + "_vs_" + b] = {
            **matched([r["actions"][a]["hit"] - r["actions"][b]["hit"] for r in rows]),
            "changed": [
                r["id"]
                for r in rows
                if r["actions"][a]["pick"] != r["actions"][b]["pick"]
            ],
        }
    fixed = {c: sum(r["potential"][c]["hit"] for r in rows) for c in CODES}
    agreement = sum(set(r["review"]["j1"]) == set(r["review"]["j2"]) for r in rows)
    return {
        "n": len(rows),
        "arm": by_arm,
        "paired": pairs,
        "same_best_set": agreement,
        "controls": {
            "fixed": fixed,
            "uniform_expected_count": round(sum(fixed.values()) / len(CODES), 6),
            "repeat_previous": sum(r["potential"][r["previous"]]["hit"] for r in rows),
            "oracle_available": sum(
                any(v["hit"] for v in r["potential"].values()) for r in rows
            ),
            "oracle_complete": sum(
                any(v["ignoring_missing"] for v in r["potential"].values())
                for r in rows
            ),
        },
    }


def score(*, audit_tokens=False):
    archived = read(HERE / "decisions.json")
    votes = read(HERE / "votes.json")
    require(
        h(archived) == votes["decisions_digest"], "reviewed decision archive changed"
    )
    batches = packets()
    answers = archived["answers"]
    chosen = outputs(batches, answers)
    ballots = forms(batches, answers)
    require(
        archived["ballots"] == {j: h(rows) for j, rows in ballots.items()},
        "review packet changed",
    )
    verdicts = validate_votes(ballots, votes["votes"])
    if audit_tokens:
        from .blind import tokens

        require(
            tokens(batches, answers) == archived["visible_tokens"],
            "token counts changed",
        )
    schedule = assignments()
    used = {}
    for w, records in answers.items():
        for i, record in enumerate(records):
            sid = record["id"]
            tok = {k: v[i] for k, v in archived["visible_tokens"][w].items()}
            require(0 < tok["in"] <= 400 and 0 < tok["out"] <= 200, "token cap")
            used[sid, schedule[sid][w]] = (w, tok)
    observations = public_cases()
    truth = outcomes(observations)
    cases = []
    for sid, info in sorted(observations.items()):
        values, missing = truth[sid]
        actions = {}
        for arm in ARMS:
            a = chosen[sid][arm]
            code = a["pick"]
            writer, tok = used[sid, arm]
            vote = mean(
                Fraction(int(arm in best), len(best)) for best in verdicts[sid].values()
            )
            actions[arm] = {
                "writer": writer,
                "pick": code,
                "sign": a["sign"],
                "tokens": tok,
                "vote": float(vote),
                "observed": None if code in missing else round(float(values[code]), 6),
                **credit(code, values, missing, sign=a["sign"]),
            }
        potential = {k: credit(k, values, missing) for k in CODES}
        cases.append(
            {
                "id": sid,
                "issuer": info["issuer"],
                "previous": info["prior"],
                "actions": actions,
                "review": verdicts[sid],
                "potential": potential,
                "missing": missing,
                "actual": {k: round(float(values[k]), 6) for k in CODES},
            }
        )
    return {
        "votes_sha256": h(votes),
        "panels": {
            s: summarize([r for r in cases if r["id"].startswith(s)])
            for s in ("S", "A")
        },
        "cases": cases,
    }


if __name__ == "__main__":
    import sys

    result = score(audit_tokens="--audit-tokens" in sys.argv)
    require(result == read(HERE / "results.json"), "published results do not match")
    print(json.dumps(result["panels"], ensure_ascii=False, indent=2))
