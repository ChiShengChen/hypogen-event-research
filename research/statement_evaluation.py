"""Audit V12 raw generation, unblind the complete sets and score later statements.

Run from the repo root: python -m research.statement_evaluation --root output
The two replay calls allow zero new requests. A missing response prevents an incomplete summary.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

from research import economic_eval as ev, statement_generation as gen, statement_paths as paths
from research import statement_study as study, statement_pairs as pairs
from research.counterfactual_run import write_once


def archive_counts(archive=ev.STUDY_72):
    """Count first response slots, before shortlist or any retry. No quality claim."""
    result = []
    with ZipFile(archive) as z:
        for row in json.loads(z.read("inputs/events.json")):
            for model in ("Astra", "Terra", "Sol", "Luna"):
                key = f"records/{row['id']}-{model}-H-0.json"
                raw = json.loads(z.read(key))["result"]["stance_cases"]
                counts = {g["stance"]: len(g["cases"]) for g in raw}
                if len(raw) != 4 or set(counts) != set(gen.STANCES):
                    raise ValueError(key)
                result.append({"event": row["id"], "model": model, **counts})
    return result


def read(path):
    return json.loads(path.read_text())


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def actuals(cases):
    rows = {r["case"]: r for name in study.FILES for r in study.rows(name)}
    if set(rows) != {c.id for c in cases}:
        raise ValueError("event set mismatch")
    for c in cases:
        r = rows[c.id]
        yield paths.Actual(
            id=c.id,
            issuer=c.issuer,
            target=c.target,
            period_end=r["far_end"],
            reported=r["actual_date"],
            source=r["actual_source"],
            **{k: r[k] or None for k in ("revenue_m", "gross_profit_m", "op_income_m", "eps")},
        )


def block_ci(records, metric, seed, draws=10000):
    """Resample issuers with replacement and retain every event in each drawn cluster."""
    blocks = defaultdict(list)
    for row in records:
        blocks[row["issuer"]].append(row[metric])
    units = [(sum(b), len(b)) for b in blocks.values()]
    rng = random.Random(seed)
    dist = []
    for _ in range(draws):
        sample = rng.choices(units, k=len(units))
        dist.append(sum(x for x, _ in sample) / sum(n for _, n in sample))
    dist.sort()
    return [dist[int(draws * 0.025)], dist[int(draws * 0.975)]]


def unblind(order, ballots, arm):
    """Positions reverse on the second ballot, including the two sets of path-level ratings."""
    if len(ballots) != 2 or set(order) != {arm, "direct"} or len(order) != 2:
        raise ValueError("incomplete pair")
    scores = {name: {s: [] for s in gen.STANCES} for name in order}
    votes = []
    for i, b in enumerate(ballots):
        mapping = dict(zip(("A", "B"), order[::-1] if i else order))
        votes.append("tie" if b["vote"] == "tie" else mapping[b["vote"]])
        for label, name in mapping.items():
            for s in gen.STANCES:
                scores[name][s].append(b[label][s])
    return (votes[0] if votes[0] == votes[1] else "tie"), scores


def secondary_priority(group, ratings):
    """Descriptive ex-ante review priority only. A judge flag is a proxy for a confounded link."""
    complete = len(group["paths"]) == 2
    q = mean(int(r["distinct"] and complete) for r in ratings)
    confound = mean(int(r["distinct"] and not r["linked"] and complete) for r in ratings)
    v = int(group["separable"])
    return {
        "Q": q,
        "I": group["bits"],
        "V": v,
        "C": confound,
        "J": q + group["bits"] + v - confound if v else None,
    }


def decisions(folder, arm, plans, cases):
    order = read(folder / "plan.json")["order"]
    vote_rows, checks = [], []
    for c in cases:
        for j in study.JUDGES:
            tag = f"{c.id}-{j}"
            votes = [read(folder / "calls" / f"{tag}-{i}.json")["result"] for i in (0, 1)]
            winner, scores = unblind(order[tag], votes, arm)
            row = {
                "event": c.id,
                "issuer": c.issuer,
                "judge": j,
                "challenger": arm,
                "A_first": order[tag][0],
                "vote1": votes[0]["vote"],
                "vote2": votes[1]["vote"],
                "winner": winner,
                "score": {arm: 1.0, "direct": 0.0, "tie": 0.5}[winner],
                "reason1": votes[0]["reason"],
                "reason2": votes[1]["reason"],
            }
            for name in (arm, "direct"):
                accepted = 0
                for s in gen.STANCES:
                    group = plans[c.id][name]["groups"][s]
                    ratings = scores[name][s]
                    distinct = len(group["paths"]) == 2 and all(x["distinct"] for x in ratings)
                    linked = distinct and all(x["linked"] for x in ratings)
                    ok = linked and group["separable"]
                    accepted += int(ok)
                    checks.append(
                        {
                            "event": c.id,
                            "comparison": arm,
                            "judge": j,
                            "method": name,
                            "stance": s,
                            "axis": group["axis"],
                            "paths": len(group["paths"]),
                            "judge_distinct": distinct,
                            "judge_linked": linked,
                            "structurally_separable": group["separable"],
                            "pass": ok,
                            **secondary_priority(group, ratings),
                        }
                    )
                row[name] = accepted / 4
            row["delta"] = row[arm] - row["direct"]
            vote_rows.append(row)
    return vote_rows, checks


def summarize_votes(data, arm, judge):
    rows = [r for r in data if r["judge"] == judge]
    return {
        "events": len(rows),
        "challenger_pairs": sum(round(r[arm] * 4) for r in rows),
        "direct_pairs": sum(round(r["direct"] * 4) for r in rows),
        "slots": len(rows) * 4,
        "paired_delta": mean(r["delta"] for r in rows),
        "cluster_ci95": block_ci(rows, "delta", arm + judge + "primary"),
        "wins": sum(r["score"] == 1 for r in rows),
        "ties": sum(r["score"] == 0.5 for r in rows),
        "losses": sum(r["score"] == 0 for r in rows),
        "score": mean(r["score"] for r in rows),
        "score_ci95": block_ci(rows, "score", arm + judge + "preference"),
    }


def evaluate(root):
    original, second = root / "statement", root / "pairs"
    study.run(original)
    pairs.run(original, second, 1, 0)
    cases = study.inputs()
    earlier, later = (read(f / "predictions.json") for f in (original, second))
    methods = ("direct", "grounded", "paired")
    plans = {}
    for c in cases:
        if earlier[c.id]["direct"] != later[c.id]["direct"]:
            raise ValueError("different controls")
        raw = earlier[c.id] | later[c.id]
        plans[c.id] = {m: paths.lock(c, raw[m]) for m in methods}
    out = root / "scored"
    out.mkdir(exist_ok=True, parents=True)
    write_once(out / "locked.json", plans)
    summary = {"events": len(cases), "issuers": len({c.issuer for c in cases}), "reviews": {}, "methods": {}}
    old = archive_counts()
    write_csv(out / "v12.csv", old)
    summary["v12"] = {
        name: sum(all(r[k] for k in gen.STANCES) for r in old if r["model"] == name)
        for name in sorted({r["model"] for r in old})
    }
    summary["v12_any_two"] = sum(any(r[k] == 2 for k in gen.STANCES) for r in old)
    ballots, reviews = [], []
    for arm, folder in (("grounded", original), ("paired", second)):
        votes, checks = decisions(folder, arm, plans, cases)
        summary["reviews"][arm] = {j: summarize_votes(votes, arm, j) for j in study.JUDGES}
        ballots.extend(votes)
        reviews.extend(checks)
    write_csv(out / "ballots.csv", ballots)
    write_csv(out / "pairs.csv", reviews)
    # Do not access the outcome columns until generation, prompt replay, eligibility and grading are fixed.
    actual = {a.id: a for a in actuals(cases)}
    settlement, counts = {}, []
    for c in cases:
        settlement[c.id] = {}
        for method in methods:
            plan = plans[c.id][method]
            result = paths.resolve(c, plan, actual[c.id], c.deadline)
            settlement[c.id][method] = result
            groups = plan["groups"]
            row = {
                "event": c.id,
                "issuer": c.issuer,
                "method": method,
                **{s: len(g["paths"]) for s, g in groups.items()},
                "raw": sum(g["raw_count"] for g in groups.values()),
                "valid": sum(len(g["paths"]) for g in groups.values()),
                "opposing_pairs": sum(g["separable"] for g in groups.values()),
                "forecast": json.dumps(plan["forecast"]),
                "status": result["status"],
            }
            for field in ("stance", "compatible_driver", "top_credit", "rps", "uniform", "within"):
                row[field] = result.get(field)
            counts.append(row)
    write_once(out / "resolution.json", settlement)
    write_csv(out / "events.csv", counts)
    rows_per_path = []
    for c in cases:
        for m in methods:
            for s, g in plans[c.id][m]["groups"].items():
                for branch, h in enumerate(g["paths"], 1):
                    rows_per_path.append(
                        {
                            "event": c.id,
                            "method": m,
                            "stance": s,
                            "path": branch,
                            "axis": g["axis"],
                            "test": c.axes()[g["axis"]],
                            "opposing_pair": g["separable"],
                            "source": c.evidence[h["citation"]].source,
                            **h,
                        }
                    )
    if rows_per_path:
        write_csv(out / "paths.csv", rows_per_path)
    for m in methods:
        rows = [r for r in counts if r["method"] == m]
        resolved = [r for r in rows if r["status"] == "resolved"]
        if not resolved:
            raise ValueError("no scorable revenue outcomes")
        t = {
            "raw_paths": sum(r["raw"] for r in rows),
            "valid_paths": sum(r["valid"] for r in rows),
            "four_filled": sum(all(r[s] for s in gen.STANCES) for r in rows),
            "eight_filled": sum(r["valid"] == 8 for r in rows),
            "any_two": sum(any(r[s] == 2 for s in gen.STANCES) for r in rows),
            "two_by_stance": {s: sum(r[s] == 2 for r in rows) for s in gen.STANCES},
            "pairs": sum(sum(r[s] == 2 for s in gen.STANCES) for r in rows),
            "separable": sum(r["opposing_pairs"] for r in rows),
            "resolved": len(resolved),
            "compatible": sum(r["compatible_driver"] is not None for r in resolved),
            "outcomes": dict(Counter(r["stance"] for r in resolved)),
            **{k: mean(r[k] for r in resolved) for k in ("rps", "top_credit", "uniform", "within")},
        }
        diffs = [
            {"issuer": r["issuer"], "delta": r["rps"] - settlement[r["event"]]["direct"]["rps"]}
            for r in resolved
        ]
        t["rps_delta"] = mean(r["delta"] for r in diffs)
        t["rps_delta_ci95"] = block_ci(diffs, "delta", m + "rps")
        summary["methods"][m] = t
    for group in gen.STANCES:
        rows = [r for r in reviews if r["method"] == "paired" and r["stance"] == group]
        summary.setdefault("paired_by_stance", {})[group] = {
            "opposing": sum(plans[c.id]["paired"]["groups"][group]["separable"] for c in cases),
            "both_judges": sum(all(r["pass"] for r in rows if r["event"] == c.id) for c in cases),
        }
    for m in methods:
        eligible = [c for c in cases if settlement[c.id][m]["compatible_driver"] is not None]
        passed = {
            j: {
                (r["event"], r["stance"]) for r in reviews if r["pass"] and r["judge"] == j and r["method"] == m
            }
            for j in study.JUDGES
        }
        summary["methods"][m]["compatible_and_both_judges"] = sum(
            all((c.id, settlement[c.id][m]["stance"]) in ok for ok in passed.values()) for c in eligible
        )
    write_once(out / "summary.json", summary)
    print(json.dumps(summary, indent=2))


def bridge_evaluation(root):
    # Keep the six matched-year cases and their new controls separate from the 18-case study.
    from research import statement_bridge as bridge
    from research.statement_run import lock_answer

    folder = root / "bridge"
    bridge.run(folder)
    cases = bridge.subset()
    raw = read(folder / "predictions.json")
    plans = {c.id: {m: lock_answer(c, raw[c.id][m]) for m in bridge.PROMPTS} for c in cases}
    out = root / "scored"
    out.mkdir(parents=True, exist_ok=True)
    write_once(out / "bridge-locked.json", plans)
    votes, checks = decisions(folder, "bridge", plans, cases)
    write_csv(out / "bridge-ballots.csv", votes)
    write_csv(out / "bridge-pairs.csv", checks)
    results = {a.id: a for a in actuals(study.inputs())}
    summary = {
        "events": len(cases),
        "issuers": len({c.issuer for c in cases}),
        "reviews": {j: summarize_votes(votes, "bridge", j) for j in study.JUDGES},
        "methods": {},
    }
    rows = []
    for c in cases:
        a = results[c.id]
        terms = c.bridge_terms(a)
        for method, plan in plans[c.id].items():
            outcome = paths.resolve(c, plan, a, c.deadline)
            if outcome["status"] != "resolved":
                raise ValueError("historical case without a timely outcome")
            groups = plan["groups"]
            rated = [r for r in checks if r["method"] == method and r["event"] == c.id]
            both = [k for k in gen.STANCES if all(r["pass"] for r in rated if r["stance"] == k)]
            rows.append(
                {
                    "event": c.id,
                    "issuer": c.issuer,
                    "method": method,
                    "valid_paths": sum(len(g["paths"]) for g in groups.values()),
                    "separable": sum(g["separable"] for g in groups.values()),
                    "both_judges": len(both),
                    **(terms or {}),
                    "active_stance": outcome["stance"],
                    "active_axis": outcome["selected_axis"],
                    "compatible_driver": outcome["compatible_driver"],
                    "compatible_and_both": outcome["compatible_driver"] is not None
                    and outcome["stance"] in both,
                    "rps": outcome["rps"],
                    "top_credit": outcome["top_credit"],
                    "prior_reported": c.prior.reported,
                    "actual_reported": a.reported,
                    "prior_source": c.prior.source,
                    "actual_source": a.source,
                }
            )
    for m in bridge.PROMPTS:
        sub = [r for r in rows if r["method"] == m]
        summary["methods"][m] = {
            "eight_filled": sum(r["valid_paths"] == 8 for r in sub),
            "compatible": sum(r["compatible_driver"] is not None for r in sub),
            **{
                k: sum(r[k] for r in sub)
                for k in ("valid_paths", "separable", "both_judges", "compatible_and_both")
            },
            **{k: mean(r[k] for r in sub) for k in ("rps", "top_credit")},
        }
    write_csv(out / "bridge-events.csv", rows)
    write_once(out / "bridge-summary.json", summary)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("output"))
    parser.add_argument("--bridge", action="store_true", help="Score only the exploratory prior-year cohort.")
    args = parser.parse_args()
    (bridge_evaluation if args.bridge else evaluate)(args.root)
