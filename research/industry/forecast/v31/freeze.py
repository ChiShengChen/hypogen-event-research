"""Seal product outputs for each arm. Neither the data cache nor new labels are read here."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from hashlib import sha256

from research_app import risk_budget as rb

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, old
from ..v29.freeze import peers
from ..v30 import freeze as prior
from .data import BLOCKS, DEV, HERE, inputs

SETTINGS = {
    "v30": ("off", "0.01"),
    "v31": ("downside", "0.01"),
    "veto": ("veto", "0.01"),
    "higher": ("off", "0.02"),
}
ARMS = (*SETTINGS, "free")


def config(panel, books):
    return dict(
        panel=panel,
        protocol=sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        roster=digest(old.read(HERE / "slates.json")),
        screen=digest(old.read(HERE / panel / "screen.json")) if panel in BLOCKS else None,
        inputs=digest(books),
        peers=digest(peers().model_dump(mode="json")),
        settings={k: list(v) for k, v in SETTINGS.items()},
        cutoff="each_event_filing",
        cap=2,
        rethink="0",
        baseline="seasonal",
    )


def request(item, arm, *, cap=2, settings=SETTINGS):
    snapshot = rb.Snapshot.model_validate(item["snapshot"])
    guard, price = settings[arm]
    batch = rb.Batch(
        snapshots=[snapshot],
        pool=peers(),
        policy="think_or_ask",
        additional_budget=cap,
        cost_eps=price,
        rethink_cost_eps="0",
        baseline_mode="seasonal",
        base_filings={snapshot.issuer: item["filing"]},
        acquisition_guard=guard,
        compare_reuse=True,
    )
    return batch, snapshot.quarters[-1].published


def product(item, arm, *, cap=2, settings=SETTINGS):
    return rb.run(*request(item, arm, cap=cap, settings=settings))


def pack(result):
    (row,) = result["cases"].values()
    decision = row["decision"]
    return dict(
        eps=row["eps"],
        asks=[[s["driver"], s["answer"]["applied"]] for s in result["steps"]],
        rethink=decision["candidate"]["weight"] if decision["action"] == "rethink" else None,
    )


def single(job):
    key, item = job
    runs = {arm: product(item, arm) for arm in SETTINGS}
    cases = {arm: next(iter(r["cases"].values())) for arm, r in runs.items()}
    free = {r["no_extra"]["eps"] for r in cases.values()}
    shifts = {r["baseline"]["seasonal_delta"] for r in cases.values()}
    if len(free) != 1 or len(shifts) != 1:
        raise ValueError("The initial fallback or the terminal adjustment differs across arms")
    arms = {arm: pack(run) for arm, run in runs.items()}
    row = cases["v31"]
    steps = runs["v31"]["steps"]
    checks = []
    for i, check in enumerate(row["guard_checks"]):
        menu = steps[i - 1]["next_candidates"] if i else row["candidates"]
        original = next(r for r in menu if r["original_rank"] == 1)
        checks.append(
            dict(
                **check,
                original_penalty_eps=original["downside"]["penalty_eps"],
                penalty_eps=menu[0]["downside"]["penalty_eps"],
            )
        )
    output = dict(cik=row["cik"], arms=arms, free=free.pop(), shift=shifts.pop(), checks=checks)
    validate(output)
    return key, output, {a: digest(run) for a, run in runs.items()}


def validate(row):
    if row["arms"].keys() != SETTINGS.keys():
        raise ValueError("Wrong study arms")
    for arm, a in row["arms"].items():
        asks = a["asks"]
        if len(asks) > 2 or len({k for k, _ in asks}) != len(asks):
            raise ValueError("Invalid number of reads")
        for i, (driver, ok) in enumerate(asks):
            if driver not in rb.seq.DRIVERS or driver == "revenue" or type(ok) is not bool:
                raise ValueError("Invalid field")
            if not ok and i != len(asks) - 1:
                raise ValueError("Continued after a failed attempt")
        if not asks and a["eps"] != row["free"]:
            raise ValueError("Changed free fallback")
        if a["rethink"] is not None:
            allowed = ("0.25", "0.75") if asks else ("0.5", "0.75")
            if a["rethink"] not in allowed or len(asks) == 2 or (asks and not asks[-1][1]):
                raise ValueError("Invalid rethinking path")
    paid = row["arms"]["v31"]["asks"]
    if not len(paid) <= len(row["checks"]) <= min(2, len(paid) + 1):
        raise ValueError("Missing pre-read decision")
    for i, c in enumerate(row["checks"]):
        raw, net = D(c["raw_surplus_eps"]), D(c["surplus_eps"])
        first, chosen = D(c["original_penalty_eps"]), D(c["penalty_eps"])
        if (net > 0) != (i < len(paid)) or (i < len(paid) and paid[i][0] != c["proposed"]):
            raise ValueError("Unjustified action")
        if (
            c["blocked"] != (raw > 0 >= net)
            or c["changed"] != (c["original"] != c["proposed"])
            or min(first, chosen) < 0
            or net < raw - first
            or net + chosen > raw
            or (not c["changed"] and (net != raw - first or chosen != first))
        ):
            raise ValueError("Inconsistent guard accounting")


def prior_check(panel, cases, traces):
    """Check every field and forecast via the original full V30 product trace."""
    original = prior.frozen(prior.BLOCKS[DEV.index(panel)])
    if digest({k: v["v30"] for k, v in traces.items()}) != original["trace"]:
        raise ValueError("V30 product trace differs")
    for key, locked in checked(original).items():
        row = cases[key]
        if locked["eps"]["seasonal"] != row["arms"]["v30"]["eps"] or (
            D(locked["no_extra"]) + D(row["shift"]) != D(row["free"])
        ):
            raise ValueError("Different development benchmark")


def frozen(panel):
    lock = old.read(HERE / panel / "forecasts.json")
    rows, books = checked(lock), inputs(panel)
    if config(panel, books) != lock["config"] or list(books) != list(rows):
        raise ValueError("Invalid study mask or configuration")
    for k, row in rows.items():
        if row["cik"] != books[k]["snapshot"]["cik"]:
            raise ValueError("Wrong issuer")
        validate(row)
    return lock


def run(panel, action, workers):
    books = inputs(panel)
    rows, traces = {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for k, row, trace in pool.map(single, books.items(), chunksize=3):
            rows[k], traces[k] = row, trace
            if len(rows) % 100 == 0:
                print(panel, len(rows), "of", len(books), flush=True)
    if panel in DEV:
        prior_check(panel, rows, traces)
    obj = dict(config=config(panel, books), trace=digest(traces), fingerprint=digest(rows), cases=rows)
    if action == "seal":
        root = HERE / panel
        root.mkdir(exist_ok=True)
        persist(root / "forecasts.json", obj)
    if obj != frozen(panel):
        raise ValueError("Prediction drift")
    print(action, panel, len(rows), digest(obj), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "verify"])
    parser.add_argument("--panels", choices=BLOCKS + DEV, nargs="+", default=BLOCKS + DEV)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    for panel in args.panels:
        run(panel, args.action, args.workers)
