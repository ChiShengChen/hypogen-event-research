"""Reconstruct sealed packets and ballots before evaluating any held-out target."""

from collections import Counter
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research.hypogen2.reasoning_r7.archive import outcomes

from . import evaluation, judging, lock, packets, policies

START = "b332667aed1828dd503e1e2c5748b6bc3ffb1450a4b8cccca5f9b8679cc03763"
END = "28d4840f9d780c5e03b16c5ddc270c22af829955f97864f06ee705717d3cb463"


def validate(root):
    start, c0 = lock.prepare(root, True)
    if start != START:
        raise ValueError("changed campaign")
    next1, c1 = lock.stage(root, 1)
    next2, c2 = lock.stage(root, 2)
    review, cj = judging.prepare(root)
    end, checks, votes = judging.finish(root)
    if end != END:
        raise ValueError("changed responses or ballots")
    answers, costs = packets.prior(root, 3)
    return (
        answers,
        votes,
        {
            "seals": [start, next1, next2, review, end],
            "controls": checks,
            "packet_tokens": [c0, c1, c2],
            "judge_tokens": cj,
            "budgets": costs,
        },
    )


def save(root, name, obj, verify):
    path = root / name
    if verify:
        require_same(obj, path)
    else:
        put(path, obj)
    return digest(path.read_bytes())


def run(root, verify=True):
    root = Path(root)
    answers, votes, trial = validate(root)
    cases, hidden, issuers, audit = [
        read(root / f"{name}.json") for name in ("public", "secret", "issuers", "audit")
    ]
    machines = {k: policies.machine(c, hidden[k]) for k, c in cases.items()}
    writers = {
        k: evaluation.trace(k, answers, votes, c, hidden[k]) for k, c in cases.items()
    }
    predictions = {k: evaluation.program(c) for k, c in issuers.items()}
    observations = outcomes(root, audit)
    targets = {k: observations[c["cik"]] for k, c in issuers.items()}
    research = {}
    for k, c in issuers.items():
        y = evaluation.target(c, targets[k])
        predictions[k]["target"] = y
        if k in votes:
            research[k] = evaluation.trace(k, answers, votes, c, y=y)
    details = {
        "machines": machines,
        "sim": writers,
        "predictions": predictions,
        "real": research,
    }
    report = {
        **trial,
        "targets": save(root, "targets.json", targets, verify),
        "details": save(root, "details.json", details, verify),
        "screen": dict(Counter(x["status"] for x in audit)),
        "simulation": evaluation.paired(list(writers.values())),
        "by_design": {
            g: {
                a: policies.avg(
                    row[a]["score"]["rate"]
                    for k, row in writers.items()
                    if hidden[k]["graph"] == g
                )
                for a in packets.ARMS
            }
            for g in policies.GRAPHS
        },
        "program": policies.aggregate(list(machines.values())),
        "issuers": evaluation.paired(list(research.values())),
        "agent_targets": sum(targets[k] is not None for k in research),
        "panel": evaluation.transfer(list(predictions.values())),
        "panel_subset": evaluation.transfer([predictions[k] for k in research]),
        "repeat": policies.repeat(),
    }
    save(root, "summary.json", report, verify)
    if verify:
        require_same(report, lock.HERE / "summary.json")
    return report
