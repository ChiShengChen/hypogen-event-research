"""Rebuild product paths and controls solely from the masked, dated inputs."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from functools import lru_cache, partial
from hashlib import sha256

from research_app import risk_budget as rb

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v28 import freeze as v28
from .data import HERE, TRANSFER, Snapshot, archive, calendar, experiment, transfer

EVAL = ("calendar", *TRANSFER)
DEV = tuple("dev-" + k for k in archive.PANELS)
ARMS = ("adaptive", "statistical", "original", "half", "net", "binary")


@lru_cache(maxsize=1)
def peers():
    return experiment.pool()


def inputs(panel):
    if panel == "calendar":
        return calendar(), None
    if panel in TRANSFER:
        return transfer(panel)
    name = panel.removeprefix("dev-")
    return archive.load(name), archive.cutoff(name)


def config(panel, books, cutoff):
    return {
        "panel": panel,
        "protocol": sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        "cutoff": cutoff.isoformat() if cutoff else "each_event_filing",
        "budget": len(books) if cutoff else "2_per_issuer",
        "ask": "0.01",
        "rethink": "0",
        "inputs": digest(books),
        "pool": digest(peers().model_dump(mode="json")),
    }


def pack(item):
    a, alternative = item["baseline"], item["no_extra"]
    p = a["persistence"]
    base, shift = D(a["original_eps"]), D(a["statistical_delta"])
    net = binary = D(".5")
    if "support" in p:
        net = D(p["support"]["net"])
        binary = D(int(p["same_side"]))
    eps = {k: a[k + "_eps"] for k in ("original", "statistical", "adaptive")}
    for arm, retained in [("half", D(".5")), ("net", net), ("binary", binary)]:
        eps[arm] = fmt(base + D(fmt(shift * (1 - retained))))
    if eps["adaptive"] != item["eps"] or a["original_eps"] != item["decision"]["eps"]:
        raise ValueError("Broken terminal forecast")
    return {
        "cik": item["cik"],
        "eps": eps,
        "no_extra": alternative["before_baseline"],
        "status": p["status"],
        "retained": p["retained"],
        "support": p.get("support"),
        "intervening": [x["period_end"] for x in p["intervening"]],
        "edge": p.get("edge"),
        "side": p.get("side"),
        "excess": p.get("excess"),
        "audit": digest(a),
        "asks": len(item["followups"]),
    }


def run_batch(books, cutoff, cap):
    req = rb.Batch(
        snapshots=list(books.values()),
        pool=peers(),
        policy="think_or_ask",
        additional_budget=cap,
        cost_eps="0.01",
        rethink_cost_eps="0",
        baseline_mode="adaptive",
        compare_reuse=True,
    )
    result = rb.run(req, cutoff)
    cases = {k: pack(r) for k, r in result["cases"].items()}
    path = {
        "asks": [[s["issuer"], s["driver"], s["answer"]["applied"]] for s in result["steps"]],
        "rethink": {
            k: r["decision"]["candidate"]["weight"]
            for k, r in result["cases"].items()
            if r["decision"]["action"] == "rethink"
        },
    }
    return cases, path, digest(result)


def single(pair):
    key, raw = pair
    book = Snapshot.model_validate(raw)
    rows, path, trace = run_batch({book.issuer: book}, book.quarters[-1].published, 2)
    return key, rows[book.issuer], path, trace


def check_v28(panel, rows, path):
    prior = v28.frozen(panel.removeprefix("dev-"))
    if prior["path"] != path:
        raise ValueError("Changed paid or rethink path")
    for k, r in checked(prior).items():
        if any(rows[k]["eps"][name] != r["eps"][name] for name in ("statistical", "original")):
            raise ValueError("V28 forecast changed")


def predict(panel, workers=1):
    books, at = inputs(panel)
    if panel == "calendar":
        cases, traces, path = {}, {}, {}
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for key, row, actions, trace in pool.map(single, books.items(), chunksize=4):
                cases[key], path[key], traces[key] = row, actions, trace
                if len(cases) % 100 == 0:
                    print(len(cases), "predictions", flush=True)
        trace = digest(traces)
    else:
        cases, path, trace = run_batch(books, at, len(books))
        if panel in DEV:
            check_v28(panel, cases, path)
    return {
        "config": config(panel, books, at),
        "path": path,
        "trace": trace,
        "fingerprint": digest(cases),
        "cases": cases,
    }


def frozen(panel):
    books, at = inputs(panel)
    lock = old.read(HERE / panel / "forecasts.json")
    rows = checked(lock)
    if lock["config"] != config(panel, books, at) or (
        {k: r["cik"] for k, r in rows.items()} != {k: b["cik"] for k, b in books.items()}
    ):
        raise ValueError("Changed protocol or cohort")
    return lock


def run(panel, *, action, workers=1):
    lock = predict(panel, workers)
    root = HERE / panel
    if action == "seal":
        root.mkdir(exist_ok=True)
        persist(root / "forecasts.json", lock)
    if frozen(panel) != lock:
        raise ValueError("Changed prediction sequence")
    print(action, panel, len(lock["cases"]), digest(lock), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "verify"))
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--study", choices=("evaluation", "development", "all"), default="all")
    args = parser.parse_args()
    if args.study != "development":
        run("calendar", action=args.action, workers=args.workers)
    panels = {"evaluation": TRANSFER, "development": DEV, "all": TRANSFER + DEV}
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(partial(run, action=args.action), panels[args.study]))
