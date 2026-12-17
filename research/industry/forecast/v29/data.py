"""Identify out-of-calendar events by metadata and screen each source at the original filing date."""

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from pathlib import Path

from research_app.base_filing import EPS
from research_app.sec_quarters import Snapshot

from ..v27.budget import data as budget
from ..v27.holdout import experiment, prepare
from ..v27.lock import active, checked, digest, old
from ..v28 import data as archive

HERE = Path(__file__).resolve().parent
TRANSFER = ("holdout", "fresh", "temporal")


def prior_ciks():
    archive.prev.validate_slates()
    return {
        r["cik"]
        for p in archive.PANELS
        for r in checked(old.read(archive.HERE / p / "forecasts.json")).values()
    }


def transfer(name):
    if name not in TRANSFER:
        raise ValueError("Unknown V27 cohort")
    books = experiment.load_inputs() if name == "holdout" else budget.load(name)
    if prior_ciks() & {r["cik"] for r in books.values()}:
        raise ValueError("Overlap with V28")
    return books, budget.cutoff("temporal" if name == "temporal" else "fresh")


def off_calendar(end, fp):
    if not 2022 <= end.year <= 2026 or fp not in ("Q1", "Q2"):
        return False
    m = 3 if fp == "Q1" else 6
    return not date(end.year, m, 15) <= end <= date(end.year, m + 1, 15)


def candidates(raw, *, eligible=off_calendar):
    """Only dates, accession and form metadata. Do not inspect values or demand any subsequent filing."""
    if raw.strip() == b"{}":
        return []
    gaap = json.loads(raw, parse_float=str)["facts"].get("us-gaap", {})
    rows = gaap.get(EPS, {}).get("units", {}).get("USD/shares", [])
    first = {}
    for row in rows:
        if row.get("form") != "10-Q" or not row.get("start"):
            continue
        fp = row.get("fp")
        end = date.fromisoformat(row["end"])
        if not eligible(end, fp):
            continue
        filed = date.fromisoformat(row["filed"])
        if (
            not 0 <= (filed - end).days <= 70
            or not 75 <= (end - date.fromisoformat(row["start"])).days <= 110
        ):
            continue
        value = (filed, row["accn"], fp)
        first[end] = min(value, first.get(end, value))
    return [(end, *v) for end, v in sorted(first.items())]


def masked(raw, cik, row, end, filed, accn, fp):
    reason, book = prepare.screen(
        raw,
        row["ticker"],
        cik,
        datetime.fromisoformat(row["captured_at"]),
        fp=fp,
        start=end,
        end=end,
        cutoff=filed.isoformat(),
    )
    if book and (
        book["quarters"][-1]["accession"] != accn or book["quarters"][-1]["filed"] != filed.isoformat()
    ):
        return "ambiguous_event", None
    return reason, book


def screen_one(args):
    cache, cik, row = args
    raw = archive.original(cache, cik, row)
    events, inputs = [], {}
    for end, filed, accn, fp in candidates(raw):
        reason, book = masked(raw, cik, row, end, filed, accn, fp)
        key = row["ticker"] + "@" + end.isoformat()
        events.append(dict(key=key, fp=fp, filed=filed.isoformat(), accession=accn, status=reason))
        if book:
            inputs[key] = book
    return cik, events, inputs


def collect(caches, workers):
    excluded = prior_ciks()
    audit, books, jobs = {}, {}, []
    for i in range(4):
        for cik, row in archive.archive(i).items():
            status = (
                "v28" if cik in excluded else "unavailable" if row["status"] == "unavailable" else "screened"
            )
            audit[cik] = dict(slate=i, ticker=row["ticker"], status=status, events=[])
            if status == "screened":
                jobs.append((caches[i // 2], cik, row))
    with ProcessPoolExecutor(max_workers=workers) as executor:
        for n, (cik, events, selected) in enumerate(executor.map(screen_one, jobs), 1):
            if selected.keys() & books.keys():
                raise ValueError("Duplicate issuer-period key")
            books.update(selected)
            audit[cik]["events"] = events
            if n % 120 == 0:
                print(n, len(books), flush=True)
    folder = HERE / "calendar"
    folder.mkdir(exist_ok=True)
    prepare.persist(folder / "screen.json", dict(fingerprint=digest(audit), cases=audit))
    prepare.save_inputs(dict(cases=books), folder / "inputs")
    print("calendar", len(calendar()), flush=True)


def calendar():
    folder = HERE / "calendar"
    audit = checked(old.read(folder / "screen.json"))
    excluded = prior_ciks()
    sources = [archive.archive(i) for i in range(4)]
    if list(audit) != [cik for slate in sources for cik in slate]:
        raise ValueError("Incomplete archive")
    cohort = {}
    for cik, row in audit.items():
        source = sources[row["slate"]][cik]
        status = (
            "v28" if cik in excluded else "unavailable" if source["status"] == "unavailable" else "screened"
        )
        if (
            row["ticker"] != source["ticker"]
            or row["status"] != status
            or (status != "screened" and row["events"])
        ):
            raise ValueError("Invalid archive source")
        for e in row["events"]:
            key = e["key"]
            if e["status"] == "selected":
                if key in cohort:
                    raise ValueError("Duplicate selected event")
                cohort[key] = (cik, e, source)
    result = {}
    for path in sorted((folder / "inputs").glob("*.json"), key=lambda p: int(p.stem)):
        rows = old.read(path)["cases"]
        if result.keys() & rows.keys():
            raise ValueError("Duplicate masked event")
        result.update(rows)
    if list(result) != list(cohort) or not result:
        raise ValueError("Changed event selection")
    for key, raw in result.items():
        book = Snapshot.model_validate(raw)
        event = book.quarters[-1]
        cik, spec, src = cohort[key]
        if (
            cik != book.cik
            or src["ticker"] != book.issuer
            or datetime.fromisoformat(src["captured_at"]) != book.captured_at
            or key != book.issuer + "@" + event.end.isoformat()
            or not off_calendar(event.end, event.fp)
            or (event.fp, event.filed.isoformat(), event.accession)
            != (spec["fp"], spec["filed"], spec["accession"])
            or any(q.end >= event.end or q.filed > event.filed for q in book.quarters[:-1])
        ):
            raise ValueError("Issuer, period or date mask changed")
        active.context(book.quarters, event.published, None)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache278", type=Path)
    parser.add_argument("cache279", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    collect((args.cache278, args.cache279), args.workers)
