"""Post-hoc interval diagnostics; the point forecast and production band are unchanged."""

import json
import sys
from pathlib import Path
from statistics import mean, median

from .replay import band
from .snapshots import ROOT, load


def grade(items):
    return {
        "n": len(items),
        "coverage": mean(x[0] for x in items),
        "mean_width": mean(x[1] for x in items),
        "median_width": median(x[1] for x in items),
        "mean_interval_score": mean(x[2] for x in items),
    }


def score(rows, arm, mode):
    pool = []
    out = []
    for x in sorted(rows, key=lambda r: (r["period"], r["code"])):
        if mode == "absolute":
            scale = 1.0
        elif mode == "lagged_eps":
            scale = max(0.1, abs(x["last"]), abs(x["year"]))
        else:
            scale = x["scale"]
        row = x | {"scale": scale}
        b = band(pool, row, arm)
        if b:
            lo, hi = b
            out.append(
                [
                    lo <= x["actual"] <= hi,
                    hi - lo,
                    hi - lo + 20 * max(0, lo - x["actual"], x["actual"] - hi),
                ]
            )
        pool.append(row)
    return out


def run(path):
    groups = {k: load(path / (k + "2-rows.json")) for k in ("C", "D")}
    out = {k: {} for k in ["C", "D", "CD"]}
    for arm in ("v4", "v6"):
        for mode in ("revenue", "absolute", "lagged_eps"):
            key = arm + "_" + mode
            all_items = []
            for g, r in groups.items():
                items = score(r, arm, mode)
                out[g][key] = grade(items)
                all_items += items
            out["CD"][key] = grade(all_items)
    return out


if __name__ == "__main__":
    r = run(Path(sys.argv[1]))
    (ROOT / "intervals.json").write_text(json.dumps(r, indent=2) + "\n")
    print(r["CD"])
