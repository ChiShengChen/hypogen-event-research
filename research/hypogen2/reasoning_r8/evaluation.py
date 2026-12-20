"""Process coverage, an enumerated design experiment and blind outcomes stay separate."""

from collections import Counter
from statistics import mean, median

from research.hypogen2.reasoning_r2.score import effect
from research.hypogen2.reasoning_r3.score import flip
from research.hypogen2.reasoning_r7.diagnostics import sensitivity
from research.hypogen2.reasoning_r7.score import forecasts
from research_app.mechanism_study import research
from research_app.mechanism_tests import Probe, design, entropy, plan
from research_app.research_loop import signals

from .archive import END
from .blind import ARMS, BATCHES, panel

CRITERIA = ("mechanism", "rival", "scope", "external", "test", "revision")


def study(cases, targets, answers, votes, checks, stats, judges):
    rows = []
    group = panel(cases)
    for k, c in group.items():
        pair = {a: answers[a][k] for a in ARMS}
        scores = {a: sum(sum(z[a]) for z in votes[k]) for a in ARMS}
        rows.append(
            {
                "id": k,
                "ticker": c["ticker"],
                "cik": c["cik"],
                "answers": pair,
                "ratings": votes[k],
                "points": scores,
                "forecast": forecasts(c, targets[c["cik"]], pair),
            }
        )
    out = {
        "n": len(rows),
        "controls": checks,
        "judge_inputs": list(map(sum, judges)),
        "budgets": stats,
        "rubric": {},
        "forecast": {},
    }
    for a in ARMS:
        values = [v[a] for r in rows for v in r["ratings"]]
        out["rubric"][a] = {
            "criteria": dict(
                zip(CRITERIA, map(sum, zip(*values, strict=True)), strict=True)
            ),
            "total": sum(map(sum, values)),
            "maximum": 12 * len(rows),
            "perfect": sum(sum(z) == 6 for z in values),
            "agree_bits": sum(
                u == v
                for r in rows
                for u, v in zip(*(j[a] for j in r["ratings"]), strict=True)
            ),
        }
        for measure in ("input", "output", "valid"):
            out["rubric"][a][measure] = [
                sum(s[measure][i] for i, (arm, _) in enumerate(BATCHES) if arm == a)
                for s in stats
            ]
        out["rubric"][a]["external_read"] = sum(
            bool(x and x["X"]) for x in answers[a].values()
        )
    diffs = [r["points"]["assisted"] - r["points"]["direct"] for r in rows]
    out["primary"] = dict(**effect(diffs), mean_flip_p=flip(diffs))
    out["per_judge"] = [
        sum(
            sum(v["assisted"]) - sum(v["direct"])
            for v in [r["ratings"][j] for r in rows]
        )
        for j in range(2)
    ]
    out["shared_nonempty"] = [
        sum(
            r["answers"]["direct"]["refs"][i] is not None
            and r["answers"]["direct"]["refs"][i] == r["answers"]["assisted"]["refs"][i]
            for r in rows
            if all(r["answers"].values())
        )
        for i in range(3)
    ]
    for a in ("zero", "carry", *ARMS):
        fs = [r["forecast"] for r in rows if r["forecast"]["loss"][a] is not None]
        losses = [f["loss"][a] for f in fs]
        out["forecast"][a] = {
            "scored": len(fs),
            "mae": mean(losses) if fs else None,
            "median": median(losses) if fs else None,
            "direction_hits": sum(f["direction"][a] for f in fs),
        }
    delta = [
        r["forecast"]["loss"]["direct"] - r["forecast"]["loss"]["assisted"]
        for r in rows
        if all(r["forecast"]["loss"][k] is not None for k in ARMS)
    ]
    out["forecast"]["mae_reduction"] = effect(delta)
    if delta:
        out["leave_one_out_gain"] = (
            [
                (sum(delta) - extreme) / (len(delta) - 1)
                for extreme in (max(delta), min(delta))
            ]
            if len(delta) > 1
            else None
        )
        out["forecast"]["mae_reduction"]["mean_flip_p"] = flip(delta)
    out["sensitivity"] = sensitivity(rows, group) if len(delta) > 3 else {}
    return out, rows


def replay(cases, pool):
    rows = []
    for c in cases:
        row = {"ticker": c["ticker"], "cik": c["cik"]}
        for mode in ("fixed", "active"):
            row[mode] = research(c, cases + pool, cutoff=END, mode=mode)
        rows.append(row)
    stats = {}
    for mode in ("fixed", "active"):
        runs = [z[mode] for z in rows]
        stats[mode] = {
            "issuers": len(rows),
            "readings": sum(u["readings"] for u in runs),
            "audit_reasons": dict(
                Counter(x["review"]["reason"] for x in runs if x["context"]["axes"])
            ),
            "context": dict(Counter(x["context"]["status"] for x in runs)),
            "sic_digits": dict(
                Counter(
                    str(x["external"]["level"] if x["external"] else 0) for x in runs
                )
            ),
            "matched_second": sum(t["second"]["matched"] for t in runs),
            "novel_signed_axis": sum(
                any(
                    d and signals(t["first"]["quote"]).get(k) != d
                    for k, d in signals(t["second"]["quote"]).items()
                )
                for t in runs
            ),
        }
    stats["changed_second"] = sum(
        r["active"]["second"]["id"] != r["fixed"]["second"]["id"] for r in rows
    )
    stats["paths"] = dict(Counter(r["active"]["pair"]["path"] or "flat" for r in rows))
    return stats, rows


def experiment():
    """Exact expectation under stated priors and likelihoods across two reads."""
    tests = [
        Probe("units", (0.87, 0.15, 0.18), 0.85),
        Probe("price", (0.16, 0.84, 0.14), 0.8),
        Probe("scope", (0.12, 0.22, 0.94), 0.8),
    ]
    prior = (0.45, 0.35, 0.2)

    def run(active, fixed=None):
        stats = Counter()

        def visit(prob, p, used):
            if len(used) == 2:
                stats["accuracy"] += prob * max(p)
                stats["entropy"] += prob * entropy(p)
                stats["mass"] += prob
                return
            if active in ("top1", "information"):
                key = design(p, tests, 2 - len(used), goal=active, used=used)["name"]
            else:
                key = plan(p, tests, used)[0]["name"] if active else fixed[len(used)]
            t = next(x for x in tests if x.name == key)
            for _, mass, post in t.branches(p):
                visit(prob * mass, post, used + [key])

        visit(1.0, prior, [])
        return dict(stats)

    return {
        "optimal_top1": run("top1"),
        "optimal_information": run("information"),
        "greedy": run(True),
        "fixed": {
            a.name + "+" + b.name: run(False, [a.name, b.name])
            for i, a in enumerate(tests)
            for b in tests[i + 1 :]
        },
    }
