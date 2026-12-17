"""Lock all initial candidate predictions and the independently run policies without new labels."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from hashlib import sha256

from research_app import voi_calibration as voi

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, old
from ..v29.freeze import peers
from ..v31 import freeze as prior
from .data import BLOCKS, HERE, inputs

SETTINGS = {
    "v32": ("calibrated", "0.01"),
    "v31": ("downside", "0.01"),
    "v30": ("off", "0.01"),
    "higher": ("off", "0.02"),
    "quarter": ("off", "0.04"),
}
ARMS = (*SETTINGS, "free")


def config(panel, books):
    return dict(
        panel=panel,
        protocol=sha256((HERE / "PLAN.md").read_bytes()).hexdigest(),
        roster=digest(old.read(HERE / "slates.json")),
        screen=digest(old.read(HERE / panel / "screen.json")),
        calibration=voi.ARCHIVE,
        inputs=digest(books),
        peers=digest(peers().model_dump(mode="json")),
        settings={k: list(v) for k, v in SETTINGS.items()},
        cutoff="each_event_filing",
        cap=2,
        rethink="0",
        baseline="seasonal",
    )


def pack_menu(menu):
    return [dict(driver=r["driver"], rank=r["original_rank"], **r["calibration"]) for r in menu]


def single(job):
    key, item = job
    runs = {a: prior.product(item, a, settings=SETTINGS) for a in SETTINGS}
    cases = {a: next(iter(r["cases"].values())) for a, r in runs.items()}
    free = {r["no_extra"]["eps"] for r in cases.values()}
    shifts = {r["baseline"]["seasonal_delta"] for r in cases.values()}
    if len(free) != 1 or len(shifts) != 1:
        raise ValueError("Unequal baseline or alternative")
    arms = {a: prior.pack(run) for a, run in runs.items()}
    row = cases["v32"]
    menus = [pack_menu(row["candidates"])]
    if runs["v32"]["steps"]:
        menus.append(pack_menu(runs["v32"]["steps"][0]["next_candidates"]))
    result = dict(
        cik=row["cik"],
        arms=arms,
        free=free.pop(),
        shift=shifts.pop(),
        menus=menus,
        checks=row["guard_checks"],
    )
    validate(item, result)
    return key, result, {a: digest(r) for a, r in runs.items()}


def validate(book, row):
    snapshot = book["snapshot"]
    if row["cik"] != snapshot["cik"] or row["arms"].keys() != SETTINGS.keys():
        raise ValueError("Mismatched issuer or policy")
    for arm in row["arms"].values():
        asks = arm["asks"]
        if len(asks) > 2 or len(set(x[0] for x in asks)) != len(asks):
            raise ValueError("Repeated or excess purchase")
        for i, (driver, ok) in enumerate(asks):
            if (
                driver not in ("opex", "tax_rate", "gross_margin")
                or type(ok) is not bool
                or (not ok and i + 1 != len(asks))
            ):
                raise ValueError("Invalid paid field")
        if not asks and arm["eps"] != row["free"]:
            raise ValueError("Changed free estimate")
        if arm["rethink"] is not None:
            weights = ("0.25", "0.75") if asks else ("0.5", "0.75")
            if arm["rethink"] not in weights or len(asks) == 2 or (asks and not asks[-1][1]):
                raise ValueError("Invalid rethinking decision")
    paid = row["arms"]["v32"]["asks"]
    if len(row["menus"]) != 1 + int(bool(paid)) or len(row["checks"]) != sum(bool(m) for m in row["menus"]):
        raise ValueError("Missing candidate menu")
    for i, menu in enumerate(row["menus"]):
        if len({r["driver"] for r in menu}) != len(menu) or sorted(r["rank"] for r in menu) != list(
            range(1, len(menu) + 1)
        ):
            raise ValueError("Repeated candidate")
        if i and (not paid[0][1] and menu or any(r["driver"] == paid[0][0] for r in menu)):
            raise ValueError("Unusable paid prefix")
        for c in menu:
            if (
                c["stage"] != i + 1
                or c["cutoff"] != snapshot["quarters"][-1]["filed"]
                or (c["latest_filed"] is not None and c["latest_filed"] >= c["cutoff"])
                or c["supported"] != (c["issuers"] >= voi.MIN_FIRMS)
                or (not c["supported"] and D(c["value_eps"]) != 0)
            ):
                raise ValueError("Invalid date or calibration support")
        if menu != sorted(menu, key=lambda c: (-D(c["value_eps"]), c["rank"])):
            raise ValueError("Invalid candidate ranking")
        bought = bool(menu) and D(menu[0]["value_eps"]) > D(".01")
        if bought != (i < len(paid)) or (bought and paid[i][0] != menu[0]["driver"]):
            raise ValueError("Purchase violates decision rule")


def frozen(panel):
    if panel not in BLOCKS:
        raise ValueError("Unknown panel")
    obj = old.read(HERE / panel / "forecasts.json")
    rows = checked(obj)
    books = inputs(panel)
    if config(panel, books) != obj["config"] or list(books) != list(rows):
        raise ValueError("Changed evaluation configuration")
    for key, row in rows.items():
        validate(books[key], row)
    return obj


def run(panel, action, workers):
    books = inputs(panel)
    if {x["snapshot"]["cik"] for x in books.values()} & {r["cik"] for r in voi.archive()}:
        raise ValueError("Calibration and evaluation overlap")
    rows, traces = {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for key, row, trace in pool.map(single, books.items(), chunksize=3):
            rows[key], traces[key] = row, trace
            if len(rows) % 50 == 0:
                print(panel, len(rows), len(books), flush=True)
    obj = dict(config=config(panel, books), trace=digest(traces), fingerprint=digest(rows), cases=rows)
    if action == "seal":
        persist(HERE / panel / "forecasts.json", obj)
    if frozen(panel) != obj:
        raise ValueError("Changed model response")
    print(action, panel, len(rows), digest(obj), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "verify"])
    parser.add_argument("--panels", nargs="+", choices=BLOCKS, default=BLOCKS)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    for p in args.panels:
        run(p, args.action, args.workers)
