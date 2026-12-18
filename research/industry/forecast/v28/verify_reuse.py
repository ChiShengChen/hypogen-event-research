"""Check the workbench fallback against independently run zero-budget controls."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D

from research_app import risk_budget as rb

from ..v27.holdout.experiment import pool
from ..v27.lock import checked, digest, fmt, old
from . import controls
from .data import HERE, PANELS, cutoff, load
from .filings import filings
from .freeze import frozen


def verify(panel):
    books = load(panel)
    lock = frozen(panel)
    config = lock["config"]
    request = rb.Batch(
        snapshots=list(books.values()),
        pool=pool(),
        additional_budget=config["budget"],
        policy="think_or_ask",
        baseline_mode="tagged",
        base_filings=filings(panel, books),
        cost_eps=config["cost_eps"],
        rethink_cost_eps=config["rethink_cost_eps"],
        compare_reuse=True,
    )
    result = rb.run(request, cutoff(panel))
    reference = None
    if panel in controls.PANELS:
        data = old.read(HERE / panel / "controls.json")
        if data["forecast"] != digest(lock):
            raise ValueError("Different control cohort")
        reference = checked(data)
    for k, row in result["cases"].items():
        alt = row.pop("no_extra")
        audit = row["baseline"]
        if reference is not None:
            # The independent comparison used the statistical correction for every arm.
            corrected = D(alt["eps"]) - D(audit["tagged_delta"]) + D(audit["statistical_delta"])
            if fmt(corrected) != reference[k]["rethink_clip"]:
                raise ValueError(f"Zero-budget replay differs on {panel} {k}")
    if digest(result) != lock["trace"]:
        raise ValueError("Additional output changed original product response")
    print(panel, len(books), flush=True)
    return len(books)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        print("Verified", sum(executor.map(verify, PANELS)))
