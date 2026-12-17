"""Recover subsequent total diluted EPS only for the pre-existing signed-off forecast cohort."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from research_app import base_filing
from research_app.sec_quarters import Quarter, Snapshot, extract

from ..v27.holdout.prepare import persist, screen
from ..v27.lock import active, checked, digest, old
from ..v27.updates.score import target_ok
from .data import DEV, HERE, PANELS, archive, cutoff, load, original, prev, spec
from .filings import filings
from .freeze import frozen


def matches(q, book, panel):
    at = cutoff(panel)
    event, _, base, _ = active.context(book.quarters, at, None)
    return at < q.published <= book.captured_at and target_ok(q, event, base)


def recover(panel, cache, forecast):
    origin = archive(PANELS[panel][0])
    inputs = load(panel)
    records = filings(panel, inputs)
    labels = {}
    for k, raw in inputs.items():
        book = Snapshot.model_validate(raw)
        data = original(cache, book.cik, origin[book.cik])
        if screen(data, k, book.cik, book.captured_at, **spec(panel)) != ("selected", raw):
            raise ValueError("Cannot reproduce date mask")
        _, _, base, _ = active.context(book.quarters, cutoff(panel), None)
        if base_filing.extract(data, book, base).model_dump(mode="json") != records[k]:
            raise ValueError("Re-extracted components differ")
        full = extract(data, k, book.cik, book.captured_at)
        answer = active.unique(q for q in full.quarters if matches(q, book, panel))
        item = {"cik": book.cik, "raw_sha256": full.sha256, "status": "no_unique_match"}
        if answer:
            item.update(
                status="matched",
                quarter=answer.model_dump(mode="json", exclude_none=True),
                source=book.source(answer)["source"],
            )
        labels[k] = item
    return {"forecast": digest(forecast), "fingerprint": digest(labels), "cases": labels}


def validate(panel, forecast, labels):
    inputs = load(panel)
    source = archive(PANELS[panel][0])
    rows = checked(labels)
    if (
        labels["forecast"] != digest(forecast)
        or rows.keys() != inputs.keys()
        or rows.keys() != checked(forecast).keys()
    ):
        raise ValueError("Changed outcome cohort or frozen predictions")
    if panel in DEV:
        prior = old.read(prev.folder(panel.removeprefix("dev_")) / "outcomes.json")
        if checked(prior) != rows:
            raise ValueError("Changed V27.9 development outcomes")
    actual = {}
    for k, row in rows.items():
        book = Snapshot.model_validate(inputs[k])
        if row["cik"] != book.cik or row["raw_sha256"] != source[book.cik]["raw_sha256"]:
            raise ValueError("Invalid source identity")
        if row["status"] == "matched":
            target = Quarter.model_validate(row["quarter"])
            if not matches(target, book, panel) or row["source"] != book.source(target)["source"]:
                raise ValueError("Unmatched target or source")
            actual[k] = target.eps
        elif row["status"] != "no_unique_match" or "quarter" in row or "source" in row:
            raise ValueError("Invalid missing label")
    return actual


def run(panel, *, caches):
    lock = frozen(panel)
    labels = recover(panel, caches[PANELS[panel][0] // 2], lock)
    actual = validate(panel, lock, labels)
    persist(HERE / panel / "outcomes.json", labels)
    print(panel, len(actual), "of", len(labels["cases"]), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache278", type=Path)
    parser.add_argument("cache279", type=Path)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--panels", nargs="+", default=list(PANELS), choices=PANELS)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        list(executor.map(partial(run, caches=(args.cache278, args.cache279)), args.panels))
