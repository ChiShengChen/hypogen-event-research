"""Keep forecast loss, rubric votes, and autonomous process measures distinct."""

from collections import Counter
from statistics import mean, median

from research.hypogen2.reasoning_r2.score import effect, signs
from research.hypogen2.reasoning_r2.sources import digest, read
from research.hypogen2.reasoning_r3.score import flip
from research_app.research_loop import LEXICON, investigate

from . import diagnostics, judging, pipeline
from .archive import panel
from .blind import ARMS

CRITERIA = [
    "mechanism",
    "rival",
    "source_scope",
    "revision",
    "falsifier",
    "uncertainty",
]


def forecasts(c, target, answers):
    h = c["history"]
    initial = 100 * (h["2026Q1"]["level"]["R"] / h["2025Q1"]["level"]["R"] - 1)
    actual = (
        100 * (target["level"]["R"] / h["2025Q2"]["level"]["R"] - 1) if target else None
    )
    numbers = {
        "zero": 0,
        "carry": initial,
        **{a: v["forecast"] if v else None for a, v in answers.items()},
    }
    losses = {
        a: abs(y - actual) if actual is not None and y is not None else None
        for a, y in numbers.items()
    }

    def sign(x):
        return int(x > 0) - int(x < 0)

    directions = {
        a: int(sign(y) == sign(actual))
        if actual is not None and y is not None
        else None
        for a, y in numbers.items()
    }
    return {
        "actual": actual,
        "estimates": numbers,
        "loss": losses,
        "direction": directions,
    }


def compare(root):
    budgets, stats = judging.reviews(root, True)
    replies, _ = judging.responses(root)
    votes, controls = judging.ballots(root)
    cases = panel(read(root / "cases.json"))
    targets = read(root / "targets.json")
    rows = []
    for k, c in cases.items():
        answers = {a: replies[a][k] for a in ARMS}
        row = {
            "id": k,
            "cik": c["cik"],
            "ticker": c["ticker"],
            "answers": answers,
            "ratings": votes[k],
            "points": {a: sum(sum(z[a]) for z in votes[k]) for a in ARMS},
            "forecast": forecasts(c, targets[c["cik"]], answers),
        }
        rows.append(row)
    out = {
        "n": len(rows),
        "controls": controls,
        "budgets": stats,
        "judge_inputs": [sum(b) for b in budgets],
        "rubric": {},
    }
    for a in ARMS:
        ratings = [v[a] for row in rows for v in row["ratings"]]
        criteria = dict(
            zip(CRITERIA, [sum(t) for t in zip(*ratings, strict=True)], strict=True)
        )
        out["rubric"][a] = {
            "criteria": criteria,
            "total": sum(criteria.values()),
            "maximum": 12 * len(rows),
            "perfect": sum(sum(z) == 6 for z in ratings),
            "agree_bits": sum(
                u == v
                for r in rows
                for u, v in zip(r["ratings"][0][a], r["ratings"][1][a], strict=True)
            ),
        }
    deltas = [r["points"]["assisted"] - r["points"]["direct"] for r in rows]
    out["primary"] = effect(deltas)
    out["primary"]["mean_flip_p"] = flip(deltas)
    out["per_judge"] = [
        signs(
            [
                sum(r["ratings"][j]["assisted"]) - sum(r["ratings"][j]["direct"])
                for r in rows
            ]
        )
        for j in range(2)
    ]
    out["forecast"] = {}
    for name in ("zero", "carry", *ARMS):
        losses = [
            r["forecast"]["loss"][name]
            for r in rows
            if r["forecast"]["loss"][name] is not None
        ]
        out["forecast"][name] = {
            "scored": len(losses),
            "mae": mean(losses) if losses else None,
            "median": median(losses) if losses else None,
            "direction_hits": sum(r["forecast"]["direction"][name] or 0 for r in rows),
        }
    gain = [
        r["forecast"]["loss"]["direct"] - r["forecast"]["loss"]["assisted"]
        for r in rows
        if all(r["forecast"]["loss"][a] is not None for a in ARMS)
    ]
    out["forecast"]["mae_reduction"] = effect(gain)
    if gain:
        out["forecast"]["mae_reduction"]["mean_flip_p"] = flip(gain)
    out["overlap"] = [
        sum(
            r["answers"]["direct"]["refs"][i] == r["answers"]["assisted"]["refs"][i]
            for r in rows
            if all(r["answers"].values())
        )
        for i in range(2)
    ]
    return out, rows


def summarize(runs):
    stats = Counter()
    for r in runs:
        stats["issuers"] += 1
        stats["queries"] += len(r["steps"])
        stats["with_lead"] += int(r["lead"] is not None)
        stats["held"] += int(r["lead"] is None)
        stats["with_interaction"] += int(
            any(
                abs(t[2]) > 1e-10
                for t in r["graph"]["sensitivity"]["model"]["interactions"]
            )
        )
        stats["scope_held"] += sum(bool(z.get("limit")) for z in r["steps"])
        stats["new_hypotheses"] += sum(len(z["new"]) for z in r["steps"])
        stats["new_terms"] += sum(
            v["driver"] not in LEXICON for v in r["hypotheses"].values()
        )
        stats["followup"] += sum(z["choice"]["idea"] is None for z in r["steps"])
        stats["with_revision"] += int(
            any(
                v["status"] == "challenged" and v["origin"] == "accounts"
                for v in r["hypotheses"].values()
            )
        )
        stats["with_conflict"] += int(
            any(v["status"] == "conflict" for v in r["hypotheses"].values())
        )
    return dict(stats)


def results(root):
    stamps = pipeline.locked(root)
    stamps["targets"] = digest((root / "targets.json").read_bytes())
    study, details = compare(root)
    cases = read(root / "cases.json")
    adaptive = [investigate(c) for c in cases]
    cross, held = diagnostics.cross_document(cases)
    frozen = [investigate(c, adaptive=False) for c in cases]
    changed = sum(
        [t["choice"]["question"] for t in a["steps"]]
        != [t["choice"]["question"] for t in f["steps"]]
        for a, f in zip(adaptive, frozen, strict=True)
    )
    return (
        {
            "seals": stamps,
            "screen": dict(Counter(r["status"] for r in read(root / "audit.json"))),
            "study": study,
            "sensitivity": diagnostics.sensitivity(details, panel(cases)),
            "dependence": diagnostics.dependence(),
            "cross_document": cross,
            "adaptive": summarize(adaptive),
            "fixed": summarize(frozen),
            "changed_queries": changed,
        },
        {
            "adaptive": adaptive,
            "fixed": frozen,
            "study": details,
            "cross_document": held,
        },
    )
