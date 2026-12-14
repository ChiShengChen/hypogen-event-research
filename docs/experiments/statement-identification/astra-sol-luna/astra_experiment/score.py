"""Offline scoring from archived model receipts, using PR 89's original metrics."""

from collections import Counter
from datetime import date
from pathlib import Path
from statistics import mean
from unittest.mock import patch

from astra_experiment.run import GENERATORS, PANEL, run
from research import identification as spec, identification_audit as audit
from research.counterfactual_run import write_once
from research.statement_evaluation import read, write_csv

ROOT = Path(__file__).parent / "records"
OLD = Path("docs/experiments/statement-identification/joint")


def assess(g, raw, votes, cases, plan):
    ballots, checks, paths, locked = [], [], [], {}
    for c in cases:
        key = c.issuer
        passed = {}
        for j in PANEL:
            order = plan["order"][f"{key}-{j}"]
            duo = [votes[f"{g}-{key}-{j}-{i}"] for i in (0, 1)]
            winner, passed[j] = audit.decode(order, duo)
            ballots.append(
                dict(
                    issuer=key,
                    judge=j,
                    left_first=order[0],
                    first=duo[0]["choice"],
                    swap=duo[1]["choice"],
                    winner=winner,
                    reason=duo[0]["reason"],
                    swap_reason=duo[1]["reason"],
                )
            )
        locked[key] = {}
        for m in spec.ARMS:
            locked[key][m] = {}
            for s in spec.STANCES:
                answer = raw[key][m][s]
                gr = audit.group(c, answer)
                gr.update({j: gr["structural"] and passed[j][m][s] for j in PANEL})
                gr["strict"] = all(gr[j] for j in PANEL)
                locked[key][m][s] = gr
                base = dict(issuer=key, method=m, stance=s)
                checks.append(base | {k: v for k, v in gr.items() if k != "records"})
                for rec, item in zip(gr["records"], answer["paths"], strict=True):
                    paths.append(
                        base | {"rank": rec["rank"], "error": rec["error"]} | item
                    )
    return locked, ballots, checks, paths


def score(root=ROOT):
    raw, votes, plan = run(root, limit=0)
    cases = spec.cases()
    assert (
        len(cases) == 8
        and len(votes) == 64
        and len(list((root / "calls").glob("*.json"))) == 96
    )
    for j in PANEL:
        assert Counter(plan["order"][f"{c.issuer}-{j}"][0] for c in cases) == {
            "direct": 4,
            "contrast": 4,
        }
    audit_data = {g: assess(g, raw[g], votes, cases, plan) for g in GENERATORS}
    for g, (locked, *_) in audit_data.items():
        write_once(root / g / "checked.json", locked)
    # No access to financial outcomes until checks on both generators are locked.
    actuals = [audit.Outcome.model_validate(o) for o in read(audit.RESULTS)]
    by_key = {o.issuer: o for o in actuals}
    assert len(by_key) == len(actuals) == len(cases)
    outcomes = {
        c.issuer: audit.settle(c, by_key[c.issuer], date(2026, 12, 14)) for c in cases
    }
    assert outcomes == read(OLD / "outcomes.json") and all(
        o["status"] == "resolved" for o in outcomes.values()
    )
    write_once(root / "outcomes.json", outcomes)
    results = {}
    for g, (locked, ballots, checks, paths) in audit_data.items():
        rows = []
        for key, arms in locked.items():
            o = outcomes[key]
            for m, gs in arms.items():
                a = raw[g][key][m]
                rows.append(
                    dict(
                        issuer=key,
                        method=m,
                        valid=sum(v["valid"] for v in gs.values()),
                        forecast=a["forecast"],
                        strict_rate=mean(v["strict"] for v in gs.values()),
                        structural_rate=mean(v["structural"] for v in gs.values()),
                        status=o["status"],
                        signature=o["signature"],
                        **audit.score_prediction(a, gs, o),
                    )
                )
        with patch.object(audit, "JUDGES", PANEL):
            summary = audit.summarize(cases, rows, checks, ballots)
        if g == "Terra":
            old = read(OLD / "summary.json")
            assert summary["preference"]["Sol"] == old["preference"]["Sol"]
            for m in spec.ARMS:
                for field in (
                    "valid_paths",
                    "structural",
                    "Sol",
                    "top_credit",
                    "preselected_first",
                    "joint_credit",
                    "rps",
                    "matches",
                ):
                    assert summary["methods"][m][field] == old["methods"][m][field]
        results[g] = summary
        write_once(root / g / "events.json", {"rows": rows})
        for name, table in (
            ("events", rows),
            ("ballots", ballots),
            ("pairs", checks),
            ("paths", paths),
        ):
            write_csv(root / g / (name + ".csv"), table)
    write_once(root / "summary.json", results)
    return results


if __name__ == "__main__":
    for g, s in score().items():
        print(g, s["preference"])
        for m, d in s["methods"].items():
            print(m, d)
        print(s["delta"])
