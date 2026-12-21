"""Verify all inputs before loading labels for scoring. No model or network required."""

from collections import Counter
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.mechanism_revision import investigate

from . import evaluation, lock, packets, review

START = "4b5a3584c9f121f943723c2546b38e8a3950c69a44cf891e28a37e060a0f2d21"
END = "badca7a852666dad2c5a4273495eff703848f240a3fd7ecad59dccfe939e68ab"


def stable(value):
    if isinstance(value, float):
        return round(value, 7) or 0.0
    if isinstance(value, dict):
        return {k: stable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [stable(v) for v in value]
    return value


def study(root, verify=True):
    root = Path(root)
    start, cost0 = lock.prepare(root)
    if start != START:
        raise ValueError("different input archive")
    turn, cost1 = lock.update(root)
    judge, cost2 = review.prepare(root)
    end, checks, votes = review.finish(root)
    if end != END:
        raise ValueError("different response archive")
    (a, s0), (b, s1) = [packets.parse(root, i) for i in range(2)]
    truth = read(root / "secret.json")
    public = read(root / "public.json")
    trials = read(root / "trials.json")
    before, rs0 = evaluation.phase(truth, a)
    after, rs1 = evaluation.phase(truth, b, votes)
    change = evaluation.transitions(rs0, rs1)
    runs = {k: stable(investigate(x, trials[k])) for k, x in public.items()}
    detail = {
        "before": rs0,
        "after": rs1,
        "first": a,
        "second": b,
        "votes": votes,
        "machine": runs,
    }
    by_kind = {}
    for name in evaluation.KINDS:
        rows = [v for k, v in runs.items() if truth[k]["regime"] == name]
        by_kind[name] = {
            "n": len(rows),
            "rejected": sum(bool(v["certificate"]) for v in rows),
        }
    refutation = {
        "strata": by_kind,
        "lengths": dict(
            Counter(
                str(len(v["certificate"]["rows"]))
                for v in runs.values()
                if v["certificate"]
            )
        ),
        "deferred": sum(v["revised_leader"] is None for v in runs.values()),
    }
    path = root / "details.json"
    if verify:
        require_same(detail, path)
    else:
        put(path, detail)
    return {
        "seals": [start, turn, judge, end],
        "details": digest(path.read_bytes()),
        "inputs": [cost0, cost1, cost2],
        "controls": checks,
        "budgets": [s0, s1],
        "first": before,
        "final": after,
        "transitions": change,
        "post_hoc_refutation": refutation,
        "machine": evaluation.ablate([int((root / "seed").read_text())]),
    }


def run(root, verify=True):
    from .stress import robustness

    root = Path(root)
    trial = study(root, verify)
    result = {
        **trial,
        "repeat": evaluation.ablate(range(10000, 10050)),
        "post_hoc_stress": robustness(),
    }
    if verify:
        require_same(result, root / "summary.json")
        require_same(result, lock.HERE / "summary.json")
    else:
        put(root / "summary.json", result)
    return result


def consistency_check(root, verify=True):
    """Post-hoc diagnostic using just the numeric answers, never the hidden outcome."""
    from research_app.mechanism_revision import consistency

    answers = packets.parse(root, 1)[0]
    flags = {
        a: {
            k: stable(consistency(r[5], r[6], r[3] / 100, r[7] / 100))
            for k, r in cases.items()
            if r
        }
        for a, cases in answers.items()
    }
    stats = {
        a: {
            "n": len(rows),
            "opposite": sum(v["direction_disagrees"] for v in rows.values()),
            "mean_gap": evaluation.avg(v["gap"] for v in rows.values()),
        }
        for a, rows in flags.items()
    }
    if verify:
        require_same(flags, root / "consistency.json")
        require_same(stats, lock.HERE / "consistency.json")
    else:
        put(root / "consistency.json", flags)
    return stats
