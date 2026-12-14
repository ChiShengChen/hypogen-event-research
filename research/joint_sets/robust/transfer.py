"""B4. Recover two hidden outcomes from two optional paid disclosure fields."""

from collections import Counter
from datetime import date
import json
import numpy as np
from .core import Check, Problem, beliefs, family, METRICS
from .simulate import HERE, write

PERIODS = ("2024q2", "2024q3", "2025q1", "2025q2", "2025q3")
EXCLUDE = {"TXN", "INTC"}
TARGETS = (1, 2)
FIELDS = (
    "revenue_yoy",
    "operating_income_yoy",
    "operating_margin_yoy",
    "gross_margin_yoy",
)


def records():
    rows = []
    for period in PERIODS:
        path = HERE.parents[2] / "benchmarks" / f"sector_{period}.json"
        for row in json.loads(path.read_text(encoding="utf-8")):
            if row["ticker"] not in EXCLUDE:
                assert f"{row['year']}q{row['q']}" == period
                rows.append(dict(row, quarter=period))
    assert len(rows) == len({(r["ticker"], r["quarter"]) for r in rows}) == 70
    assert set(Counter(r["ticker"] for r in rows).values()) == {5}
    return rows


def indicators(row):
    now, old = row["values"], row["comparative"]
    r, s = now["R"], old["R"]
    assert min(r, s) > 0
    return (
        int(r > s),
        int(now["O"] > old["O"]),
        int(now["O"] * s > old["O"] * r),
        int(now["C"] * s < old["C"] * r),
    )


def training(rows, case):
    return [
        r
        for r in rows
        if r["ticker"] != case["ticker"]
        and r["quarter"] < case["quarter"]
        and date.fromisoformat(r["filed"]) < date.fromisoformat(case["filed"])
    ]


def fit(past):
    x = np.array([indicators(r) for r in past])
    p = (x.sum(axis=0) + 1) / (len(x) + 2)
    odds = []
    for j in range(3):
        a, b, c, d = np.bincount(2 * x[:, j] + x[:, j + 1], minlength=4) + 0.5
        odds.append((a * d) / (b * c))
    return p, odds


def problem():
    cards = [
        dict(stance="up", evidence_ids=["statement"], quality=1.0) for _ in range(4)
    ]
    return Problem(
        cards,
        [Check(0, 1.0, 1.0, 0.08), Check(3, 1.0, 1.0, 0.08)],
        budget=0.16,
        targets=TARGETS,
    )


def plan(task, past):
    # Only a training fold enters this function. Targets cannot be queried.
    p, odds = fit(past)
    graphs, independent = family(p, [0, 1, 2], odds)
    models = beliefs(graphs, independent)
    return {name: task.solve(model) for name, model in models.items()}, p, odds


def settle(task, policy, bits):
    if isinstance(policy, tuple):
        h, selected = (), policy
    else:
        h, selected = policy.replay({i: 1 - bits[i] for i in task.checks})
    cost = sum(task.checks[i].price for i, _ in h)
    world = sum(b << i for i, b in enumerate(bits))
    score = task.scores[task.groups.index(selected), world].copy()
    score[0] -= cost
    score[4:] = [len(h), cost]
    if not isinstance(policy, tuple):
        assert abs(score - policy.by_world[world]).max() < 1e-10
    return h, selected, score


def run():
    task = problem()
    rows = records()
    decisions = []
    for case in rows:
        if case["year"] != 2025:
            continue
        past = training(rows, case)
        policies, p, odds = plan(task, past)
        policies.update(both=TARGETS, abstain=())
        bits = indicators(case)
        for name, policy in policies.items():
            history, selected, score = settle(task, policy, bits)
            decisions.append(
                dict(
                    issuer=case["ticker"],
                    quarter=case["quarter"],
                    filed=case["filed"],
                    n_train=len(past),
                    latest_train=max(r["filed"] for r in past),
                    policy=name,
                    first=(
                        policy.decisions[()]
                        if not isinstance(policy, tuple)
                        and isinstance(policy.decisions[()], int)
                        else ""
                    ),
                    paid=" ".join(f"{i}={1-y}" for i, y in history),
                    selected=" ".join(map(str, selected)),
                    **{k: round(float(v), 8) for k, v in zip(METRICS, score)},
                    **dict(zip(FIELDS, bits)),
                    prior=" ".join(f"{x:.6f}" for x in p),
                    odds=" ".join(f"{x:.6f}" for x in odds),
                )
            )
    assert len(decisions) == 42 * 6
    return decisions


def summarize(rows):
    issuers = sorted({r["issuer"] for r in rows})
    by_firm = []
    metrics = []
    for name in ("I", "N", "S", "R", "both", "abstain"):
        chosen = [r for r in rows if r["policy"] == name]
        metrics.append(
            dict(
                policy=name,
                **{
                    k: round(float(np.mean([r[k] for r in chosen])), 9) for k in METRICS
                },
            )
        )
    for firm in issuers:
        means = {
            m["policy"]: round(
                float(
                    np.mean(
                        [
                            r["net"]
                            for r in rows
                            if r["policy"] == m["policy"] and r["issuer"] == firm
                        ]
                    )
                ),
                9,
            )
            for m in metrics
        }
        by_firm.append(dict(issuer=firm, **means))
    return metrics, by_firm


if __name__ == "__main__":
    decisions = run()
    metrics, by_firm = summarize(decisions)
    write("history.csv", decisions)
    write("issuers.csv", by_firm)
    write("history_summary.csv", metrics)
    print("42 cases, 14 held-out issuers and six policies")
