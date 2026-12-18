"""Exploratory sensitivity to scored issuers. Never refit or change a forecast here."""

import argparse
from decimal import Decimal as D
from statistics import mean

from ..lock import checked, digest, fmt, old
from .experiment import LOCK
from .prepare import HERE, persist
from .unseal import OUTCOMES, RESULTS

FILE = HERE / "influence.json"


def diagnostic(results):
    rows = results["cases"]
    if len({r["cik"] for r in rows.values()}) != len(rows) or len(rows) < 2:
        raise ValueError("Expected at least two issuers with one test each")
    details = {k: {} for k in rows}
    summary = {}
    for control in ("v27", "half", "v27_one"):
        diff = {k: D(row["errors"]["adaptive"]) - D(row["errors"][control]) for k, row in rows.items()}
        total = sum(diff.values())
        omitted = {k: (total - v) / (len(diff) - 1) for k, v in diff.items()}
        for k, v in omitted.items():
            details[k][control] = {"delta": fmt(diff[k]), "without": fmt(v)}
        summary[control] = {
            "delta": fmt(mean(diff.values())),
            "minimum": fmt(min(omitted.values())),
            "maximum": fmt(max(omitted.values())),
            "remove_for_min": min(omitted, key=omitted.get),
            "remove_for_max": max(omitted, key=omitted.get),
            "negative": sum(v < 0 for v in omitted.values()),
            "zero": sum(v == 0 for v in omitted.values()),
            "positive": sum(v > 0 for v in omitted.values()),
        }
        if summary[control]["delta"] != results["overall"]["adaptive_minus"][control]["delta"]:
            raise ValueError("Paired loss mismatch")
    return {"scores": digest(results), "summary": summary, "cases": details}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    results = old.read(RESULTS)
    if (
        digest(checked(old.read(LOCK))) != results["lock"]
        or digest(checked(old.read(OUTCOMES))) != results["labels"]
    ):
        raise ValueError("Changed predictions or outcomes")
    data = diagnostic(results)
    if args.action == "save":
        persist(FILE, data)
    elif data != old.read(FILE):
        raise ValueError("Changed sensitivity")
    print(data["summary"])
