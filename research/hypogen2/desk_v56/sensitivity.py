"""Post hoc source consistency checks, including a fresh chronological fit."""

import copy
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

from .replay import evaluate
from .snapshots import ROOT, load, panels
from .stats import basic, detailed


def strict_panel(group, panel):
    # No extra evidence for a label is consulted before the forecast date.
    clean = copy.deepcopy(panel)
    for d in clean.values():
        if group == "C":
            d.pop(
                "labels", None
            )  # now outcome must also validate as a full income statement
        else:
            for t, typ in d["discrepancies"].items():
                if typ == "broker_eps":
                    d["quarters"].pop(t, None)
                    d["reasons"][t] = "conflicting_eps"
    return clean


def run(folder, calc):
    raw = panels(folder)
    all_clean = []
    primary = []
    result = {}
    for g, panel in raw.items():
        rows = load(calc / f"{g}2-rows.json")
        clean, audit, _ = evaluate(g, strict_panel(g, panel), 2)
        all_clean += clean
        primary += rows
        result[g] = {
            "original": basic(rows),
            "clean": basic(clean),
            "reasons": dict(Counter(audit.values())),
        }
    orig = {(r["code"], r["period"]) for r in primary}
    new = {(r["code"], r["period"]) for r in all_clean}
    result["paired"] = {
        "shared": len(orig & new),
        "added": len(new - orig),
        "lost": len(orig - new),
    }
    result["same_rows_fixed_predictions"] = basic(
        [r for r in primary if (r["code"], r["period"]) in new]
    )
    result["clean_replay"] = detailed(all_clean)
    result["interval_details"] = {}
    for a in ("v4", "v6"):
        widths = sorted(
            x["band_" + a][1] - x["band_" + a][0] for x in primary if x["band_" + a]
        )
        result["interval_details"][a] = {
            "median": median(widths),
            "p95": widths[int(0.95 * len(widths))],
            "maximum": max(widths),
        }
    for group in ("C", "D"):
        months = [load(calc / f"{group}{i}-rows.json") for i in range(3)]
        ids = set.intersection(*({(x["code"], x["period"]) for x in r} for r in months))
        result[group]["like_for_like"] = [
            basic([x for x in r if (x["code"], x["period"]) in ids]) for r in months
        ]
    return result


if __name__ == "__main__":
    z = run(Path(sys.argv[1]), Path(sys.argv[2]))
    (ROOT / "strict.json").write_text(
        json.dumps(z, ensure_ascii=False, indent=2) + "\n"
    )
    v = z["clean_replay"]
    print(
        z["paired"],
        v["n"],
        v["issuers"],
        v["v4"],
        v["v6"],
        v["issuer_ci"],
        v["quarter_ci"],
        z["interval_details"],
    )
