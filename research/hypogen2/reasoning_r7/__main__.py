"""Run an example, a bounded SEC case, or verify the private paired trial."""

import argparse
import json
import re
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import extract, read
from research.hypogen2.reasoning_r3.pipeline import require_same
from research_app.filing_discovery import sec_reader
from research_app.mechanism_research import collect, fingerprint
from research_app.research_archive import passages
from research_app.research_loop import investigate

from .archive import END, START, source
from .pipeline import HERE, reveal


def demo():
    """Invented company and evidence, never used in the test panel."""
    c = "example"
    texts = [
        "Sales increased due to higher selling prices, partially offset by lower volumes.",
        "Operating expenses increased primarily due to higher advertising costs in the current quarter.",
        "The increase in gross margin was driven by lower freight costs at existing sites.",
        "Sales volume decreased after a distributor closed stores, despite growth in the online channel.",
    ]
    return {
        "cik": c,
        "history": {
            "2025Q1": {
                "level": {"R": 100, "C": 70, "E": 20, "O": 10},
                "filed": "2025-05-02",
                "end": "2025-03-31",
            },
            "2026Q1": {
                "level": {"R": 126, "C": 84, "E": 22, "O": 20},
                "filed": "2026-05-02",
                "end": "2026-03-31",
            },
        },
        "passages": [
            {
                "issuer": c,
                "filed": "2026-05-02",
                "kind": "synthetic",
                "role": "attribution",
                "quote": s,
                "id": fingerprint(s.encode()),
            }
            for s in texts
        ],
    }


def discover(c, get):
    if not re.fullmatch("[0-9]{10}", c) or not int(c):
        raise ValueError("expected a ten-digit CIK")
    raw = get(source(c))
    if not raw or len(raw) > 8_000_000:
        raise ValueError("company facts unavailable or oversized")
    periods = extract(raw, c, until=END)
    if not {"2025Q1", "2026Q1"} <= periods.keys():
        raise ValueError("no matching quarters")
    docs, trace = collect(c, START, END, get, accession=periods["2026Q1"]["accession"])
    if not any(d["kind"] == "report" for d in docs):
        raise ValueError("missing 10-Q")
    return {
        "cik": c,
        "history": periods,
        "trace": trace,
        "passages": passages(docs, c, END),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("demo", "discover", "run", "verify"))
    ap.add_argument("source", nargs="?", help="CIK, case JSON or trial directory")
    ap.add_argument("--budget", type=int, default=3)
    ap.add_argument("--cost", type=float, default=0.02)
    args = ap.parse_args()
    if args.mode != "demo" and not args.source:
        ap.error("missing source")
    if args.mode == "verify":
        from .score import results

        root = Path(args.source)
        reveal(root, verify=True)
        data, details = results(root)
        require_same(data, HERE / "summary.json")
        require_same(data, root / "summary.json")
        require_same(details, root / "details.json")
    else:
        if args.mode == "demo":
            case = demo()
        elif args.mode == "discover":
            case = discover(args.source, sec_reader())
        else:
            case = read(args.source)
        data = investigate(case, budget=args.budget, cost=args.cost)
    print(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
