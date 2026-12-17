"""Exploratory sensitivity to evaluation composition. No retraining or model selection."""

import argparse
from decimal import Decimal as D
from statistics import mean

from . import followup, study
from .lock import HERE, LOCK, checked, digest, fmt, old, save

FILE = HERE / "influence.json"
PAIRS = (
    ("v27", "v24"),
    ("stable", "v24"),
    ("v27_one", "v24_one"),
    ("v27_one", "v24"),
    ("v27_one", "v26_median"),
    ("v27", "v26_median"),
)


def build():
    main = old.read(study.RESULTS)
    extra = old.read(followup.DEST)
    locked = old.read(LOCK)
    cases = checked(locked)
    if main["lock"] != locked["fingerprint"] or main["lock"] != extra["primary"]:
        raise ValueError("Original locks differ")
    errors = {}
    for k, case in cases.items():
        if case["review"]:
            continue
        row = main["cases"][k]
        stable = extra["cases"][k]["eps"]["stable"]
        errors[k] = row["errors"] | {"stable": fmt(abs(D(stable) - D(row["actual"])))}
    rows = {}
    for cik in sorted({cases[k]["cik"] for k in errors}):
        subset = [v for k, v in errors.items() if cases[k]["cik"] != cik]
        issuer = next(k.split("/")[1] for k in errors if cases[k]["cik"] == cik)
        rows[issuer] = {
            "omitted_cik": cik,
            "remaining": len(subset),
            "delta": {a + "-vs-" + b: fmt(mean(D(v[a]) - D(v[b]) for v in subset)) for a, b in PAIRS},
        }
    if len(rows) != 38 or len(errors) != 94:
        raise ValueError("Changed evaluation set")
    return {"source": digest(errors), "exploratory": True, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    result = build()
    if args.action == "save":
        save(FILE, result)
    elif result != old.read(FILE):
        raise ValueError("Changed evaluation influence")
    print(len(result["cases"]), "issuer deletions")
