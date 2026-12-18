"""Exploratory controls added after scoring. Apply the same statistical shift with cheaper decisions."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from statistics import mean

from research_app import risk_budget as rb

from ..v27.holdout.experiment import pool
from ..v27.holdout.prepare import persist
from ..v27.lock import active, checked, digest, fmt, old
from .data import EARLIER, HERE, ROTATED, STRESS, Snapshot, cutoff, load
from .freeze import frozen
from .outcomes import validate
from .score import compare

PANELS = ROTATED | STRESS | EARLIER
ARMS = ("original", "statistical", "seasonal_clip", "revenue_clip", "rethink_clip")


def control(panel):
    inputs = load(panel)
    lock = frozen(panel)
    req = rb.Batch(
        snapshots=list(inputs.values()),
        pool=pool(),
        additional_budget=0,
        policy="think_or_ask",
        baseline_mode="statistical",
        cost_eps="0.01",
        rethink_cost_eps="0",
    )
    result = rb.run(req, cutoff(panel))
    if result["allocated"] != 0 or result["queries"] != len(inputs):
        raise ValueError("Unexpected extra query")
    cases = {}
    for k, x in checked(lock).items():
        forecast = result["cases"][k]
        if forecast["anchor_eps"] != x["eps"]["revenue"] or (
            forecast["baseline"]["statistical_delta"] != x["statistical_delta"]
        ):
            raise ValueError("Different revenue estimate or adjustment")
        book = Snapshot.model_validate(inputs[k])
        _, _, base, _ = active.context(book.quarters, cutoff(panel), None)
        shift = D(x["statistical_delta"])
        cases[k] = {
            "seasonal_clip": fmt(D(fmt(base.net / base.shares)) + shift),
            "revenue_clip": fmt(D(x["eps"]["revenue"]) + shift),
            "rethink_clip": forecast["eps"],
        }
    data = {"forecast": digest(lock), "trace": digest(result), "fingerprint": digest(cases), "cases": cases}
    persist(HERE / panel / "controls.json", data)
    print(panel, len(cases), flush=True)


def rows(panel):
    lock = frozen(panel)
    prices = lock["config"]
    labels = old.read(HERE / panel / "outcomes.json")
    actual = validate(panel, lock, labels)
    extra = old.read(HERE / panel / "controls.json")
    if extra["forecast"] != digest(lock) or checked(extra).keys() != lock["cases"].keys():
        raise ValueError("Control inputs changed")
    records = []
    books = load(panel)
    for k, y in actual.items():
        book = Snapshot.model_validate(books[k])
        _, _, base, _ = active.context(book.quarters, cutoff(panel), None)
        eps = lock["cases"][k]["eps"] | extra["cases"][k]
        loss = {arm: fmt(abs(y - D(eps[arm]))) for arm in ARMS}
        records.append(
            {
                "cik": book.cik,
                "issuer": k,
                "eps": eps,
                "loss": loss,
                "scale": base.revenue / base.shares,
            }
        )
    n = len(books)
    paid = D(prices["cost_eps"]) * len(lock["path"]["asks"])
    return records, n, paid


def evaluate(batches):
    cases = [r for records, _, _ in batches for r in records]
    n = sum(size for _, size, _ in batches)
    cost = sum(paid for _, _, paid in batches) / n
    losses = {arm: [D(r["loss"][arm]) for r in cases] for arm in ARMS}
    diffs = {}
    for arm in ARMS[2:]:
        d = compare(cases, "statistical", arm)
        if arm != "seasonal_clip":
            d["adjusted_delta"] = fmt(mean(losses["statistical"]) - mean(losses[arm]) + cost)
            if d["ci95"]:
                d["adjusted_ci95"] = [fmt(D(str(v)) + cost) for v in d["ci95"]]
        diffs[arm] = d
    return {
        "matched": len(cases),
        "eligible": n,
        "extra_cost_per_eligible": fmt(cost),
        "mae": {arm: fmt(mean(vals)) for arm, vals in losses.items()},
        "error_pct_base_sales_per_share": {
            arm: fmt(mean(100 * v / r["scale"] for v, r in zip(vals, cases))) for arm, vals in losses.items()
        },
        "statistical_minus": diffs,
    }


def summarize():
    values = {p: rows(p) for p in PANELS}
    return {
        "status": "post_hoc",
        "cases": {
            **{p: evaluate([values[p]]) for p in ROTATED},
            "scheduled_2025": evaluate([values[p] for p in STRESS]),
            "extension": evaluate([values[p] for p in EARLIER]),
            **{
                str(y): evaluate([values[p] for p, (_, year, _) in EARLIER.items() if year == y])
                for y in (2022, 2023, 2024)
            },
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--score-only", action="store_true")
    args = parser.parse_args()
    if not args.score_only:
        with ProcessPoolExecutor(max_workers=args.workers) as workers:
            list(workers.map(control, PANELS))
    persist(HERE / "controls.json", summarize())
