"""After publishing the lock, extract the next 10-Q once. Verification uses only compact artifacts."""

import argparse
from datetime import datetime
from hashlib import sha256
from pathlib import Path

from research_app.sec_quarters import Quarter, Snapshot, extract

from ..lock import active, checked, digest, old
from ..updates.score import report, target_ok
from .experiment import load_inputs, verify
from .prepare import HERE, SCREEN, persist, screen

OUTCOMES = HERE / "outcomes.json"
RESULTS = HERE / "results.json"


def recover(cache, forecasts, inputs):
    records = old.read(SCREEN)["cases"]
    outcomes = {}
    for ticker, row in checked(forecasts).items():
        cik = row["cik"]
        origin = records[cik]
        content = (cache / (cik + ".json")).read_bytes()
        if sha256(content).hexdigest() != origin["raw_sha256"]:
            raise ValueError("SEC source differs from the screened bytes")
        captured = datetime.fromisoformat(origin["captured_at"])
        status, snapshot = screen(content, ticker, cik, captured)
        if status != "selected" or snapshot != inputs[ticker]:
            raise ValueError("Masked input mismatch")
        book = extract(content, ticker, cik, captured)
        cutoff = datetime.fromisoformat(row["as_of"])
        event, _, base, _ = active.context(Snapshot.model_validate(snapshot).quarters, cutoff, None)
        target = active.unique(q for q in book.quarters if target_ok(q, event, base))
        result = {"cik": cik, "raw_sha256": origin["raw_sha256"], "status": "no_unique_match"}
        if target is not None:
            result.update(
                status="matched",
                quarter=target.model_dump(mode="json", exclude_none=True),
                source=book.source(target)["source"],
            )
        outcomes[ticker] = result
    return {"lock": forecasts["fingerprint"], "fingerprint": digest(outcomes), "cases": outcomes}


def score(forecasts, inputs, labels):
    if labels["lock"] != forecasts["fingerprint"]:
        raise ValueError("Different forecast lock")
    outcomes = checked(labels)
    records = old.read(SCREEN)["cases"]
    for ticker, record in outcomes.items():
        cik = record["cik"]
        if records[cik]["ticker"] != ticker or record["raw_sha256"] != records[cik]["raw_sha256"]:
            raise ValueError("Mismatched outcome provenance")
        if record["status"] == "matched":
            q = Quarter.model_validate(record["quarter"])
            book = Snapshot.model_validate(inputs[ticker])
            if q.published > book.captured_at or record["source"] != book.source(q)["source"]:
                raise ValueError("Invalid filing date or citation")
    return report(forecasts, inputs, outcomes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["extract", "verify"])
    parser.add_argument("cache", type=Path, nargs="?")
    args = parser.parse_args()
    if args.action == "extract" and not args.cache:
        parser.error("Point to the original sealed Company Facts cache")
    frozen = verify()
    inputs = load_inputs()
    if args.action == "extract":
        persist(OUTCOMES, recover(args.cache, frozen, inputs))
    results = score(frozen, inputs, old.read(OUTCOMES))
    if args.action == "extract":
        persist(RESULTS, results)
    elif results != old.read(RESULTS):
        raise ValueError("Different scores")
    print("Excluded", results["excluded"])
    print("Adaptive minus full", results["overall"]["adaptive_minus"]["v27"])
