"""Label pairs and compute outcomes only after the generation and blind votes are frozen."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from statistics import mean
from typing import Literal

from pydantic import Field, StrictBool, ValidationError
from research import identification as spec, identification_run as trial, stance_playbook as sp
from research.counterfactual_run import write_once
from research.statement_evaluation import block_ci, read, write_csv
from research.statement_generation import Forecast
from research.statement_study import JUDGES
from research_app.research import company_key
from research_app.schema import Nonempty, Schema

RESULTS = Path("benchmarks/identification_outcomes.json")
DIRECTIONS = {"down": "bear", "flat": "base", "up": "bull"}
ZONES = {"bear": "below", "base": "within", "bull": "above"}
Sign = Literal["down", "flat", "up"]


class Outcome(Schema):
    issuer: Nonempty
    fiscal_year: int
    quarter: Literal[2]
    reported: date
    source: Nonempty
    # Require same fiscal comparator and business labels, don't silently splice restatements.
    A: Nonempty
    B: Nonempty
    q2_last: spec.Triple
    q2: tuple[float | None, float | None, float | None]


class Pathway(Schema):
    focus: Literal["A", "B"]
    quote: str = Field(min_length=6)
    condition: Nonempty
    mechanism: Nonempty
    A: Sign
    B: Sign
    overturn: Nonempty
    confound: Nonempty


class Mark(Schema):
    distinct: StrictBool
    linked: StrictBool


class Ballot(Schema):
    left: dict[str, Mark]
    right: dict[str, Mark]
    choice: Literal["left", "right", "tie"]
    reason: Nonempty


def settle(c, actual, as_of):
    if as_of < c.cutoff:
        raise ValueError("cutoff after valuation date")
    if actual is None or as_of < actual.reported:
        return {"status": "pending"}
    if (c.issuer, c.fiscal_year, c.A, c.B) != (actual.issuer, actual.fiscal_year, actual.A, actual.B):
        raise ValueError("wrong issuer, period or line definition")
    if not c.cutoff < actual.reported or not actual.source.startswith("https://"):
        raise ValueError("invalid report date or source")
    if actual.q2_last != c.q2_last:
        return {"status": "changed_comparator"}
    total, a, b = actual.q2
    if total is None:
        return {"status": "missing_total"}
    if total <= 0 or any(x is not None and (x < 0 or x > total) for x in (a, b)):
        raise ValueError("invalid reported revenue")
    ref = c.reference()
    pct = 100 / c.denominator
    deviation = (F(str(total)) - sum(ref)) * pct
    result = {
        "reported": actual.reported.isoformat(),
        "source": actual.source,
        "total_pp": float(deviation),
        "stance": DIRECTIONS[spec.zone(deviation, spec.BAND)],
        "total": total,
        "A": a,
        "B": b,
        "reference": [float(v) for v in ref],
    }
    if a is None or b is None:
        return result | {"status": "missing_line"}
    observed = spec.split(actual.q2)
    if min(observed) < 0:
        raise ValueError("negative residual")
    shifts = tuple((x - y) * pct for x, y in zip(observed, ref))
    assert sum(shifts) == deviation
    return result | {
        "status": "resolved",
        "signature": [spec.zone(v, spec.LINE_BAND) for v in shifts[:2]],
        "contributions_pp": [float(v) for v in shifts],
    }


def group(c, raw):
    records = []
    items = raw["paths"]
    if len(items) > 2:
        raise ValueError("unexpected extra paths")
    for i, entry in enumerate(items):
        error = None
        try:
            p = Pathway.model_validate(entry)
            if p.quote not in c.notes[p.focus]:
                error = "unsupported_quote"
            elif not all(
                company_key(getattr(p, k)) for k in ("condition", "mechanism", "overturn", "confound")
            ):
                error = "empty_field"
        except ValidationError:
            error = "invalid_path"
        records.append({"rank": i + 1, "signature": [entry.get("A"), entry.get("B")], "error": error})
    valid = sum(r["error"] is None for r in records)
    reason = None
    if valid != 2:
        reason = "invalid_or_missing"
    elif items[0]["focus"] == items[1]["focus"]:
        reason = "same_focus"
    elif company_key(items[0]["mechanism"]) == company_key(items[1]["mechanism"]):
        reason = "same_mechanism"
    elif records[0]["signature"] == records[1]["signature"]:
        reason = "same_signature"
    return {"records": records, "valid": valid, "structural": reason is None, "reason": reason}


def decode(order, raw):
    if len(raw) != 2 or len(order) != 2 or set(order) != set(spec.ARMS):
        raise ValueError("incomplete crossover")
    votes = []
    passed = {arm: {s: True for s in spec.STANCES} for arm in spec.ARMS}
    for i, v in enumerate(raw):
        b = Ballot.model_validate(v)
        mapping = dict(zip(("left", "right"), order[:: -1 if i else 1]))
        votes.append("tie" if b.choice == "tie" else mapping[b.choice])
        for side, arm in mapping.items():
            ratings = getattr(b, side)
            if set(ratings) != set(spec.STANCES):
                raise ValueError("missing stance rating")
            for s, m in ratings.items():
                passed[arm][s] &= m.distinct and m.linked
    return (votes[0] if votes[0] == votes[1] else "tie"), passed


def score_prediction(raw, groups, outcome):
    if "stance" not in outcome:
        return {"match": "pending"}
    s = outcome["stance"]
    area = ZONES[s]
    g = groups[s]
    try:
        fc = Forecast.model_validate(raw["forecast"])
        probs = tuple(getattr(fc, k) / 100 for k in sp.ZONES)
    except ValidationError:
        probs = None
    maxima = [z for z, p in zip(sp.ZONES, probs) if p == max(probs)] if probs else []
    r = {
        "stance": s,
        "rps": sp.rps(probs, area) if probs else 1.0,
        "top_credit": 1 / len(maxima) if area in maxima else 0.0,
        "uniform": sp.rps((1 / 3,) * 3, area),
        "always_base": sp.rps((0, 1, 0), area),
        "strict_active": g["strict"],
        "match": "unavailable",
        "first_hit": None,
    }
    if outcome["status"] != "resolved":
        return r
    hits = [p["rank"] for p in g["records"] if not p["error"] and p["signature"] == outcome["signature"]]
    r["first_hit"] = 1 in hits
    r["joint_credit"] = r["top_credit"] * r["first_hit"]
    if g["structural"]:
        r["match"] = {(): "neither", (1,): "first", (2,): "second"}[tuple(hits)]
    return r


def paired(values, label):
    # Equal weights, one observation per issuer. Zero differences drop out of sign flips.
    nonzero = [v for v in values if v]
    if len(nonzero) > 20:
        p = None
    else:
        hits = sum(
            abs(sum(x * y for x, y in zip(signs, nonzero))) >= abs(sum(nonzero)) - 1e-12
            for signs in product((-1, 1), repeat=len(nonzero))
        )
        p = hits / (2 ** len(nonzero))
    return {
        "delta": mean(values),
        "ci95": block_ci([{"issuer": i, "d": v} for i, v in enumerate(values)], "d", label),
        "two_sided_flip": p,
        "nonzero": len(nonzero),
    }


def assess(root, cases, *, joint=False):
    # This stage has no access to the reporting file or outcome argument.
    from research import identification_joint

    replay = identification_joint.run if joint else trial.run
    raw = replay(root, cases, limit=0)
    order = read(root / "plan.json")["order"]
    votes = read(root / "votes.json")
    ballots = []
    checks = []
    paths = []
    locked = {}
    for c in cases:
        key = c.issuer
        passed = {}
        for j in JUDGES:
            tag = key + "-" + j
            duo = [votes[tag + "-" + str(i)] for i in (0, 1)]
            winner, passed[j] = decode(order[tag], duo)
            ballots.append(
                dict(
                    issuer=key,
                    judge=j,
                    left_first=order[tag][0],
                    first=duo[0]["choice"],
                    swap=duo[1]["choice"],
                    winner=winner,
                    reason=duo[0]["reason"],
                    swap_reason=duo[1]["reason"],
                )
            )
        locked[key] = {}
        for method, answer in raw[key].items():
            locked[key][method] = {}
            for s in spec.STANCES:
                g = group(c, answer[s])
                individual = {j: g["structural"] and passed[j][method][s] for j in JUDGES}
                g.update(individual)
                g["strict"] = all(individual.values())
                locked[key][method][s] = g
                base = dict(issuer=key, method=method, stance=s)
                checks.append(base | {k: v for k, v in g.items() if k != "records"})
                for rec, item in zip(g["records"], answer[s]["paths"], strict=True):
                    paths.append(base | {"rank": rec["rank"], "error": rec["error"]} | item)
    write_once(root / "checked.json", locked)
    return raw, locked, ballots, checks, paths


def summarize(cases, rows, checks, ballots):
    n = len(cases)
    summary = {"issuers": n, "slots": n * 4, "methods": {}, "preference": {}, "delta": {}}
    for j in JUDGES:
        summary["preference"][j] = dict(Counter(r["winner"] for r in ballots if r["judge"] == j))
    for method in spec.ARMS:
        rr = [r for r in rows if r["method"] == method]
        cc = [r for r in checks if r["method"] == method]
        rates = [r for r in rr if "rps" in r]
        eligible = [r for r in rr if r.get("first_hit") is not None]
        summary["methods"][method] = {
            "valid_paths": sum(r["valid"] for r in cc),
            "full_sets": sum(r["valid"] == 8 for r in rr),
            **{k: sum(r[k] for r in cc) for k in ("structural", *JUDGES, "strict")},
            "strict_by_stance": {s: sum(r["strict"] for r in cc if r["stance"] == s) for s in spec.STANCES},
            "statuses": dict(Counter(r["status"] for r in rr)),
            "revenue_n": len(rates),
            "signature_n": len(eligible),
            "matches": dict(Counter(r["match"] for r in eligible)),
            "strict_matches": dict(Counter(r["match"] for r in eligible if r["strict_active"])),
            "preselected_first": sum(r["first_hit"] for r in eligible),
            "strict_preselected_first": sum(r["first_hit"] and r["strict_active"] for r in eligible),
            "joint_credit": mean(r["joint_credit"] for r in eligible) if eligible else None,
            **{
                k: mean(r[k] for r in rates) if rates else None
                for k in ("rps", "top_credit", "uniform", "always_base")
            },
        }
    by_key = {(r["issuer"], r["method"]): r for r in rows}
    for k in ("strict_rate", "structural_rate", "rps", "first_hit", "joint_credit"):
        pairs = [(by_key[c.issuer, "direct"].get(k), by_key[c.issuer, "contrast"].get(k)) for c in cases]
        ds = [b - a for a, b in pairs if a is not None and b is not None]
        summary["delta"][k] = paired(ds, "dual/" + k) if ds else None
    return summary


def audit(root, inputs, outcomes, as_of, *, joint=False):
    cases = spec.cases(inputs)
    raw, locked, ballots, checks, paths = assess(root, cases, joint=joint)
    # After generation, votes and all structural/semantic decisions are immutable.
    disclosures = [Outcome.model_validate(o) for o in read(outcomes)]
    actuals = {o.issuer: o for o in disclosures}
    if len(disclosures) != len(actuals) or set(actuals) - {c.issuer for c in cases}:
        raise ValueError("duplicate or unknown issuer")
    outcomes_by_id = {c.issuer: settle(c, actuals.get(c.issuer), as_of) for c in cases}
    rows = []
    for key, arms in locked.items():
        outcome = outcomes_by_id[key]
        for method, gs in arms.items():
            ans = raw[key][method]
            rows.append(
                {
                    "issuer": key,
                    "method": method,
                    "valid": sum(g["valid"] for g in gs.values()),
                    "forecast": ans["forecast"],
                    "strict_rate": mean(g["strict"] for g in gs.values()),
                    "structural_rate": mean(g["structural"] for g in gs.values()),
                    "status": outcome["status"],
                    "signature": outcome.get("signature"),
                    **score_prediction(ans, gs, outcome),
                }
            )
    result = summarize(cases, rows, checks, ballots)
    folder = root / as_of.isoformat()
    write_once(folder / "outcomes.json", outcomes_by_id)
    write_once(folder / "summary.json", result)
    for name, table in (("events", rows), ("pairs", checks), ("ballots", ballots), ("paths", paths)):
        write_csv(folder / (name + ".csv"), table)
    return result


if __name__ == "__main__":
    import json

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--inputs", type=Path, default=spec.INPUTS)
    p.add_argument("--outcomes", type=Path, default=RESULTS)
    p.add_argument("--as-of", type=date.fromisoformat, required=True)
    p.add_argument("--joint", action="store_true", help="Replay the exploratory joint-movement study")
    args = p.parse_args()
    print(json.dumps(audit(args.root, args.inputs, args.outcomes, args.as_of, joint=args.joint), indent=2))
