"""Report acquisition utility separately from incremental value prediction accuracy."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from statistics import mean

from research_app import voi_calibration as voi

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v31 import score as metrics
from . import training
from .data import BLOCKS, HERE, inputs
from .freeze import ARMS, frozen
from .outcomes import actual

PREDICTORS = ("calibrated", "raw", "quarter", "zero")
CONTROLS = ("v31", "v30", "higher", "quarter", "free")


def audit_one(job):
    """Measure a single extra and immediate terminal action after policy paths have been sealed."""
    key, book, target, record = job
    _, row = training.enumerate_paths(key, book, target)
    root = {p[1]: p for p in row["paths"] if not p[0]}
    if (
        set(root) != {c["driver"] for c in record["menus"][0]}
        or D(row["free"][1]) + D(record["shift"]) != D(record["free"])
        or row["shifts"]["seasonal"] != record["shift"]
    ):
        raise ValueError("Candidate set or stop alternative changed")
    values = []
    for c in record["menus"][0]:
        action = root[c["driver"]]
        cell, raw, value = voi.observation(row, action, "seasonal", D(0))
        if fmt(raw) != c["raw_eps"] or cell[2] != c["band"]:
            raise ValueError("Changed pre-read estimate")
        values.append(
            dict(
                driver=c["driver"],
                band=cell[2],
                raw=fmt(raw),
                calibrated=c["value_eps"],
                supported=c["supported"],
                applied=action[3],
                realized=fmt(value),
            )
        )
    return key, values


def policy(rows):
    valid = [r for r in rows if "loss" in r]
    if not valid or len(valid) != len({(r["cik"], r["end"]) for r in valid}):
        raise ValueError("Repeated or missing outcomes")
    return dict(
        eligible=len(rows),
        firms=len({r["cik"] for r in rows}),
        matched=len(valid),
        issuers=len({r["cik"] for r in valid}),
        arms={a: metrics.arm_stats(rows, valid, a) for a in ARMS},
        v32_minus={a: metrics.compare(rows, a, treatment="v32", seed=32) for a in CONTROLS},
        equal_attempts={a: metrics.equal_cost(rows, a, treatment="v32") for a in CONTROLS if a != "free"},
        first_purchases=dict(Counter(r["paths"]["v32"][0] for r in rows if r["paths"]["v32"])),
        paid_without_old_bid=sum(
            D(c["raw_surplus_eps"]) <= 0 for r in rows for c in r["checks"][: r["asks"]["v32"]]
        ),
        replaced=sum(c["changed"] for r in rows for c in r["checks"][: r["asks"]["v32"]]),
    )


def by_option(c):
    raw, actual = D(c["raw"]), D(c["realized"])
    guesses = dict(raw=raw, quarter=raw / 4, zero=D(0), calibrated=D(c["calibrated"]))
    return {k: (v - actual) ** 2 for k, v in guesses.items()}


def calibration(rows):
    """One vote per event, not per action. Include rejected, failed and negative-value options."""
    eligible = [r for r in rows if r.get("options")]
    if not eligible:
        raise ValueError("No candidate values")
    events = []
    groups = defaultdict(list)
    for row in eligible:
        errors = []
        for c in row["options"]:
            groups[c["band"]].append(c)
            errors.append(by_option(c))
        events.append((row["cik"], {k: mean(e[k] for e in errors) for k in PREDICTORS}))
    losses = {k: fmt(mean(e[k] for _, e in events)) for k in PREDICTORS}
    contrasts = {}
    for k in PREDICTORS[1:]:
        diffs = defaultdict(list)
        for cik, errors in events:
            diffs[cik].append(errors["calibrated"] - errors[k])
        clusters = [(sum(g), 0, len(g)) for g in diffs.values()]
        contrasts[k] = dict(
            delta=fmt(sum(x for x, _, n in clusters) / len(events)),
            ci95=metrics.intervals(clusters, seed=32)["mae"],
        )
    bands = {}
    for name, cs in groups.items():
        bands[name] = dict(
            n=len(cs),
            supported=sum(c["supported"] for c in cs),
            failed=sum(not c["applied"] for c in cs),
            positive=sum(D(c["realized"]) > 0 for c in cs),
            **{k: fmt(mean(D(c[k]) for c in cs)) for k in ("raw", "calibrated", "realized")},
        )
    return dict(
        events=len(events),
        issuers=len(set(c for c, _ in events)),
        options=sum(len(v) for v in groups.values()),
        mse=losses,
        calibrated_minus=contrasts,
        bands=bands,
    )


def study(workers):
    # Validate both seals before any diagnostic branch is evaluated.
    locks = {p: frozen(p) for p in BLOCKS}
    keys = [{v["cik"] for v in checked(lock).values()} for lock in locks.values()]
    if keys[0] & keys[1] or set.union(*keys) & {r["cik"] for r in voi.archive()}:
        raise ValueError("Repeated issuer")
    sources, cohorts, ledger = {}, {}, {}
    for p, lock in locks.items():
        targets, source = actual(p, lock)
        books = inputs(p)
        rows, sources[p] = metrics.unpack(lock, targets, source)
        jobs = [(key, books[key], target, lock["cases"][key]) for key, target in targets.items()]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            options = dict(pool.map(audit_one, jobs, chunksize=3))
        for row in rows:
            if "loss" in row:
                row["options"] = options[row["key"]]
                ledger[p + "/" + row["key"]] = row["options"]
        cohorts[p] = rows
    summary = {}
    for p, rows in {"primary": [r for group in cohorts.values() for r in group], **cohorts}.items():
        summary[p] = dict(**policy(rows), calibration=calibration(rows))
    return (
        dict(price=str(metrics.PRICE), sources=sources, fingerprint=digest(summary), cases=summary),
        dict(sources=sources, fingerprint=digest(ledger), cases=ledger),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    report, ledger = study(args.workers)
    for filename, obj in [("summary", report), ("options", ledger)]:
        path = HERE / (filename + ".json")
        if args.write:
            persist(path, obj)
        if old.read(path) != obj:
            raise ValueError("Study changed")
    for name, r in checked(report).items():
        print(name, r["matched"], r["arms"]["v32"], r["v32_minus"]["v31"], flush=True)
