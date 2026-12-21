"""Rebuild delivered materials and check all receipts before computing scores."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3.pipeline import require_same

from . import evaluation, judging, lock, packets, policies

START = "2915dd27c0e50050cf260977b2d5915ca8c751eb984e7a52aee7c56f8cec4cd1"
END = "aa901d83010927c26839a82df13cac74987d5f5aa45fb84c175b6fe1bf9f8174"


def validate(root):
    waves = [lock.stage(root, t) for t in range(4)]
    judge, costs = judging.prepare(root)
    end, checks, votes = judging.finish(root)
    if waves[0][0] != START or end != END:
        raise ValueError("changed campaign or ballot")
    work, stats = packets.replay(root, 4)
    return (
        work,
        votes,
        {
            "seals": [x[0] for x in waves] + [judge, end],
            "controls": checks,
            "budgets": stats,
            "inputs": [x[1][0] for x in waves],
            "judge_inputs": costs,
        },
    )


def save(root, name, value, verify):
    path = root / name
    if verify:
        require_same(value, path)
    else:
        put(path, value)
    return digest(path.read_bytes())


def run(root, verify=True):
    root = Path(root)
    work, votes, panel = validate(root)
    obs, hidden = [read(root / f"{n}.json") for n in ("public", "secret")]
    participants = {
        k: {
            a: evaluation.assess(x, hidden[k], work[a][k], [v[a] for v in votes[k]])
            for a in packets.ARMS
        }
        for k, x in obs.items()
    }
    machine = {k: policies.simulate(x, hidden[k]) for k, x in obs.items()}
    summary = {
        **panel,
        "details": save(
            root, "details.json", {"writers": participants, "machine": machine}, verify
        ),
        "paired": evaluation.summarize(list(participants.values())),
        "program": policies.aggregate(list(machine.values())),
        "repeat": policies.repeat(),
    }
    save(root, "summary.json", summary, verify)
    if verify:
        require_same(summary, lock.HERE / "summary.json")
    return summary
