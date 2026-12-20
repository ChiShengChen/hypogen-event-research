"""Run a bounded SEC lookup or replay the archived experiment."""

import argparse
import json
from pathlib import Path

from research.hypogen2.reasoning_r3.pipeline import require_same
from research.hypogen2.reasoning_r3.sources import cutoff
from research_app.filing_discovery import sec_reader
from research_app.mechanism_brief import brief, expand_context
from research_app.mechanism_research import collect, extract

from .pipeline import HERE, reveal, stage
from .score import mechanisms, results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("verify", "brief", "discover"))
    parser.add_argument(
        "source", help="private data directory or 10-digit CIK for discover"
    )
    parser.add_argument("--quarter", type=int, choices=(2, 3), default=2)
    parser.add_argument("--issuer", help="10-digit CIK for offline brief")
    args = parser.parse_args()
    root = Path(args.source)
    q = args.quarter
    if args.mode == "discover":
        end = cutoff(2026, q)
        docs, trace = collect(
            args.source, {2: "2026-04-01", 3: "2026-07-01"}[q], end, sec_reader()
        )
        items = {
            d["kind"]: dict(
                meta={k: v for k, v in d.items() if k != "raw"}, **extract(d, end)
            )
            for d in docs
        }
        archive = {d["url"]: d["raw"] for d in docs}
        data = {
            "trace": trace,
            "research": expand_context(brief({"sources": items}, None, q), archive.get),
        }
    elif args.mode == "brief":
        _, items = mechanisms(root, q)
        if args.issuer not in items:
            parser.error("specify a panel CIK using --issuer")
        data = items[args.issuer]
    else:
        for n in (2, 3):
            stage(root, n, True)
            reveal(root, n, True)
        data, details = results(root)
        require_same(data, HERE / "summary.json")
        require_same(data, root / "summary.json")
        require_same(details, root / "details.json")
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
