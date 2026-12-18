"""Generate labeled-by-policy, outcome-blind forecasts and all last-slot alternatives."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from hashlib import sha256

from research_app import comparable_baseline
from research_app import risk_budget as rb
from research_app import voi_calibration as voi

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v29.freeze import peers
from ..v31 import freeze as prior
from .data import BLOCKS, HERE, inputs

PRICE = D("0.01")
SETTINGS = {
    name: (guard, str(PRICE))
    for name, guard in (("v33", "multistep"), ("v32", "calibrated"), ("v31", "downside"), ("v30", "off"))
}
ARMS = (*SETTINGS, "common", "one", "free")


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
        controls=["common", "one", "free"],
        cutoff="each_event_filing",
        cap=2,
        queue=len(books) // 5,
        rethink="0",
        baseline="seasonal",
    )


def run_arm(item, arm, cap=2):
    if arm != "common":
        return prior.product(item, arm, cap=cap, settings=SETTINGS)
    batch, at = prior.request(item, "v33", cap=cap, settings=SETTINGS)
    cards, readers = rb.prepare(batch, at)
    result = rb.sequential(batch, at, cards, readers, common_bonus=True)
    result = comparable_baseline.apply(result, batch, readers)
    result.update(version="33-common", research_control="common_bonus")
    return result


def initial(c):
    s = c["calibration"]
    b = c["continuation"]
    return dict(
        driver=c["driver"],
        band=s["band"],
        rank=c["v32_rank"],
        immediate=s["value_eps"],
        credit=c["credit_eps"],
        total=c["total_value_eps"],
        issuers=b["issuers"],
        paths=b["paths"],
        available=b["available"],
        positive=b["positive"],
        latest_filed=b["latest_filed"],
    )


def single(job):
    key, item = job
    runs = {a: run_arm(item, a) for a in (*SETTINGS, "common")}
    limited = {a: run_arm(item, a, cap=1) for a in SETTINGS}
    cases = [next(iter(run["cases"].values())) for run in [*runs.values(), *limited.values()]]
    free = {c["no_extra"]["eps"] for c in cases}
    shifts = {c["baseline"]["seasonal_delta"] for c in cases}
    if len(free) != 1 or len(shifts) != 1:
        raise ValueError("Different fallback or shift")
    arms = {name: prior.pack(r) for name, r in runs.items()}
    last = {name: prior.pack(r) for name, r in limited.items()}
    if last["v32"] != last["v33"]:
        raise ValueError("V33 with one slot must coincide with V32")
    arms["one"] = last["v32"]
    v = cases[0]
    menus = [initial(c) for c in v["candidates"]]
    second = []
    if runs["v33"]["steps"]:
        second = [
            [c["driver"], c["calibration"]["value_eps"]] for c in runs["v33"]["steps"][0]["next_candidates"]
        ]
    row = dict(
        cik=v["cik"],
        filed=item["snapshot"]["quarters"][-1]["filed"],
        free=free.pop(),
        shift=shifts.pop(),
        arms=arms,
        last={a: last[a] for a in ("v30", "v31")},
        menu=menus,
        second=second,
        checks=v["guard_checks"],
    )
    validate(item, row)
    return key, row, digest([runs, limited])


def validate(item, row):
    book = item["snapshot"]
    arms = row["arms"]
    if (
        book["cik"] != row["cik"]
        or row["filed"] != book["quarters"][-1]["filed"]
        or set(arms) != set(ARMS) - {"free"}
        or set(row["last"]) != {"v30", "v31"}
    ):
        raise ValueError("Invalid issuer, cutoff or controls")
    for arm in [*arms.values(), *row["last"].values()]:
        asks = arm["asks"]
        if (
            len(asks) > 2
            or len({name for name, ok in asks}) != len(asks)
            or any(name not in ("opex", "gross_margin", "tax_rate") or type(ok) != bool for name, ok in asks)
            or (len(asks) == 2 and not asks[0][1])
        ):
            raise ValueError("Invalid purchase path")
        if not asks and arm["eps"] != row["free"]:
            raise ValueError("Changed no-purchase prediction")
        if arm["rethink"] is not None:
            weights = ("0.25", "0.75") if asks else ("0.5", "0.75")
            if arm["rethink"] not in weights or len(asks) == 2 or (asks and not asks[-1][1]):
                raise ValueError("Invalid terminal choice")
    for a, short in dict(row["last"], v32=arms["one"]).items():
        if short["asks"] != arms[a]["asks"][:1] or (len(arms[a]["asks"]) < 2 and short != arms[a]):
            raise ValueError("Different one-slot decision")
    menu = row["menu"]
    if (
        len(set(c["driver"] for c in menu)) != len(menu)
        or sorted(c["rank"] for c in menu) != list(range(1, len(menu) + 1))
        or menu != sorted(menu, key=lambda c: (-D(c["total"]), c["rank"]))
    ):
        raise ValueError("Invalid initial ranks")
    for c in menu:
        if (
            (c["latest_filed"] and c["latest_filed"] >= row["filed"])
            or D(c["credit"]) < 0
            or not (0 <= c["positive"] <= c["available"] <= c["paths"] and c["issuers"] <= c["paths"])
            or (c["issuers"] < voi.MIN_FIRMS and (D(c["immediate"]) or D(c["credit"])))
            or fmt(D(c["immediate"]) + D(c["credit"])) != c["total"]
        ):
            raise ValueError("Invalid credit or history")
    if not menu:
        if any(arm["asks"] for arm in arms.values()):
            raise ValueError("Read without options")
        return
    old = sorted(menu, key=lambda c: c["rank"])
    if [D(c["immediate"]) for c in old] != sorted((D(c["immediate"]) for c in menu), reverse=True):
        raise ValueError("Incorrect V32 ranking")
    for arm, top, bonus in [
        ("v33", menu[0], D(menu[0]["credit"])),
        ("v32", old[0], D(0)),
        ("common", old[0], max(D(c["credit"]) for c in menu)),
    ]:
        buy = D(top["immediate"]) + bonus > PRICE
        asks = arms[arm]["asks"]
        if bool(asks) != buy or (buy and asks[0][0] != top["driver"]):
            raise ValueError("Invalid first decision")
    asks = arms["v33"]["asks"]
    nxt = row["second"]
    if nxt and (not asks or not asks[0][1] or any(d == asks[0][0] for d, x in nxt)):
        raise ValueError("Unavailable next action")
    if bool(nxt and D(nxt[0][1]) > PRICE) != (len(asks) == 2) or (len(asks) == 2 and asks[1][0] != nxt[0][0]):
        raise ValueError("Invalid second decision")
    for a in ("v32", "common"):
        if arms[a]["asks"][:1] == asks[:1] and arms[a] != arms["v33"]:
            raise ValueError("Changed second policy at a common prefix")


def frozen(panel):
    if panel not in BLOCKS:
        raise ValueError("Unknown block")
    obj = old.read(HERE / panel / "forecasts.json")
    books = inputs(panel)
    rows = checked(obj)
    if config(panel, books) != obj["config"] or list(rows) != list(books):
        raise ValueError("Different source or design")
    for key, row in rows.items():
        validate(books[key], row)
    return obj


def run(panel, action, workers):
    books = inputs(panel)
    if {b["snapshot"]["cik"] for b in books.values()} & {r["cik"] for r in voi.archive()}:
        raise ValueError("Overlapping training data")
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
        raise ValueError("Forecast changed")
    print(action, panel, len(rows), digest(obj), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "verify"))
    parser.add_argument("--panels", nargs="+", choices=BLOCKS, default=BLOCKS)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    for p in args.panels:
        run(p, args.action, args.workers)
