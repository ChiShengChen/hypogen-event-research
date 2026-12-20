"""Separate scoring step for the fixed historical panel."""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random
from statistics import mean

from research.hypogen2.analyst_v2 import panel

from .predict import digest, save

ARMS = ("A", "strict_B", "strict_C", "B", "C", "gross_only")
PAIRS = (("A", "B"), ("B", "C"), ("A", "C"), ("A", "gross_only"), ("gross_only", "C"))


def score(frozen, receipts):
    if digest(receipts) != frozen["receipts_hash"]:
        raise ValueError("receipt versions differ")
    rows = frozen["rows"]
    if [(r["code"], r["target"]) for r in rows] != list(panel.targets()):
        raise ValueError("incomplete, reordered or duplicate panel")
    host = panel.Panel()
    results = []
    for r in rows:
        if set(r["calls"]) != set(ARMS):
            raise ValueError("missing arm")
        actual = host.actual(r["code"], r["target"], r["cutoff"])
        if any(r["calls"][k]["eps"] is None for k in ARMS):
            raise ValueError("unpaired point forecast")
        results.append(
            dict(
                r,
                actual=actual.eps,
                gm=100 * actual.gross_m / actual.revenue_m,
                released=str(actual.published),
                outcome_source=actual.source,
            )
        )
    return results


def avg(xs):
    return round(mean(xs), 8)


def sign(x):
    return (x > 0) - (x < 0)


def loss(r, k):
    return abs(r["calls"][k]["eps"] - r["actual"])


def wrong(r, k):
    return sign(r["calls"][k]["eps"]) != sign(r["actual"])


def paired(rows, left, right):
    delta = [loss(r, right) - loss(r, left) for r in rows]
    moved = [
        r
        for r in rows
        if abs(r["calls"][left]["eps"] - r["calls"][right]["eps"]) > 1e-10
    ]
    return {
        "delta": avg(delta),
        "better": sum(x < -1e-10 for x in delta),
        "worse": sum(x > 1e-10 for x in delta),
        "tied": sum(abs(x) <= 1e-10 for x in delta),
        "corrected": sum(wrong(r, left) and not wrong(r, right) for r in rows),
        "introduced": sum(not wrong(r, left) and wrong(r, right) for r in rows),
        "changed": len(moved),
        "changed_mae": {k: avg(loss(r, k) for r in moved) for k in (left, right)}
        if len(moved) >= 3
        else None,
    }


def group(rows):
    return {
        "n": len(rows),
        "firms": len({r["code"] for r in rows}),
        "eps_mae": {k: avg(loss(r, k) for r in rows) for k in ARMS},
        "gm_mae_pp": {
            k: avg(abs(r["calls"][k]["gross"] - r["gm"]) for r in rows) for k in ARMS
        },
        "sign_errors": {k: sum(wrong(r, k) for r in rows) for k in ARMS},
        "pairs": {
            right + "-" + left: paired(rows, left, right) for left, right in PAIRS
        },
    }


def bootstrap(rows):
    codes = sorted({r["code"] for r in rows})
    out = {}
    for left, right in PAIRS:
        table = []
        for c in codes:
            ds = [loss(r, right) - loss(r, left) for r in rows if r["code"] == c]
            table.append((sum(ds), len(ds)))
        rng = Random(20261220)
        values = []
        for _ in range(10000):
            ds, ns = zip(*rng.choices(table, k=len(codes)))
            values.append(sum(ds) / sum(ns))
        values.sort()
        out[right + "-" + left] = {
            "q025": round(values[249], 8),
            "q975": round(values[9749], 8),
            "company_equal": avg(d / n for d, n in table),
        }
    return out


