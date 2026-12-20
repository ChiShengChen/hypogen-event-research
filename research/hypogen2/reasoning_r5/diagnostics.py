"""Exploratory only. Do not select thresholds or replace the primary method here."""

import argparse
from collections import Counter
from pathlib import Path

from research.hypogen2.reasoning_r2.sources import read
from research.hypogen2.reasoning_r3.pipeline import require_same

from .pipeline import HERE
from .score import avg, summarize


def fallback(result):
    """After seeing the large misses, try routing already flagged choices to R4."""
    return result["menu"]["picks"]["error"] if result["alert"] else result["selected"]


def audit(root):
    details = read(root / "details.json")
    report = {}
    for q in ("q2", "q3"):
        pred = read(root / f"{q}.json")
        errors = []
        fallback_rows = []
        changed = Counter()
        for row in details[q]:
            m = row["metrics"]
            item = pred[row["cik"]]
            override = item and fallback(item) != item["selected"]
            fallback_rows.append(m["r4_error"] if override else m["active"])
            changed["back_to_r4"] += int(bool(override))
            if m["active"]["loss"] is None:
                continue
            if m["static"]["name"] != m["active"]["name"]:
                changed["query_changed"] += 1
                changed["query_added_hits"] += m["active"]["hit"] - m["static"]["hit"]
            errors.append(m["active"]["loss"] - m["r4_error"]["loss"])
        report[q] = {
            "counts": dict(changed),
            "on_alert_use_r4": summarize(fallback_rows),
            "excess_error": avg(errors),
            "excess_without_largest_miss": avg(sorted(errors)[:-1]),
            "excess_without_two_largest_misses": avg(sorted(errors)[:-2]),
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    require_same(audit(args.root), HERE / "diagnostics.json")
    print("Exploratory diagnostics reproduced")
