"""Lock initial bids first, then the paid paths and separate counterfactuals. Never import outcomes."""

import argparse
from decimal import Decimal as D
from hashlib import sha256

from research_app import risk_budget as rb

from ..budget.data import cutoff
from ..holdout.experiment import pool
from ..holdout.prepare import persist
from ..lock import checked, digest, old
from .data import HERE, PANELS, load, slate

PRICES = ("0", "0.01", "0.02")
PRIMARY = "0.01"


def plan(panel):
    data = load(panel)
    peers = pool()
    batch = rb.Batch(
        snapshots=list(data.values()), pool=peers, additional_budget=len(data), policy="adaptive"
    )
    cards, readers = rb.prepare(batch, cutoff(panel))
    return dict(
        protocol=sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        slate=digest(slate(panel)),
        screen=digest(old.read(HERE / panel / "screen.json")),
        snapshot=digest(data),
        reference=digest(peers.model_dump(mode="json")),
        cutoff=cutoff(panel).isoformat(),
        fingerprint=digest(cards),
        cases=cards,
    ), readers


def alternatives(cards, readers, steps):
    """Probe alternatives only after the primary path is closed. No answers flow back to the policy."""
    result = {}
    for step in steps:
        k = step["issuer"]
        menu = cards[k]["candidates"]
        if k not in result:
            runner = rb.extra(readers[k], menu[1]["driver"]) if len(menu) >= 2 else None
            result[k] = dict(first=runner)
        else:
            prior = rb.attempt(readers[k], menu[0]["driver"])
            supported = {a["driver"] for a in rb.rerank(readers[k], prior)}
            static = next((a["driver"] for a in menu if a["driver"] in supported), None)
            result[k]["second"] = rb.attempt(readers[k], static, prior).answer if static else None
    return result


def simulate(locked, readers):
    cards = checked(locked)
    n = len(cards)
    rows = {k: dict(anchor_eps=v["anchor_eps"], gain=None, adaptive=[]) for k, v in cards.items()}
    paths = {}
    summaries = {}
    for mode in ("gain", "adaptive"):

        def run(budget, price, revisit=mode == "adaptive"):
            return rb.schedule(cards, readers, budget, revisit=revisit, cost=price)

        maximal = run(n, None)["steps"]
        paths[mode] = maximal
        if mode == "gain" and [s["issuer"] for s in maximal] != list(rb.allocate(cards, n, "gain")):
            raise ValueError("V27.7 gain order changed")
        for step in maximal:
            row = rows[step["issuer"]]
            if mode == "gain":
                row[mode] = step
            else:
                row[mode].append(step)
        for pct in (100, 50):
            cap = n * pct // 100
            for price in ("forced", *PRICES):
                prefix = run(cap, None if price == "forced" else D(price))
                steps = prefix.pop("steps")
                if steps != maximal[: len(steps)]:
                    raise ValueError("Decision path depends on later answers")
                summaries.setdefault(str(pct), {}).setdefault(mode, {})[price] = dict(
                    used=len(steps), cap=cap, path=digest(steps), **prefix
                )
    length = summaries["100"]["adaptive"][PRIMARY]["used"]
    controls = alternatives(cards, readers, paths["adaptive"][:length])
    for k, row in rows.items():
        row["alternatives"] = controls.get(k, {})
        if row["adaptive"] and row["adaptive"][0]["answer"] != row["gain"]["answer"]:
            raise ValueError("First answer changed between policies")
    return dict(plan=digest(locked), policies=summaries, fingerprint=digest(rows), cases=rows)


def frozen(panel, action="verify"):
    folder = HERE / panel
    planfile = folder / "allocation.json"
    predictions = folder / "forecasts.json"
    locked, readers = plan(panel)
    if action == "allocate":
        persist(planfile, locked)
        return locked, None
    if old.read(planfile) != locked:
        raise ValueError("First-stage bid mismatch")
    forecasts = simulate(locked, readers)
    if action == "predict":
        persist(predictions, forecasts)
    elif old.read(predictions) != forecasts:
        raise ValueError("Changed selections or estimates")
    return locked, forecasts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("action", choices=["allocate", "predict", "verify"])
    args = parser.parse_args()
    first, more = frozen(args.panel, args.action)
    print(args.panel, args.action, len(first["cases"]), first["fingerprint"], more and more["fingerprint"])
