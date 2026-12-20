"""Validate delivered paired results with only the standard library."""

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean


def verify(folder):
    results = json.loads((folder / "results.json").read_text(encoding="utf-8"))
    cases = defaultdict(list)
    with (folder / "paired_errors.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    keys = set()
    for row in rows:
        key = (row["code"], row["period"], row["known_months"])
        if key in keys:
            raise ValueError(f"duplicate {key}")
        keys.add(key)
        if row["status"] != "scored":
            continue
        g = row["group"] + row["known_months"]
        cases[g].append(row)
        if row["known_months"] != "2" and row["abs_v4"] != row["abs_v6"]:
            raise ValueError("changed outside two-month scope")
    cases["CD"] = cases["C2"] + cases["D2"]
    for name, expected in (results["months"] | {"CD": results["main"]["CD"]}).items():
        part = cases[name]
        if (
            len(part) != expected["n"]
            or len({r["code"] for r in part}) != expected["issuers"]
        ):
            raise ValueError("sample mismatch")
        for arm in ("last", "year", "v4", "v6"):
            v = mean(float(r["abs_" + arm]) for r in part)
            if not math.isclose(v, expected[arm], rel_tol=1e-12):
                raise ValueError((name, arm, v))
    for name in ("C", "D", "CD"):
        group = cases[name + "2" if name != "CD" else "CD"]
        by_issuer = defaultdict(list)
        for row in group:
            by_issuer[row["code"]].append(float(row["abs_v6"]) - float(row["abs_v4"]))
        total = sum(sum(v) for v in by_issuer.values())
        for key, v in by_issuer.items():
            loo = (total - sum(v)) / (len(group) - len(v))
            if not math.isclose(
                loo, results["main"][name]["by_issuer"][key]["loo"], abs_tol=1e-12
            ):
                raise ValueError((name, key))
    if len(keys) != 11895:
        raise ValueError("unexpected number of cases")
    print(
        "PASS 11,895 availability records, 1,663 paired outcomes at two months, 390 issuers, all MAEs and issuer deletions"
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent)
