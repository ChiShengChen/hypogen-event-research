"""Post-lock Gaussian check of aggregate probabilities. Does not change frozen ranks or scores."""

from math import sqrt, erfc
from statistics import mean
from research import (
    joint_transfer as tr,
    joint_settlement as score,
    identification as sp,
)
from research.statement_evaluation import read, write_csv
from research.counterfactual_run import write_once


def gaussian(c, shift, rho=0.35, sd=5.0):
    w = [float(v / c.denominator) for v in sp.split(c.q2_last)]
    centers = [shift[k]["p50"] if shift is not None else 0.0 for k in tr.jf.LINES]
    # Q2 sales are nonnegative in the simulation. Bound the probability the floor changes any component.
    mu = sum(wi * m for wi, m in zip(w, centers))
    sigma = sd * sqrt(rho + (1 - rho) * sum(v * v for v in w))
    floor_bound = sum(
        0.5 * erfc((100 * float(ref / unit) + m) / (sd * sqrt(2)))
        for ref, unit, m in zip(c.reference(), sp.split(c.q2_last), centers)
    )
    b = float(sp.BAND)
    low = 0.5 * erfc((b + mu) / (sigma * sqrt(2)))
    high = 0.5 * erfc((b - mu) / (sigma * sqrt(2)))
    return mu, sigma, floor_bound, [low, 1 - low - high, high]


def main(root=tr.ROOT):
    raw = read(root / "answers.json")
    orig = read(root / "scores.json")["rows"]
    outcomes = read(root / "outcomes.json")
    ix = {(r["issuer"], r["method"]): r for r in orig}
    new = []
    for c in sp.cases(tr.INPUT):
        k = c.issuer
        if outcomes[k]["status"] != "resolved":
            continue
        s = outcomes[k]["stance"]
        for key, use in [("exact", True), ("sym", False), ("no_base", False)]:
            mu, sigma, bound, pr = gaussian(
                c, raw[k]["numeric"]["shift"] if use else None
            )
            if key == "no_base":
                pr = [0.5, 0.0, 0.5]
            old = ix[k, "fixed_width" if use else "prior"]
            result = score.score_prob(pr, s)
            new.append(
                dict(
                    issuer=k,
                    method=key,
                    actual=s,
                    **result,
                    signed_mean_pp=mu if key != "no_base" else None,
                    sd_pp=sigma if key != "no_base" else None,
                    floor_bound=bound if key != "no_base" else None,
                    simulation_top=old["top"] if key != "no_base" else None,
                    gap_pp=100 * abs(pr[2] - pr[0]),
                    max_prob_error=(
                        max(abs(old[z] - p) for z, p in zip(tr.d.ZONES, pr))
                        if key != "no_base"
                        else None
                    )
                )
            )
    rows = [v for v in new if v["method"] == "exact"]
    diffs = {
        k: score.difference(new + orig, "exact", k, "rps")
        for k in ("sym", "direct", "numeric_joint", "no_base")
    }
    changes = diffs["sym"]["by_issuer"]
    denom = sum(changes.values())
    stats = dict(
        status="Post-hoc independence and numerical sensitivity checks only. Frozen results remain in summary.json.",
        methods=score.summaries(new),
        delta=diffs,
        max_floor_probability_bound=max(r["floor_bound"] for r in rows),
        max_prob_error=max(r["max_prob_error"] for r in rows),
        true_ties=[v["issuer"] for v in rows if "/" in v["top"]],
        narrow=[v["issuer"] for v in rows if v["gap_pp"] < 0.1],
        largest_effect=max(changes, key=lambda k: abs(changes[k])),
        dominant_fraction=min(changes.values()) / denom if denom < 0 else None,
        leave_one_out={
            k: mean(v for j, v in changes.items() if k != j) for k in changes
        },
    )
    write_csv(root / "analytic.csv", new)
    write_once(root / "analytic.json", stats)
    return stats


if __name__ == "__main__":
    result = main()
    print(
        result["methods"],
        result["true_ties"],
        result["narrow"],
        result["dominant_fraction"],
    )
    print({k: (v["delta"], v["two_sided_flip"]) for k, v in result["delta"].items()})
