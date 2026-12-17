"""Descriptive checks only. Separate the size of a revenue-only miss from its avoidable part."""

import argparse
from decimal import Decimal as D
from statistics import mean

from ..holdout.prepare import persist
from ..lock import digest, fmt, old, previous
from .data import HERE, PANELS


def profile(rows, group):
    records = [r for k, r in rows.items() if k in group]
    if not records:
        return {"n": 0}
    return dict(
        n=len(records),
        revenue_mae=fmt(mean(D(r["anchor_error"]) for r in records)),
        followup_mae=fmt(mean(D(r["followup_error"]) for r in records)),
        mean_benefit=fmt(mean(D(r["benefit"]) for r in records)),
        helped=sum(D(r["benefit"]) > 0 for r in records),
        harmed=sum(D(r["benefit"]) < 0 for r in records),
    )


def sensitivity(cards, changes):
    """Diagnostic only. Remove a scored issuer, retaining the original assignment."""
    total = sum(changes.values())
    largest = max(changes, key=lambda k: abs(changes[k]))
    leave = {k: (total - v) / (len(changes) - 1) for k, v in changes.items()}
    paired = previous.paired([(cards[k]["cik"], v) for k, v in changes.items()])
    return dict(
        **paired,
        largest=largest,
        change=fmt(changes[largest]),
        without_largest=fmt(leave[largest]),
        remove_min=fmt(min(leave.values())),
        remove_max=fmt(max(leave.values())),
        helped=sum(x < 0 for x in changes.values()),
        harmed=sum(x > 0 for x in changes.values()),
    )


def describe(panel):
    root = HERE / panel
    allocation = old.read(root / "allocation.json")
    scores = old.read(root / "results.json")
    forecasts = old.read(root / "forecasts.json")
    if digest(allocation) != forecasts["plan"] or digest(forecasts) != scores["forecast"]:
        raise ValueError("Changed panel")
    choices = allocation["menus"]["50"]["allocation"]
    high = choices["risk"].keys()
    rows = scores["cases"]
    groups = {"high": profile(rows, high), "rest": profile(rows, rows.keys() - high)}
    switches = {}
    for k in sorted(choices["reserve"].keys() ^ choices["gain"].keys()):
        added = k in choices["reserve"]
        card = allocation["cases"][k]
        loss = (-1 if added else 1) * D(rows[k]["benefit"]) if k in rows else None
        switches[k] = dict(
            change="add" if added else "remove",
            driver=card["candidates"][0]["driver"],
            risk=card["risk_eps"],
            predicted_gain=card["candidates"][0]["gain_eps"],
            change_in_loss=fmt(loss) if loss is not None else None,
        )
    effect = sum(D(r["change_in_loss"]) for r in switches.values() if r["change_in_loss"] is not None)
    if fmt(D(effect) / len(rows)) != scores["budgets"]["50"]["reserve_minus_gain"]["delta"]:
        raise ValueError("Swaps did not explain the main estimate")
    gain = {k: -D(r["benefit"]) if k in choices["gain"] else D(0) for k, r in rows.items()}
    menu = allocation["menus"]["50"]
    chance = D(menu["used"]) / max(1, menu["eligible"])
    vs_random = {k: gain[k] + chance * D(r["benefit"]) for k, r in rows.items()}
    return dict(
        scores=digest(scores),
        risk_groups=groups,
        gain_minus_revenue=sensitivity(allocation["cases"], gain),
        gain_minus_random=sensitivity(allocation["cases"], vs_random),
        cases=switches,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["save", "verify"])
    args = parser.parse_args()
    for panel in PANELS:
        data = describe(panel)
        path = HERE / panel / "diagnostics.json"
        if args.action == "save":
            persist(path, data)
        elif data != old.read(path):
            raise ValueError("Changed diagnostics")
        print(panel, data["risk_groups"])
