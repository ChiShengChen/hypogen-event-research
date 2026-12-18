"""Bind source-checked single-quarter base supplements to masked snapshots."""

import argparse
import json
from pathlib import Path

from research_app import base_filing

from ..v27.lock import old
from .data import HERE, PANELS, archive, cutoff, load


def filings(panel, inputs):
    records = old.read(HERE / panel / "base.json")
    origin = archive(PANELS[panel][0])
    if records.keys() != inputs.keys() or any(
        records[k]["raw_sha256"] != origin[r["cik"]]["raw_sha256"] for k, r in inputs.items()
    ):
        raise ValueError("Incorrect base source")
    return records


def collect(panel, cache):
    books = load(panel)
    source = archive(PANELS[panel][0])
    supplements = base_filing.supplement(books.values(), cache, cutoff(panel))
    for ticker, item in supplements.items():
        if item["raw_sha256"] != source[books[ticker]["cik"]]["raw_sha256"]:
            raise ValueError("Source changed")
    folder = HERE / panel
    folder.mkdir(exist_ok=True)
    path = folder / "base.json"
    if path.exists():
        if filings(panel, books) != supplements:
            raise ValueError("Previous supplement differs")
    else:
        lines = [f'  "{k}": ' + json.dumps(v, separators=(",", ":")) for k, v in supplements.items()]
        path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8")
    print(panel, len(supplements), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache278", type=Path)
    parser.add_argument("cache279", type=Path)
    parser.add_argument("--panels", nargs="+", default=list(PANELS), choices=PANELS)
    args = parser.parse_args()
    for name in args.panels:
        index = PANELS[name][0]
        collect(name, args.cache278 if index < 2 else args.cache279)
