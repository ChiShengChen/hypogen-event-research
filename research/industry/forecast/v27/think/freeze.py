"""Publish masked revenue bids, then freeze the decisions of every arm without importing labels."""

import argparse
from decimal import Decimal as D
from hashlib import sha256

from research_app import risk_budget as rb
from research_app import think_or_ask as think

from ..budget.data import cutoff
from ..holdout.experiment import pool
from ..holdout.prepare import persist
from ..lock import checked, digest, old
from .data import HERE, PANELS, folder, load, slate, window

PRICES = (("0.01", "0"), ("0", "0"), ("0.02", "0"), ("0.01", "0.002"))
PRIMARY = "100/0.01/0"


def plan(panel):
    inputs = load(panel)
    peers = pool()
    request = rb.Batch(
        snapshots=list(inputs.values()), pool=peers, policy="think_or_ask", additional_budget=len(inputs)
    )
    at = cutoff(window(panel))
    cards, readers = rb.prepare(request, at)
    docs = ["PLAN.md"] + (["FOLLOWUP.md"] if panel == "followup" else [])
    return dict(
        protocol={p: sha256((HERE / p).read_bytes()).hexdigest() for p in docs},
        cutoff=at.isoformat(),
        slate=digest(slate(panel)),
        snapshot=digest(inputs),
        screen=digest(old.read(folder(panel) / "screen.json")),
        reference=digest(peers.model_dump(mode="json")),
        fingerprint=digest(cards),
        cases=cards,
    ), readers


def run(cards, readers, mode, cap, ask_cost, think_cost):
    fallback = None if mode == "v278" else think.choices(cards, readers, think_cost, mode=mode)
    path = rb.schedule(cards, readers, cap, revisit=True, cost=ask_cost, fallback=fallback)
    estimates = {k: v["anchor_eps"] for k, v in cards.items()}
    choices = []
    for step in path["steps"]:
        k = step["issuer"]
        if estimates[k] != step["before_eps"]:
            raise ValueError("Broken forecast chain")
        estimates[k] = step["answer"]["eps"]
        choices.append([k, step["driver"], step["answer"]["applied"]])
    reweighted = {}
    for k, d in path.get("terminal", {}).items():
        if estimates[k] != d["before_eps"]:
            raise ValueError("Invalid terminal state")
        if d["action"] == "rethink":
            reweighted[k] = d["candidate"]["weight"]
        estimates[k] = d["eps"]
    return dict(asks=choices, rethink=reweighted, eps=estimates), path


def alternatives(cards, readers, path):
    """Probe a runner-up only for eligible successful first asks after all paths close."""
    seen = set()
    records = {}
    for step in path["steps"]:
        k = step["issuer"]
        menu = cards[k]["candidates"]
        if k not in seen and step["answer"]["applied"] and len(menu) > 1:
            records[k] = dict(chosen=step["answer"], runner_up=rb.extra(readers[k], menu[1]["driver"]))
        seen.add(k)
    return records


def simulate(locked, readers):
    cards = checked(locked)
    n = len(cards)
    trials, paths, ids = {}, {}, {}
    rows = {k: dict(eps={}) for k in cards}

    def record(result):
        key = digest(result)
        if key not in ids:
            code = f"p{len(ids):02d}"
            ids[key] = code
            paths[code] = dict(asks=result["asks"], rethink=result["rethink"])
            for k, v in result["eps"].items():
                rows[k]["eps"][code] = v
        return ids[key]

    for pct in (100, 50):
        cap = n * pct // 100
        for ask, rethink in PRICES:
            name = f"{pct}/{ask}/{rethink}"
            spec = dict(cap=cap, ask_cost=ask, rethink_cost=rethink, methods={})
            trials[name] = spec
            menu = spec["methods"]
            for arm, policy, limit in (
                ("revenue", "v278", 0),
                ("rethink_only", "joint", 0),
                ("v278", "v278", cap),
                ("terminal", "terminal", cap),
                ("after_first", "after_first", cap),
                ("joint", "joint", cap),
            ):
                result, path = run(cards, readers, policy, limit, D(ask), D(rethink))
                menu[arm] = record(result)
                if arm == "joint" and name == PRIMARY:
                    primary = path
            baseline = paths[menu["v278"]]["asks"]
            if baseline != paths[menu["terminal"]]["asks"]:
                raise ValueError("Terminal ablation changed the paid trajectory")
            count = len(paths[menu["joint"]]["asks"])
            if count <= len(baseline):
                same, _ = run(cards, readers, "v278", count, D(ask), D(rethink))
                if same["asks"] != baseline[:count]:
                    raise ValueError("Equal-count control changed prefix")
                menu["equal"] = record(same)

    controls = alternatives(cards, readers, primary)
    for k, item in rows.items():
        item["decision"] = primary["terminal"][k]
        item["runner"] = controls.get(k)
    return dict(
        plan=digest(locked),
        trials=trials,
        paths=paths,
        steps=primary["steps"],
        stopped=primary["stopped"],
        next_action=primary["next_action"],
        fingerprint=digest(rows),
        cases=rows,
    )


def frozen(panel, action="verify"):
    root = folder(panel)
    lock, readers = plan(panel)
    if action == "allocate":
        persist(root / "allocation.json", lock)
        return lock, None
    if lock != old.read(root / "allocation.json"):
        raise ValueError("Changed initial allocation")
    forecast = simulate(lock, readers)
    if action == "predict":
        persist(root / "forecasts.json", forecast)
    elif forecast != old.read(root / "forecasts.json"):
        raise ValueError("Changed frozen policies")
    return lock, forecast


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("action", choices=["allocate", "predict", "verify"])
    args = parser.parse_args()
    locked, forecast = frozen(args.panel, args.action)
    print(
        args.panel,
        args.action,
        len(locked["cases"]),
        locked["fingerprint"],
        forecast and forecast["fingerprint"],
    )