def costs(rows):
    out = {}
    for arm in ("B", "C", "C_increment"):
        ops = [
            op
            for r in rows
            for op in r["log"]
            if arm == "C" or op["lane"] == ("attached" if arm == "B" else "search")
        ]
        queries = sum(o["lane"] == "search" for o in ops)
        reads = sum(o["status"] != "miss" for o in ops)
        used = sum(o["status"] == "used" for o in ops)
        left = "B" if arm == "C_increment" else "A"
        right = "B" if arm == "B" else "C"
        units = queries + reads
        out[arm] = {
            "queries": queries,
            "reads": reads,
            "units": units,
            "status": dict(Counter(o["status"] for o in ops)),
            "units_per_new_guide": round(units / used, 4) if used else None,
            "error_saved_per_100_units": round(
                100 * sum(loss(r, left) - loss(r, right) for r in rows) / units, 6
            )
            if units
            else None,
        }
    out["strict_C"] = {
        k: sum(r["strict"]["usage"][k] for r in rows)
        for k in ("queries", "documents", "units")
    }
    out["strict_C"]["fields"] = dict(Counter(r["strict"]["field"] for r in rows))
    return out


def sensitivity(rows):
    """Post-hoc dependence on one case or reporting period."""
    out = {}
    latest = max(r["target"] for r in rows)
    for left, right in PAIRS:
        diffs = [loss(r, right) - loss(r, left) for r in rows]
        total = sum(diffs)
        by_code = {
            c: sum(d for d, r in zip(diffs, rows) if r["code"] == c)
            for c in {r["code"] for r in rows}
        }
        d1 = [d for d, r in zip(diffs, rows) if r["target"] != latest]
        skip_q = [
            mean(d for d, r in zip(diffs, rows) if r["target"] != q)
            for q in {r["target"] for r in rows}
        ]
        out[right + "-" + left] = {
            "without_best": round((total - min(diffs)) / (len(rows) - 1), 8),
            "without_worst": round((total - max(diffs)) / (len(rows) - 1), 8),
            "without_latest": avg(d1),
            "no_latest_n": len(d1),
            "drop_quarter": [round(min(skip_q), 8), round(max(skip_q), 8)],
            "summed_saving": round(-total, 8),
            "top_issuer_share_of_net_saving": round(min(by_code.values()) / total, 8)
            if total < 0
            else None,
        }
    return out


def summary(rows, receipts, frozen):
    codes = sorted({r["code"] for r in rows})

    def select(fn):
        return group([r for r in rows if fn(r)])

    return {
        "schema": "evidence_replay.1",
        "base": "ed94fe9bbecbc9d561b3a390cb2fc1309ef8547b",
        "calls_hash": digest(frozen),
        "receipts_hash": digest(receipts),
        "corpus": {
            "documents": len(receipts),
            "no_text": sum(not x["chars"] for x in receipts),
            "extracted": sum(bool(x["band"]) for x in receipts),
            "original": sum(r["original_guide"] for r in rows),
        },
        "all": group(rows),
        "costs": costs(rows),
        "issuer_resampling": bootstrap(rows),
        "post_hoc": sensitivity(rows),
        "by_issuer": {c: select(lambda r, c=c: r["code"] == c) for c in codes},
        "without_issuer": {
            c: select(lambda r, c=c: r["code"] != c)["pairs"]["C-A"]["delta"]
            for c in codes
        },
        "by_year": {
            y: select(lambda r, y=y: r["target"][:4] == y)
            for y in ("2024", "2025", "2026")
        },
        "before_2024": select(lambda r: r["target"] < "2024"),
        "common_window": select(lambda r: r["target"] >= "2024Q3"),
        "excluding_original_examples": select(
            lambda r: panel.cohort(r["code"], r["target"]) != "development"
        ),
        "later": select(lambda r: panel.cohort(r["code"], r["target"]) == "later"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    d = parser.parse_args().folder
    frozen = json.loads((d / "calls.json").read_text())
    docs = json.loads((d / "receipts.json").read_text())
    rows = score(frozen, docs)
    save(d / "scored.json", rows)
    save(d / "summary.json", summary(rows, docs, frozen))
