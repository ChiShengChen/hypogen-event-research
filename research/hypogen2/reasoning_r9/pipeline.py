"""Rebuild packets, audit seals, rescore both panels, and verify the published aggregates."""

from pathlib import Path

from research.hypogen2.reasoning_r2.sources import digest, put, read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research.hypogen2.reasoning_r6.pipeline import receipt
from research.hypogen2.reasoning_r7.archive import outcomes
from research_app import mechanism_distribution

from . import evaluation, historical, packets, review, worlds

HERE = Path(__file__).resolve().parent
ANCHOR = "5d45e4351731bfdc253b78ddf1f4eb7647a98013ed0abf49456d592170ffd7c4"
FINAL = "4368f9d375442dc1f3e1f63377786b1c8e3f4072d47d86a202e2a1396d000f9b"
SEALS = {
    "inputs.sha256": [
        "PROTOCOL.md",
        "engine.json",
        "cases.json",
        "pool.json",
        "audit.json",
        "captures.log",
        "seed",
        "secret.json",
        "problems.json",
        *[f"w0{i}.txt" for i in range(4)],
    ],
    "first.sha256": ["inputs.sha256", *[f"a0{i}.json" for i in range(4)]],
    "turn.sha256": ["first.sha256", *[f"w1{i}.txt" for i in range(4)]],
    "answers.sha256": ["turn.sha256", *[f"a1{i}.json" for i in range(4)]],
    "review.sha256": [
        "answers.sha256",
        *[f"j{j}{i}.txt" for j in range(2) for i in range(8)],
    ],
    "final.sha256": ["review.sha256", "votes0.json", "votes1.json"],
}


def check(root):
    seals = {n: receipt(root, n, fs, True) for n, fs in SEALS.items()}
    if seals["inputs.sha256"] != ANCHOR or seals["final.sha256"] != FINAL:
        raise ValueError("unrecognized study")
    if (root / "PROTOCOL.md").read_bytes() != (HERE / "PROTOCOL.md").read_bytes():
        raise ValueError("changed protocol")
    paths = [Path(m.__file__) for m in (mechanism_distribution, packets, worlds)]
    require_same({p.name: digest(p.read_bytes()) for p in paths}, root / "engine.json")
    return seals


def run(root, verify=True):
    root = Path(root)
    seals = check(root)
    seed = int((root / "seed").read_text())
    public, hidden = worlds.make(seed)
    require_same(public, root / "problems.json")
    require_same(hidden, root / "secret.json")
    costs = [packets.packets(root, n, True) for n in range(2)]
    arms, stats = review.responses(root)
    lengths = review.packets(root, arms, True)
    votes, checks = review.ballots(root, arms)
    rows = historical.prepare(read(root / "cases.json"))
    selected = {r["cik"] for r in rows}
    targets = outcomes(
        root, [r for r in read(root / "audit.json") if r["cik"] in selected]
    )
    transfer, blind = historical.score(rows, targets, arms, votes)
    synthetic = evaluation.controlled(public, hidden, arms, votes)
    detail = {
        "controlled": synthetic,
        "historical": rows,
        "blind": blind,
        "answers": arms,
        "ratings": votes,
    }
    for n, v in [("targets", targets), ("details", detail)]:
        path = root / (n + ".json")
        if verify:
            require_same(v, path)
        else:
            put(path, v)
    result = {
        "seals": seals,
        "digests": {
            n: digest((root / n).read_bytes()) for n in ("targets.json", "details.json")
        },
        "budgets": stats,
        "inputs": costs,
        "reviews": lengths,
        "controls": checks,
        "controlled": evaluation.compare(synthetic),
        "historical": transfer,
        "grid": evaluation.grid([seed]),
        "repeat": evaluation.grid(range(9000, 9100)),
    }
    if verify:
        require_same(result, root / "summary.json")
        require_same(result, HERE / "summary.json")
    else:
        put(root / "summary.json", result)
    return result


def full(root):
    from statistics import median

    from . import challenge, stress

    root = Path(root)
    result = run(root, True)
    extra = challenge.run(root / "b")
    require_same(extra, root / "b" / "summary.json")
    require_same(extra, HERE / "extension.json")
    labeled = [
        r for r in read(root / "details.json")["historical"] if r["actual"] is not None
    ]
    worst = max(labeled, key=lambda r: r["metrics"]["mae"])
    # Post-hoc, same deleted case for each predictor. Retain every target in primary results.
    sensitivity = {}
    for k in ("model", "carry", "zero"):
        errors = [r["metrics"]["mae"] if k == "model" else r[k] for r in labeled]
        loss = errors[labeled.index(worst)]
        sensitivity[k] = {
            "median_abs": median(errors),
            "largest_model_case_share": loss / sum(errors),
            "mae_without_same_case": (sum(errors) - loss) / (len(errors) - 1),
        }
    risks = stress.run()
    require_same(risks, HERE / "stress.json")
    require_same(sensitivity, HERE / "sensitivity.json")
    return {
        "original": result,
        "extension": extra,
        "post_hoc": sensitivity,
        "stress": risks,
    }
