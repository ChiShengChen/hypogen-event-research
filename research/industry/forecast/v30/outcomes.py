"""Unmask subsequent quarters only for pre-sealed blocks. No source access is needed to verify scores."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from research_app import base_filing
from research_app.sec_quarters import Quarter, Snapshot, extract

from ..v27.holdout.prepare import persist
from ..v27.lock import active, checked, digest
from ..v29.data import archive, masked
from ..v29.outcomes import matches
from .data import BLOCKS, HERE, load, screen_log
from .freeze import frozen


def recover(job):
    cache, cik, origin, inputs = job
    content = archive.original(cache, cik, origin)
    labels = {}
    full = None
    for key, item in inputs.items():
        snapshot = item["snapshot"]
        book = Snapshot.model_validate(snapshot)
        event, _, base, _ = active.context(book.quarters, book.quarters[-1].published, None)
        if masked(content, cik, origin, event.end, event.filed, event.accession, event.fp) != (
            "selected",
            snapshot,
        ):
            raise ValueError("Cannot reproduce the input mask")
        if base_filing.extract(content, book, base).model_dump(mode="json") != item["filing"]:
            raise ValueError("Different single-quarter supplement")
        if full is None:
            full = extract(content, book.issuer, cik, book.captured_at)
        target = active.unique(q for q in full.quarters if matches(q, book, None))
        row = dict(cik=cik, raw_sha256=full.sha256, status="no_unique_match")
        if target:
            row.update(
                status="matched",
                quarter=target.model_dump(mode="json", exclude_none=True),
                source=book.source(target)["source"],
            )
        labels[key] = row
    return labels


def validate(panel, lock, labels):
    return validate_rows(load(panel), lock, labels)


def validate_rows(inputs, lock, labels):
    rows = checked(labels)
    if (
        labels["forecast"] != digest(lock)
        or rows.keys() != checked(lock).keys()
        or rows.keys() != inputs.keys()
    ):
        raise ValueError("Changed predictions or labels")
    matched = {}
    for key, row in rows.items():
        item = inputs[key]
        book = Snapshot.model_validate(item["snapshot"])
        if row["cik"] != book.cik or row["raw_sha256"] != item["filing"]["raw_sha256"]:
            raise ValueError("Changed source identity")
        if row["status"] == "matched":
            target = Quarter.model_validate(row["quarter"])
            if not matches(target, book, None) or row["source"] != book.source(target)["source"]:
                raise ValueError("Ineligible subsequent filing")
            matched[key] = target
        elif row["status"] != "no_unique_match" or "quarter" in row or "source" in row:
            raise ValueError("Unexpected outcome")
    return matched


def run(panel, cache, workers):
    lock = frozen(panel)
    names = screen_log(panel)
    by_cik = defaultdict(dict)
    for key, item in load(panel).items():
        by_cik[item["snapshot"]["cik"]][key] = item
    jobs = [(cache, cik, names[cik], records) for cik, records in by_cik.items()]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = {k: v for group in pool.map(recover, jobs) for k, v in group.items()}
    labels = dict(forecast=digest(lock), fingerprint=digest(rows), cases=rows)
    actual = validate(panel, lock, labels)
    persist(HERE / panel / "outcomes.json", labels)
    print(panel, len(actual), "matched of", len(rows), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    locks = [frozen(p) for p in BLOCKS]
    if screen_log(BLOCKS[0]).keys() & screen_log(BLOCKS[1]).keys():
        raise ValueError("Overlapping evaluation blocks")
    for p in BLOCKS:
        run(p, args.cache, args.workers)
