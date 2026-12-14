"""Exploratory checks after settlement. Never replace the locked primary endpoint."""

from fractions import Fraction as F
from statistics import mean
from research import (
    joint_forecast as jf,
    joint_distribution as d,
    joint_settlement as score,
)
from research import identification as sp
from research.statement_evaluation import read, write_csv
from research.counterfactual_run import write_once


def interval_score(lo, hi, y):
    """Central 80% interval score with penalty 2/alpha."""
    if lo > hi:
        raise ValueError("reversed interval")
    return hi - lo + 10 * max(0, lo - y, y - hi)


def ablate(shifts, use_location, use_width):
    result = {}
    for k in jf.LINES:
        v = shifts[k]
        center = v["p50"] if use_location else 0
        result[k] = {
            q: center + (v[q] - v["p50"] if use_width else delta)
            for q, delta in zip(("p10", "p50", "p90"), d.PRIOR)
        }
    return result


def ablations(c, o, answer, laws):
    rows = []
    shifts = answer["shift"]
    for lm, wm in [(True, True), (False, True), (True, False), (False, False)]:
        if lm == wm:
            law = laws["0.35" if lm else "prior"]
        else:
            law = d.distribution(c, ablate(shifts, lm, wm))
        lo, mid, hi = law["total_p10_p50_p90_m"]
        y = o["total"]
        scale = 100 / float(c.denominator)
        prob = score.score_prob(law["total"], o["stance"])
        rows.append(
            dict(
                issuer=c.issuer,
                model_center=lm,
                model_width=wm,
                lo=lo,
                median=mid,
                hi=hi,
                actual=y,
                covered=lo <= y <= hi,
                width_pp=(hi - lo) * scale,
                interval_score_pp=interval_score(lo, hi, y) * scale,
                **prob
            )
        )
    return rows


def magnitude(c, o, answer, method):
    s = o["stance"]
    rank = method["states"][s]["pick"]
    path = answer[s]["paths"][rank - 1] if rank else None
    observations = sp.split((o["total"], o["A"], o["B"]))
    rows = []
    for k, ref, last, obs in zip(
        jf.LINES, c.reference(), sp.split(c.q2_last), observations
    ):
        q = answer["shift"][k]
        growth = 100 * (obs - ref) / last
        delta = obs - ref
        b = path["amounts"][k] if path else {}
        rows.append(
            dict(
                issuer=c.issuer,
                line=k,
                actual_stance=s,
                rank=rank,
                reference_m=float(ref),
                observed_m=float(obs),
                delta_m=float(delta),
                contribution_pp=float(100 * delta / c.denominator),
                growth_change_pp=float(growth),
                p10=q["p10"],
                p50=q["p50"],
                p90=q["p90"],
                line_covered=F(str(q["p10"])) <= growth <= F(str(q["p90"])),
                lo_m=b.get("lo"),
                hi_m=b.get("hi"),
                amount_hit=bool(b and F(str(b["lo"])) <= delta <= F(str(b["hi"]))),
            )
        )
    return rows


def main(root=jf.ROOT):
    raw, pred, outcomes, scores = [
        read(root / (p + ".json"))
        for p in ("answers", "predictions", "outcomes", "scores")
    ]
    values = {(r["issuer"], r["method"]): r for r in scores["rows"]}
    ab, lines, signs = [], [], []
    for c in sp.cases(jf.INPUT):
        k = c.issuer
        o = outcomes[k]
        if o["status"] != "resolved":
            continue
        ans = raw[k]["numeric"]
        ab.extend(ablations(c, o, ans, pred[k]["laws"]))
        lines.extend(magnitude(c, o, ans, pred[k]["methods"][d.PRIMARY]))
        same = [sp.SIGNS[jf.S.index(o["stance"])]] * 2
        flags = {
            m: values[k, m]["first_hit"]
            for m in (
                "direct",
                "contrast",
                "contrast_rank",
                "numeric_native",
                "numeric_joint",
            )
        }
        signs.append(
            dict(
                issuer=k,
                stance=o["stance"],
                actual=o["signature"],
                common=same,
                common_hit=same == o["signature"],
                **flags
            )
        )
    stats = {
        "warning": "Exploratory only. Center, spread and conditional sign controls added after outcome scoring.",
        "common_hits": sum(r["common_hit"] for r in signs),
        "common_equivalent_hits": all(
            r["common_hit"] == r["numeric_joint"] for r in signs
        ),
        "ablation": [],
    }
    for lm, wm in [(True, True), (False, True), (True, False), (False, False)]:
        xs = [x for x in ab if x["model_center"] == lm and x["model_width"] == wm]
        stats["ablation"].append(
            dict(
                model_center=lm,
                model_width=wm,
                covered=sum(x["covered"] for x in xs),
                n=len(xs),
                **{
                    key: mean(x[key] for x in xs)
                    for key in ("rps", "within", "width_pp", "interval_score_pp")
                }
            )
        )
    stats["lines"] = {
        k: {
            v: sum(r[v] for r in lines if r["line"] == k)
            for v in ("line_covered", "amount_hit")
        }
        for k in jf.LINES
    }
    for name, rows in [
        ("ablation", ab),
        ("magnitudes", lines),
        ("sign_control", signs),
    ]:
        write_csv(root / (name + ".csv"), rows)
    write_once(root / "diagnostics.json", stats)
    print(stats)


if __name__ == "__main__":
    main()
