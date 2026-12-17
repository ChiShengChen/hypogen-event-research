"""Match subsequent 10-Qs only after publishing all masked forecasts."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from research_app.sec_quarters import Quarter, Snapshot, extract

from ..v27.lock import active, checked, digest, old
from ..v27.updates.score import target_ok
from .data import HERE, TRANSFER, archive, budget, masked, prepare
from .freeze import frozen, inputs


def sources():
    return {cik: (i, row) for i in range(4) for cik, row in archive.archive(i).items()}


def matches(q, book, cutoff):
    at = cutoff or book.quarters[-1].published
    event, _, base, _ = active.context(book.quarters, at, None)
    return at < q.published <= book.captured_at and target_ok(q, event, base)


def recover(job):
    key, snapshot, origin, cache = job
    book = Snapshot.model_validate(snapshot)
    raw = archive.original(cache, book.cik, origin)
    event = book.quarters[-1]
    if masked(raw, book.cik, origin, event.end, event.filed, event.accession, event.fp) != (
        "selected",
        snapshot,
    ):
        raise ValueError("Masked input differs from original filing")
    full = extract(raw, book.issuer, book.cik, book.captured_at)
    answer = active.unique(q for q in full.quarters if matches(q, book, None))
    item = dict(cik=book.cik, raw_sha256=full.sha256, status="no_unique_match")
    if answer:
        item.update(
            status="matched",
            quarter=answer.model_dump(mode="json", exclude_none=True),
            source=book.source(answer)["source"],
        )
    return key, item


def reference(panel):
    if panel == "calendar":
        return HERE / panel, {k: r for k, (_, r) in sources().items()}
    if panel in TRANSFER:
        folder = prepare.HERE if panel == "holdout" else budget.HERE / panel
        return folder, old.read(folder / "screen.json")["cases"]
    name = panel.removeprefix("dev-")
    return archive.HERE / name, archive.archive(archive.PANELS[name][0])


def validate(panel, lock, labels):
    books, at = inputs(panel)
    folder, origins = reference(panel)
    rows = checked(labels)
    if rows.keys() != books.keys() or rows.keys() != checked(lock).keys():
        raise ValueError("Changed outcome cohort")
    if panel == "holdout":
        if labels["lock"] != old.read(folder / "locked.json")["fingerprint"]:
            raise ValueError("Changed holdout lock")
    else:
        original = lock if panel == "calendar" else old.read(folder / "forecasts.json")
        if labels["forecast"] != digest(original):
            raise ValueError("Changed forecast lock")
    matched = {}
    for k, row in rows.items():
        book = Snapshot.model_validate(books[k])
        if row["cik"] != book.cik or row["raw_sha256"] != origins[book.cik]["raw_sha256"]:
            raise ValueError("Outcome source mismatch")
        if row["status"] == "matched":
            q = Quarter.model_validate(row["quarter"])
            if not matches(q, book, at) or row["source"] != book.source(q)["source"]:
                raise ValueError("Invalid target or source")
            matched[k] = q
        elif row["status"] != "no_unique_match" or "quarter" in row or "source" in row:
            raise ValueError("Invalid missing label")
    return matched


def run(caches, workers):
    lock = frozen("calendar")
    origins = sources()
    jobs = []
    for k, b in inputs("calendar")[0].items():
        i, row = origins[b["cik"]]
        jobs.append((k, b, row, caches[i // 2]))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = dict(pool.map(recover, jobs, chunksize=3))
    labels = dict(forecast=digest(lock), fingerprint=digest(rows), cases=rows)
    actual = validate("calendar", lock, labels)
    prepare.persist(HERE / "calendar" / "outcomes.json", labels)
    print("calendar", len(actual), "of", len(rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache278", type=Path)
    parser.add_argument("cache279", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    run((args.cache278, args.cache279), args.workers)
