"""Settle previously sealed forecasts against separately sourced historical disclosures."""

from __future__ import annotations

from collections import Counter
from datetime import date
from fractions import Fraction as F
from pathlib import Path
from statistics import mean
from hashlib import sha256

from research import joint_distribution as dist, joint_forecast as jf
from research import (
    identification as sp,
    identification_audit as audit,
    stance_playbook as play,
)
from research.counterfactual import digest
from research.counterfactual_run import write_once
from research.statement_evaluation import read, write_csv

ACTUAL = Path("benchmarks/joint_forecast_2026_outcomes.json")


def score_prob(probs, stance):
    if (
        len(probs) != 3
        or abs(sum(probs) - 1) > 1e-10
        or not all(0 <= x <= 1 for x in probs)
    ):
        raise ValueError("invalid distribution")
    top = [s for s, p in zip(jf.S, probs) if p == max(probs)]
    return dict(
        rps=play.rps(probs, audit.ZONES[stance]),
        top_credit=float(stance in top) / len(top),
        top="/".join(top),
        below=probs[0],
        within=probs[1],
        above=probs[2],
    )


def amounts(c, o, path):
    if not path or not dist.valid_amount(path):
        return False, False
    obs = sp.split((o["total"], o["A"], o["B"]))
    bounds = path["amounts"]
    hits = [
        F(str(bounds[k]["lo"])) <= actual - ref <= F(str(bounds[k]["hi"]))
        for k, actual, ref in zip(jf.LINES, obs, c.reference())
    ]
    return all(hits[:2]), all(hits)


def event(c, o, method, ans):
    s = o["stance"]
    r = score_prob(method["probs"], s)
    state = method["states"][s]
    arm = method["arm"]
    p = state["pick"]
    hits = [
        path["rank"]
        for path in state["paths"]
        if path["valid"] and path["signature"] == o["signature"]
    ]
    hit = p in hits
    signature = state["paths"][p - 1]["signature"] if p else None
    r.update(
        first_hit=hit,
        joint_credit=r["top_credit"] * hit,
        any_hit=bool(hits),
        rank=p,
        signature=signature,
        reranked=p == 2,
        outside=state["outside_conditional"],
    )
    if arm == "numeric":
        path = ans[arm][s]["paths"][p - 1] if p else None
        ab, abc = amounts(c, o, path)
        r.update(
            both_amount=hit and ab,
            all_amount=hit and abc,
            joint_amount=r["top_credit"] * hit * abc,
        )
    return r


def settle(cases, actual):
    disclosures = [audit.Outcome.model_validate(row) for row in actual]
    by_key = {o.issuer: o for o in disclosures}
    if len(by_key) != len(disclosures) or set(by_key) - {c.issuer for c in cases}:
        raise ValueError("duplicate or unknown issuer")
    return {
        c.issuer: audit.settle(c, by_key.get(c.issuer), date(2026, 12, 14))
        for c in cases
    }


def summaries(rows):
    summary = {}
    for m in dict.fromkeys(r["method"] for r in rows):
        fields = [r for r in rows if r["method"] == m]
        summary[m] = dict(
            n=len(fields),
            rps=mean(r["rps"] for r in fields),
            top_counts=dict(Counter(r["top"] for r in fields)),
            mean_within=mean(r["within"] for r in fields),
        )
        for key in (
            "top_credit",
            "first_hit",
            "joint_credit",
            "any_hit",
            "reranked",
            "both_amount",
            "all_amount",
            "joint_amount",
        ):
            if key in fields[0]:
                summary[m][key] = sum(r[key] for r in fields)
    return summary


def difference(rows, m, ref, key):
    left = {r["issuer"]: r[key] for r in rows if r["method"] == m}
    right = {r["issuer"]: r[key] for r in rows if r["method"] == ref}
    if set(left) != set(right):
        raise ValueError("unpaired")
    diff = {i: left[i] - right[i] for i in sorted(left)}
    return audit.paired(list(diff.values()), f"joint26/{m}/{ref}/{key}") | dict(
        by_issuer=diff
    )


def previous():
    # Post-hoc diagnostic on PR90, never used as a fitting sample.
    orig = Path(
        "docs/experiments/statement-identification/astra-sol-luna/astra_experiment/records"
    )
    raw = read(orig / "answers.json")["Astra"]
    outcomes = read(orig / "outcomes.json")
    data = []
    for c in sp.cases():
        law = dist.distribution(c)
        a = raw[c.issuer]["contrast"]
        for rank in (False, True):
            states = {s: dist.candidates(c, a, s, law) for s in jf.S}
            for val in states.values():
                val["pick"] = val["rerank" if rank else "first"]
            method = dict(
                arm="contrast",
                probs=[a["forecast"][k] / 100 for k in play.ZONES],
                states=states,
            )
            data.append(
                dict(
                    issuer=c.issuer,
                    method="prior_rank" if rank else "contrast",
                    **event(c, outcomes[c.issuer], method, raw[c.issuer]),
                )
            )
    return data


def main(root=jf.ROOT, labels=ACTUAL):
    # First verify the forecast hash and every receipt. A missing seal never starts scoring.
    seal = read(root / "forecast_seal.json")
    pred, ans = dist.freeze(root)
    if digest(pred) != seal["predictions"]:
        raise ValueError("unsealed forecasts")
    cases = sp.cases(jf.INPUT)
    outcomes = settle(cases, read(labels))
    rows = []
    for c in cases:
        k = c.issuer
        o = outcomes[k]
        if o["status"] != "resolved":
            continue
        base = dict(issuer=k, actual=o["stance"], observed=o["signature"])
        for m, method in pred[k]["methods"].items():
            rows.append(dict(**base, method=m, **event(c, o, method, ans[k])))
        for m, q in [("equal", [1 / 3] * 3), ("base", [0, 1, 0])]:
            rows.append(dict(**base, method=m, **score_prob(q, o["stance"])))
    if not rows:
        raise ValueError("nothing to settle")
    old = previous()
    stats = dict(
        seal=seal,
        labels=sha256(labels.read_bytes()).hexdigest(),
        statuses={i: o["status"] for i, o in outcomes.items()},
        methods=summaries(rows),
        primary=difference(rows, dist.PRIMARY, "direct", "rps"),
        previous_development_only=summaries(old),
        sensitivity={
            m: difference(rows, m, "direct", "rps")
            for m in (
                "numeric_native",
                "contrast",
                "equal",
                "prior",
                "rho_zero",
                "rho_high",
            )
        },
    )
    write_once(root / "outcomes.json", outcomes)
    write_once(root / "scores.json", dict(rows=rows))
    write_once(root / "summary.json", stats)
    write_csv(root / "events.csv", rows)
    write_csv(root / "development.csv", old)
    print(stats["primary"])
    return stats


if __name__ == "__main__":
    main()
