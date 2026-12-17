"""Separate the first-read allocation from second-read simulations. No outcome file is imported."""

import argparse
from hashlib import sha256

from research_app import risk_budget as rb

from ..holdout.experiment import pool
from ..holdout.prepare import persist
from ..lock import checked, digest, old
from .data import HERE, PANELS, cutoff, load, slate

POLICIES = ("gain", "reserve", "risk")
PERCENTS = (0, 25, 50, 75, 100)


def assign(cards):
    menus = {}
    available = sum(bool(r["candidates"]) for r in cards.values())
    for percent in PERCENTS:
        count = len(cards) * percent // 100
        choices = {k: rb.allocate(cards, count, k) for k in POLICIES}
        if {len(c) for c in choices.values()} != {min(available, count)}:
            raise ValueError("Unequal budgets")
        menus[str(percent)] = dict(
            requested=count, used=min(available, count), eligible=available, allocation=choices
        )
    return menus


def plan(panel):
    data = load(panel)
    peers = pool()
    batch = rb.Batch(snapshots=list(data.values()), pool=peers, additional_budget=len(data) // 2)
    cards, readers = rb.prepare(batch, cutoff(panel))
    menus = assign(cards)
    result = {
        "protocol": sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        "slate": digest(slate(panel)),
        "screen": digest(old.read(HERE / panel / "screen.json")),
        "snapshot": digest(data),
        "reference": digest(peers.model_dump(mode="json")),
        "cutoff": cutoff(panel).isoformat(),
        "menus": menus,
        "fingerprint": digest(cards),
        "cases": cards,
    }
    return result, readers


def simulate(locked, readers):
    cards = checked(locked)
    if locked["menus"] != assign(cards):
        raise ValueError("Allocation changed")
    observations = {}
    for ticker, card in cards.items():
        ranking = card["candidates"]
        observations[ticker] = rb.extra(readers[ticker], ranking[0]["driver"]) if ranking else None
    return dict(plan=digest(locked), fingerprint=digest(observations), cases=observations)


def frozen(panel, action="verify"):
    directory = HERE / panel
    lock = directory / "allocation.json"
    estimates = directory / "forecasts.json"
    original, readers = plan(panel)
    if action == "allocate":
        persist(lock, original)
        return original, None
    saved = old.read(lock)
    if saved != original:
        raise ValueError("First-stage plan mismatch")
    result = simulate(saved, readers)
    if action == "predict":
        persist(estimates, result)
    elif result != old.read(estimates):
        raise ValueError("Second-stage simulation changed")
    return saved, result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("action", choices=["allocate", "predict", "verify"])
    args = parser.parse_args()
    p, f = frozen(args.panel, args.action)
    print(args.panel, args.action, len(p["cases"]), p["fingerprint"], f and f["fingerprint"])
