"""Record masked product decisions and all four estimates without importing outcomes."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256

from research_app import risk_budget as rb

from ..v27.holdout.experiment import pool
from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, old
from ..v27.think.freeze import PRIMARY
from .data import DEV, EARLIER, HERE, PANELS, cutoff, load, prev
from .filings import filings


def contract(panel, inputs, records, peers):
    paths = ["PLAN.md"] + (["EARLIER.md"] if panel in EARLIER else [])
    return {
        "panel": panel,
        "protocol": {p: sha256((HERE / p).read_bytes()).hexdigest() for p in paths},
        "cutoff": cutoff(panel).isoformat(),
        "snapshot": digest(inputs),
        "filings": digest(records),
        "peers": digest(peers.model_dump(mode="json")),
        "cost_eps": "0.01",
        "rethink_cost_eps": "0",
        "budget": len(inputs),
    }


def check_development(panel, cases, path):
    """The original decision sequence and EPS must be identical to the archived V27.9 arm."""
    prior = old.read(prev.folder(panel.removeprefix("dev_")) / "forecasts.json")
    rows = checked(prior)
    key = prior["trials"][PRIMARY]["methods"]["joint"]
    if prior["paths"][key] != path or {k: r["eps"][key] for k, r in rows.items()} != {
        k: r["eps"]["original"] for k, r in cases.items()
    }:
        raise ValueError("Changed V27.9 development path")


def predict(panel):
    inputs = load(panel)
    records = filings(panel, inputs)
    peers = pool()
    config = contract(panel, inputs, records, peers)
    req = rb.Batch(
        snapshots=list(inputs.values()),
        pool=peers,
        additional_budget=config["budget"],
        policy="think_or_ask",
        baseline_mode="tagged",
        base_filings=records,
        cost_eps=config["cost_eps"],
        rethink_cost_eps=config["rethink_cost_eps"],
    )
    result = rb.run(req, cutoff(panel))
    cases, rethink = {}, {}
    for k, row in result["cases"].items():
        audit = row["baseline"]
        choice = row["decision"]
        if choice["eps"] != audit["original_eps"] or row["eps"] != audit["tagged_eps"]:
            raise ValueError("Unlinked terminal forecast")
        if choice["action"] == "rethink":
            rethink[k] = choice["candidate"]["weight"]
        eps = {name: audit[name + "_eps"] for name in ("original", "statistical", "tagged")}
        cases[k] = {
            "cik": row["cik"],
            "source": audit["base"]["source"],
            "period": row["period"],
            "eps": {"revenue": row["anchor_eps"], **eps},
            "margin": audit["margin"],
            "band": audit["band"],
            "status": audit["status"],
            "selected": audit["selected"],
            "statistical_delta": audit["statistical_delta"],
            "tagged_delta": audit["tagged_delta"],
            "audit": digest(audit),
        }
    path = {
        "asks": [[s["issuer"], s["driver"], s["answer"]["applied"]] for s in result["steps"]],
        "rethink": rethink,
    }
    if panel in DEV:
        check_development(panel, cases, path)
    return {
        "config": config,
        "path": path,
        "stopped": result["stopped"],
        "trace": digest(result),
        "fingerprint": digest(cases),
        "cases": cases,
    }


def frozen(panel):
    inputs = load(panel)
    lock = old.read(HERE / panel / "forecasts.json")
    if lock["config"] != contract(panel, inputs, filings(panel, inputs), pool()):
        raise ValueError("Protocol or inputs changed")
    if {k: r["cik"] for k, r in checked(lock).items()} != {k: b["cik"] for k, b in inputs.items()}:
        raise ValueError("Frozen issuers changed")
    return lock


def run(panel, *, action):
    data = predict(panel)
    if action == "seal":
        persist(HERE / panel / "forecasts.json", data)
    if frozen(panel) != data:
        raise ValueError("Forecast or action sequence changed")
    print(action, panel, len(data["cases"]), len(data["path"]["asks"]), digest(data), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "verify"])
    parser.add_argument("--panels", nargs="+", default=list(PANELS), choices=PANELS)
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        list(executor.map(partial(run, action=args.action), args.panels))
