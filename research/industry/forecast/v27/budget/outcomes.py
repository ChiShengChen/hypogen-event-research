"""Recover subsequent quarters only after remote publication of the corresponding allocation and forecast."""

import argparse
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from research_app.sec_quarters import Quarter, Snapshot, extract

from ..holdout import prepare as source
from ..lock import active, checked, digest, old
from ..updates.score import target_ok
from .data import HERE, PANELS, cutoff, load
from .freeze import frozen


def matches(q, book, panel):
    event, _, base, _ = active.context(book.quarters, cutoff(panel), None)
    return target_ok(q, event, base) and cutoff(panel) < q.published <= book.captured_at


def recover(panel, cache, forecast, *, root=HERE, read_inputs=load):
    screening = old.read(root / panel / "screen.json")["cases"]
    labels = {}
    for k, raw in read_inputs(panel).items():
        book = Snapshot.model_validate(raw)
        origin = screening[book.cik]
        content = (cache / (book.cik + ".json")).read_bytes()
        if sha256(content).hexdigest() != origin["raw_sha256"]:
            raise ValueError("Original source hash changed")
        at = datetime.fromisoformat(origin["captured_at"])
        if source.screen(content, k, book.cik, at, **PANELS[panel]) != ("selected", raw):
            raise ValueError("The masked input does not match its original source")
        complete = extract(content, k, book.cik, at)
        answer = active.unique(q for q in complete.quarters if matches(q, book, panel))
        info = dict(cik=book.cik, raw_sha256=origin["raw_sha256"], status="no_unique_match")
        if answer:
            info.update(
                status="matched",
                quarter=answer.model_dump(mode="json", exclude_none=True),
                source=book.source(answer)["source"],
            )
        labels[k] = info
    return dict(forecast=digest(forecast), fingerprint=digest(labels), cases=labels)


def validate(panel, forecast, labels, *, root=HERE, read_inputs=load):
    inputs = read_inputs(panel)
    rows = checked(labels)
    if (
        labels["forecast"] != digest(forecast)
        or rows.keys() != inputs.keys()
        or rows.keys() != checked(forecast).keys()
    ):
        raise ValueError("Outcome cohort mismatch")
    screening = old.read(root / panel / "screen.json")["cases"]
    actual = {}
    for k, row in rows.items():
        book = Snapshot.model_validate(inputs[k])
        if book.cik != row["cik"] or row["raw_sha256"] != screening[book.cik]["raw_sha256"]:
            raise ValueError("Outcome source mismatch")
        if row["status"] == "matched":
            q = Quarter.model_validate(row["quarter"])
            if not matches(q, book, panel) or row["source"] != book.source(q)["source"]:
                raise ValueError("Invalid target filing")
            actual[k] = q.eps
        elif row["status"] != "no_unique_match" or "quarter" in row:
            raise ValueError("Unexpected label status")
    return actual


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    _, forecasts = frozen(args.panel)
    recovered = recover(args.panel, args.cache, forecasts)
    verified = validate(args.panel, forecasts, recovered)
    source.persist(HERE / args.panel / "outcomes.json", recovered)
    print(args.panel, len(verified), "matched")
