"""Illustrate the motivating MPC error on the already evaluated V27.6 panel, never used for scoring."""

import argparse
from decimal import Decimal as D

from research_app import risk_budget as rb

from ..holdout import experiment
from ..holdout.prepare import persist
from ..lock import checked, fmt, old
from .data import HERE, cutoff

FILE = HERE / "mpc.json"


def development():
    books = experiment.load_inputs()
    n = len(books)
    batch = rb.Batch(snapshots=list(books.values()), pool=experiment.pool(), additional_budget=n // 2)
    cards, readers = rb.prepare(batch, cutoff("fresh"))
    ticker = "MPC"
    card = cards[ticker]
    selected = {p: rb.allocate(cards, n // 2, p).get(ticker) for p in ("gain", "risk", "reserve")}
    rank = {p: list(rb.allocate(cards, n, p)).index(ticker) + 1 for p in ("gain", "risk")}
    y = D(checked(old.read(experiment.HERE / "outcomes.json"))[ticker]["quarter"]["eps"])
    original = checked(old.read(experiment.LOCK))[ticker]
    if card["anchor_eps"] != original["eps"]["v27_one"]:
        raise ValueError("Revenue estimate changed")
    # Each counterfactual starts again from the same revenue anchor. No second result informs another.
    alternatives = {}
    for row in card["candidates"]:
        attempt = rb.extra(readers[ticker], row["driver"])
        alternatives[row["driver"]] = dict(**attempt, error=fmt(abs(D(attempt["eps"]) - y)))
    return dict(
        panel="V27.6 development only",
        companies=n,
        extras=n // 2,
        cases={
            ticker: dict(
                **card,
                selected=selected,
                rank=rank,
                actual=fmt(y),
                anchor_error=fmt(abs(D(card["anchor_eps"]) - y)),
                chosen=card["candidates"][0]["driver"],
                counterfactuals=alternatives,
            )
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    data = development()
    if args.action == "save":
        persist(FILE, data)
    elif old.read(FILE) != data:
        raise ValueError("Different development replay")
    print(data["cases"]["MPC"]["counterfactuals"])
