"""Recompute each sealed stage from the snapshots, then unblind the outcomes."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research.hypogen2.reasoning_r6.pipeline import receipt

from . import archive, judging

HERE = Path(__file__).resolve().parent
SEALS = {
    "inputs.sha256": [
        "PROTOCOL.md",
        "audit.json",
        "r3audit.json",
        "r4audit.json",
        "r5audit.json",
        "r6audit.json",
        "previous.json",
        "tickers.json",
        "captures.log",
        "slate.json",
        "cases.json",
        *[f"w0{i}.txt" for i in range(4)],
    ],
    "turn1.sha256": [
        "inputs.sha256",
        *[f"a0{i}.json" for i in range(4)],
        *[f"w1{i}.txt" for i in range(4)],
    ],
    "turn2.sha256": [
        "turn1.sha256",
        *[f"a1{i}.json" for i in range(4)],
        *[f"w2{i}.txt" for i in range(4)],
    ],
    "answers.sha256": [
        "turn2.sha256",
        *[f"a2{i}.json" for i in range(4)],
        *[f"judge{j}{i}.txt" for j in range(2) for i in range(3)],
    ],
    "final.sha256": ["answers.sha256", "votes0.json", "votes1.json"],
}


def locked(root):
    if (root / "PROTOCOL.md").read_bytes() != (HERE / "PROTOCOL.md").read_bytes():
        raise ValueError("changed protocol")
    stamps = {k: receipt(root, k, v, True) for k, v in SEALS.items()}
    if (
        stamps["final.sha256"]
        != "cc93d578480845f687b89254d54284e0dfc773d1634d8619873985576bf58396"
    ):
        raise ValueError("different blinded run")
    return stamps


def reveal(root, verify=False):
    locked(root)
    judging.reviews(root, True)
    judging.ballots(root)
    if verify:
        audit, cases = archive.screen(root)
        require_same(audit, root / "audit.json")
        require_same(cases, root / "cases.json")
    else:
        audit = read(root / "audit.json")
    targets = archive.outcomes(root, audit)
    if verify:
        require_same(targets, root / "targets.json")
    else:
        put(root / "targets.json", targets)
    return digest((root / "targets.json").read_bytes())
