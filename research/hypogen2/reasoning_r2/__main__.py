"""Entry points for blind screening, sealing, assessment and offline replay."""

import argparse
import json
from pathlib import Path

from research_app.reasoning_rank import rank

from . import blind, cohort, packets, score, sources, transfer

HERE = Path(__file__).parent
REPO = HERE.parents[2]


def screen(root):
    slate, mentions = cohort.candidates(
        REPO, (root / "tickers.json").read_bytes(), (root / "universe.txt").read_bytes()
    )
    inputs, audit = sources.screen(root / "edgar", slate)
    for row in audit:
        row["strict"] = not any(row[k].encode() in mentions for k in ("ticker", "cik"))
    return inputs, audit


def verify(root, *, raw=False):
    if raw:
        inputs, audit = screen(root)
        if inputs != sources.read(root / "inputs.json") or audit != sources.read(
            root / "audit.json"
        ):
            raise ValueError("screened statements differ")
        if sources.adjudicate(root / "edgar", audit) != sources.read(
            root / "targets.json"
        ):
            raise ValueError("reported outcomes differ")
        if transfer.targets(root) != sources.read(root / "next_targets.json"):
            raise ValueError("Q3 reported outcomes differ")
    summary, details = score.run(root)
    if summary != sources.read(HERE / "summary.json") or details != sources.read(
        root / "details.json"
    ):
        raise ValueError("score mismatch")
    if transfer.study(root) != sources.read(HERE / "secondary.json"):
        raise ValueError("transfer evidence mismatch")
    return {"verified": True, "reextracted": raw, "issuers": len(details)}


def execute(action, root):
    if action == "rank":
        return rank(sources.read(root))
    if action == "prepare":
        inputs, audit = screen(root)
        sources.put(root / "inputs.json", inputs)
        sources.put(root / "audit.json", audit)
        return {"packet_lengths": packets.build(root)}
    if action == "mask":
        return blind.mask(root)
    if action == "seal":
        blind.collect(root, freeze=True)
        return {"ballots": sources.digest((root / "ballot_lock.json").read_bytes())}
    if action == "open":
        summary, details = score.run(root, open_targets=True)
        sources.put(root / "details.json", details)
        return summary
    if action == "freeze-transfer":
        transfer.freeze(root)
        return transfer.seal(root)
    if action == "open-transfer":
        return transfer.study(root, open_targets=True)
    return verify(root, raw=action == "verify-raw")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "action",
        choices=[
            "rank",
            "prepare",
            "mask",
            "seal",
            "open",
            "freeze-transfer",
            "open-transfer",
            "verify",
            "verify-raw",
        ],
    )
    p.add_argument("path", type=Path)
    args = p.parse_args()
    print(
        json.dumps(
            execute(args.action, args.path),
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        )
    )
