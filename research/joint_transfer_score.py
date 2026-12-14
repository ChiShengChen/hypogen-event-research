"""Score the independent pre-specified width comparison from frozen model responses."""

from hashlib import sha256
from pathlib import Path
from statistics import mean

from research import (
    joint_transfer as run,
    joint_settlement as score,
    joint_diagnostics as diag,
)
from research import identification as sp
from research.counterfactual_run import write_once
from research.statement_evaluation import read, write_csv

LABELS = Path("benchmarks/joint_transfer_2026_outcomes.json")


def main(root=run.ROOT, labels=LABELS):
    seal = read(root / "forecast_seal.json")
    pred, ans = run.freeze(root, limit=0)
    cases = sp.cases(run.INPUT)
    outcomes = score.settle(cases, read(labels))
    rows, lines, intervals = [], [], []
    for c in cases:
        k = c.issuer
        o = outcomes[k]
        if o["status"] != "resolved":
            continue
        s = o["stance"]
        common = [sp.SIGNS[run.jf.S.index(s)]] * 2
        base = dict(
            issuer=k,
            actual=s,
            observed=o["signature"],
            common_hit=common == o["signature"],
        )
        for m, t in pred[k]["methods"].items():
            rows.append(dict(**base, method=m, **score.event(c, o, t, ans[k])))
        for m, q in [("equal", [1 / 3] * 3), ("base", [0, 1, 0])]:
            rows.append(dict(**base, method=m, **score.score_prob(q, s)))
        lines.extend(
            diag.magnitude(c, o, ans[k]["numeric"], pred[k]["methods"]["fixed_width"])
        )
        for m, law in pred[k]["laws"].items():
            lo, mid, hi = law["total_p10_p50_p90_m"]
            y = o["total"]
            scale = 100 / float(c.denominator)
            intervals.append(
                dict(
                    issuer=k,
                    method=m,
                    lo=lo,
                    median=mid,
                    hi=hi,
                    actual=y,
                    covered=lo <= y <= hi,
                    width_pp=(hi - lo) * scale,
                    interval_score_pp=diag.interval_score(lo, hi, y) * scale,
                )
            )
    if not rows:
        raise ValueError("no eligible outcomes")
    detail = {}
    for m in ("numeric_joint", "fixed_width", "prior"):
        v = [x for x in intervals if x["method"] == m]
        detail[m] = dict(
            covered=sum(r["covered"] for r in v),
            n=len(v),
            **{
                name: mean(r[name] for r in v)
                for name in ("width_pp", "interval_score_pp")
            }
        )
    stats = dict(
        seal=seal,
        labels=sha256(labels.read_bytes()).hexdigest(),
        statuses={k: o["status"] for k, o in outcomes.items()},
        methods=score.summaries(rows),
        primary=score.difference(rows, "fixed_width", "numeric_joint", "rps"),
        secondary={
            m: score.difference(rows, "fixed_width", m, "rps")
            for m in ("direct", "prior", "equal")
        },
        intervals=detail,
        common_hits=sum(r["common_hit"] for r in rows if r["method"] == "direct"),
    )
    write_once(root / "outcomes.json", outcomes)
    write_once(root / "scores.json", dict(rows=rows))
    write_once(root / "summary.json", stats)
    write_csv(root / "intervals.csv", intervals)
    write_csv(root / "magnitudes.csv", lines)
    write_csv(root / "events.csv", rows)
    print(stats["primary"])
    return stats


if __name__ == "__main__":
    main()
