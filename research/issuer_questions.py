"""Exploratory question substitution on the six complete one-bit replays."""

import csv
from collections import defaultdict
from research.issuer_transfer import ROOT, LABELS, QUESTIONS, METHODS
from research.decision_utility import save
from research.issuer_report import read


def substitute(q):
    if q not in QUESTIONS:
        raise ValueError(q)
    return f"abs({q[0]}) >= B" if q in ("P > 0", "M > 0") else q


def previous():
    path = ROOT.parent / "decision-utility"
    with (path / "matrix.csv").open() as f:
        matrix = {(r["id"], r["question"]): r for r in csv.DictReader(f)}
    with (path / "outcomes.csv").open() as f:
        for a in csv.DictReader(f):
            if a["policy"] != "astra" or a["cue"] != "none":
                continue
            b = matrix[a["id"], substitute(a["question"])]
            yield dict(
                cohort=a["source"],
                id=a["id"],
                native=a["question"],
                substitute=b["question"],
                before_hit=a["hit"],
                after_hit=b["hit"],
            )


def run():
    index = defaultdict(dict)
    for r in read("matrix"):
        index[r["id"], r["cue"]][r["question"]] = r
    policies = defaultdict(dict)
    for r in read("outcomes"):
        policies[r["id"], r["cue"]][r["method"]] = r
    assert all(set(group) == set(QUESTIONS) for group in index.values())
    switches = []
    for k, s in index.items():
        a = policies[k]["astra"]
        q = a["question"]
        replace = q in ("P > 0", "M > 0")
        b = s[substitute(q)]
        switches.append(
            dict(
                id=a["id"],
                issuer=a["issuer"],
                cue=a["cue"],
                followed=a["followed"],
                switched=a["switched"],
                native=q,
                substitute=b["question"],
                changed=int(replace),
                first=a["first"],
                actual=a["actual"],
                before=a["top"],
                after=b["top"],
                before_hit=a["hit"],
                after_hit=b["hit"],
                before_receipt=a["receipt"],
                after_receipt=b["receipt"],
                item=b["item"],
            )
        )
    save(ROOT / "substitutions.csv", switches)
    contrasts = []
    for issuer in ("all", *LABELS):
        for name in ("all", "followed", "switched", "none"):
            obs = [
                r
                for r in switches
                if (issuer == "all" or r["issuer"] == issuer)
                and (
                    name == "all"
                    or (r["cue"] == "none" if name == "none" else r[name] == "1")
                )
            ]
            if not obs:
                continue
            keys = [(r["id"], r["cue"]) for r in obs]
            for q in QUESTIONS + ["native", "sign_to_magnitude"]:
                row = (
                    [index[k][q] for k in keys]
                    if q in QUESTIONS
                    else [
                        index[r["id"], r["cue"]][
                            r["native" if q == "native" else "substitute"]
                        ]
                        for r in obs
                    ]
                )
                delta = [
                    int(a["hit"]) - int(b["before_hit"])
                    for a, b in zip(row, obs, strict=True)
                ]
                contrasts.append(
                    dict(
                        issuer=issuer,
                        group=name,
                        strategy=q,
                        n=len(obs),
                        hit=sum(int(a["hit"]) for a in row),
                        wins=delta.count(1),
                        losses=delta.count(-1),
                        changed=sum(
                            a["question"] != b["native"]
                            for a, b in zip(row, obs, strict=True)
                        ),
                        **{
                            m
                            + "_sign": sum(
                                policies[k][m]["question"] in ("P > 0", "M > 0")
                                for k in keys
                            )
                            for m in METHODS
                        },
                    )
                )
    save(ROOT / "question_summary.csv", contrasts)
    keys = ("id", "native", "substitute", "before_hit", "after_hit")
    combined = list(previous()) + [
        dict(cohort="transfer", **{k: r[k] for k in keys})
        for r in switches
        if r["cue"] == "none"
    ]
    save(ROOT / "neutral_comparison.csv", combined)


if __name__ == "__main__":
    run()
