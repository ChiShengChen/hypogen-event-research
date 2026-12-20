"""Command line for packet evaluation and private reproduction."""

import argparse
import json
from pathlib import Path

from . import blind, experiment, filings, lab, outlooks, policy


def reproduce(root):
    from contextlib import redirect_stdout
    from sys import stderr

    from research.hypogen2.evidence_replay.verify import verify

    with redirect_stdout(stderr):
        verify(root / "evaluation", root / "ir/index.json")
    rows = blind.read(root / "evaluation/scored.json")
    us = filings.evaluate(root / "us", root / "us_results.json")
    tw, receipts = outlooks.scan(root / "ir")
    blind.save(root / "tw_results.json", receipts)
    blind.save(root / "decisions.json", policy.panel_replay(rows))
    return {
        "blind": blind.score(root / "blind"),
        "financial": experiment.study(root / "blind"),
        "filing_retrieval": us,
        "quarterly_sources": tw,
        "lookups": policy.summarize(rows),
        "study_hashes": {
            p.name: blind.digest(p)
            for p in [
                root / "blind/frozen.json",
                root / "blind/review1.json",
                root / "blind/review2.json",
                root / "blind/votes1.json",
                root / "blind/votes2.json",
                root / "us/manifest.json",
                Path(__file__).with_name("PROTOCOL.md"),
            ]
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "study", "reproduce", "sec"))
    parser.add_argument("path", nargs="?", type=Path)
    args = parser.parse_args()
    if args.action != "study" and not args.path:
        parser.error("packet or archive path required")
    if args.action == "study":
        output = experiment.study()
    elif args.action == "sec":
        from research_app.filing_discovery import discover, sec_reader

        output = discover(blind.read(args.path), sec_reader())
    elif args.action == "run":
        output = lab.run(blind.read(args.path), args.path.parent)
    else:
        output = reproduce(args.path)
    print(json.dumps(output, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
