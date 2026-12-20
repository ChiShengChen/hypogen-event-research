"""Integrity-bound retrospective replay. No live agent or network needed."""

from collections import Counter
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research.hypogen2.reasoning_r6.pipeline import receipt
from research.hypogen2.reasoning_r7.archive import outcomes

from . import archive, blind, evaluation, judging, links
from .cohort import LOCKS

HERE = Path(__file__).resolve().parent
SEALS = {
    "inputs.sha256": [
        "PROTOCOL.md",
        *LOCKS,
        "slate.json",
        "first.json",
        "cases.json",
        *[f"w0{i}.txt" for i in range(4)],
    ],
    "turn.sha256": [
        "inputs.sha256",
        "captures.log",
        "pool.json",
        "audit.json",
        *[f"a0{i}.json" for i in range(4)],
        *[f"w1{i}.txt" for i in range(4)],
    ],
    "answers.sha256": [
        "turn.sha256",
        *[f"a1{i}.json" for i in range(4)],
        *[f"judge{j}{i}.txt" for j in range(2) for i in range(6)],
    ],
    "final.sha256": ["answers.sha256", "votes0.json", "votes1.json"],
}


def locked(root):
    seals = {k: receipt(root, k, v, True) for k, v in SEALS.items()}
    if (
        seals["final.sha256"]
        != "870686741877f7ddae0a0e2a0dd227ca9dd1c7490d83ca5fcc8e539ad7b55968"
    ):
        raise ValueError("wrong run")
    if (root / "PROTOCOL.md").read_bytes() != (HERE / "PROTOCOL.md").read_bytes():
        raise ValueError("protocol mismatch")
    return seals


def run(root, *, verify=True):
    seals = locked(root)
    if verify:
        audit, cases, pool = archive.screen(root)
        for k, v in [
            ("audit", audit),
            ("cases", cases),
            ("pool", pool),
            ("first", audit[:200]),
        ]:
            require_same(v, root / (k + ".json"))
    else:
        audit, cases, pool = (
            read(root / (k + ".json")) for k in ("audit", "cases", "pool")
        )
    answers, stats = blind.responses(root)
    judges, _ = judging.reviews(root, True, prepared=(answers, stats))
    votes, checks = judging.ballots(root, answers)
    selected = {v["cik"] for v in blind.panel(cases).values()}
    targets = outcomes(root, [r for r in audit if r["cik"] in selected])
    scores, trial = evaluation.study(
        cases, targets, answers, votes, checks, stats, judges
    )
    processes, runs = evaluation.replay(cases, pool)
    reviewed = links.inspect(root, cases, pool)
    parts = reviewed["decomposition"]
    probe = {
        "firms": len(parts),
        "market": links.external_reference(root, parts),
        "consistent": sum(r["consistent"] for r in parts),
        "larger_price": sum(r["larger_price_component"] for r in parts),
        "volume_down": sum(r["quantity_delta"] < 0 for r in parts),
        "links": len(reviewed["links"]),
        "link_deferred": sum(x["decision"] == "defer" for x in reviewed["links"]),
    }
    detail = {"study": trial, "process": runs, "review": reviewed}
    for name, v in [("targets", targets), ("details", detail)]:
        (
            require_same(v, root / (name + ".json"))
            if verify
            else put(root / (name + ".json"), v)
        )
    summary = {
        "seals": seals,
        "targets": digest((root / "targets.json").read_bytes()),
        "screen": {
            k: dict(Counter(x["status"] for x in audit if x["focal"] == v))
            for k, v in [("focal", True), ("comparison", False)]
        },
        "passages": [sum(len(x["passages"]) for x in xs) for xs in (cases, pool)],
        "process": processes,
        "study": scores,
        "design": evaluation.experiment(),
        "exploratory": probe,
    }
    if verify:
        require_same(summary, root / "summary.json")
        require_same(summary, HERE / "summary.json")
    else:
        put(root / "summary.json", summary)
    return summary
