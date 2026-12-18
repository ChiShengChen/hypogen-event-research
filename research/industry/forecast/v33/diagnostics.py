"""Post-seal mechanism check. Never optimize a realized second outcome."""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from statistics import mean

from research_app import voi_calibration as voi

from ..v27.lock import checked, digest, fmt, old
from ..v31 import score as metrics
from ..v32 import training
from .data import BLOCKS, HERE, inputs
from .freeze import PRICE, frozen
from .outcomes import actual
from .score import save


def choose_second(paths, row):
    """Only the prefix's opportunity and the historical model gains determine this choice."""
    if not paths:
        return None
    outside = paths[0][4][2]
    menu = voi.rank(
        [dict(driver=p[1], gain_eps=p[2]) for p in paths],
        dict(opportunity_eps=outside),
        cik=row["cik"],
        cutoff=row["event"],
        stage=2,
        scale=D(row["unit"]),
        mode="seasonal",
        cost=PRICE,
        rethink_cost=D(0),
    )
    return menu[0]["driver"] if D(menu[0]["surplus_eps"]) > 0 else None


def audit(job):
    key, book, target, sealed = job
    _, row = training.enumerate_paths(key, book, target)
    first = {p[1]: p for p in row["paths"] if not p[0]}
    if (
        set(first) != {c["driver"] for c in sealed["menu"]}
        or row["event"] != sealed["filed"]
        or row["shifts"]["seasonal"] != sealed["shift"]
        or D(row["free"][1]) + D(sealed["shift"]) != D(sealed["free"])
    ):
        raise ValueError("Different menu or base")
    options = []
    for c in sealed["menu"]:
        driver = c["driver"]
        root = first[driver]
        cell, _, gain = voi.observation(row, root, "seasonal", D(0))
        if cell[2] != c["band"]:
            raise ValueError("Changed first band")
        paths = [p for p in row["paths"] if p[0] == driver]
        second = choose_second(paths, row)
        asks = [[driver, root[3]]]
        net = D(0)
        last = root
        if second:
            last = next(p for p in paths if p[1] == second)
            if not root[3] or last[4] != root[5]:
                raise ValueError("Different stop/rethink prefix")
            _, _, improvement = voi.observation(row, last, "seasonal", D(0))
            net = improvement - PRICE
            asks.append([second, last[3]])
        final = D(last[5][1]) + D(sealed["shift"])
        if abs(target.eps - D(sealed["free"])) - abs(target.eps - final) - PRICE * bool(second) != gain + net:
            raise ValueError("One-step and continuation values do not telescope")
        selected = []
        for name in ("v33", "v32", "common"):
            arm = sealed["arms"][name]
            if arm["asks"] and arm["asks"][0][0] == driver:
                if asks != arm["asks"] or final != D(arm["eps"]):
                    raise ValueError("Diagnostic branch does not reproduce the sealed path")
                selected.append(name)
        options.append(
            dict(
                driver=driver,
                first_ok=root[3],
                first_gain=fmt(gain),
                predicted=c["credit"],
                second=second,
                second_ok=last[3] if second else None,
                realized=fmt(net),
                selected=selected,
            )
        )
    return key, dict(cik=row["cik"], options=options)


def analyze(records):
    events = [r for r in records if r["options"]]
    options = [c for r in events for c in r["options"]]
    if not options:
        raise ValueError("No matched options")
    deltas = defaultdict(list)
    mses = []
    for r in events:
        y = [D(c["realized"]) for c in r["options"]]
        pred = [D(c["predicted"]) for c in r["options"]]
        baseline = mean(v**2 for v in y)
        mse = mean((p - v) ** 2 for p, v in zip(pred, y))
        deltas[r["cik"]].append(mse - baseline)
        mses.append((baseline, mse))
    contrasts = [(sum(v), 0, len(v)) for v in deltas.values()]

    def stats(items):
        paid = [c for c in items if c["second"]]
        return dict(
            n=len(items),
            attempts=len(paid),
            failed=sum(not c["second_ok"] for c in paid),
            helped=sum(D(c["realized"]) > 0 for c in paid),
            predicted=fmt(mean(D(c["predicted"]) for c in items)) if items else None,
            realized=fmt(mean(D(c["realized"]) for c in items)) if items else None,
        )

    return dict(
        events=len(events),
        issuers=len(deltas),
        all=stats(options),
        selected=stats([c for c in options if "v33" in c["selected"]]),
        zero_mse=fmt(mean(x for x, y in mses)),
        credit_mse=fmt(mean(y for x, y in mses)),
        delta=fmt(mean(y - x for x, y in mses)),
        ci95=metrics.intervals(contrasts, seed=33)["mae"],
    )


def study(workers):
    report = old.read(HERE / "summary.json")
    checked(report)
    locks = {p: frozen(p) for p in BLOCKS}
    groups = {}
    ledger = {}
    for p, lock in locks.items():
        targets, source = actual(p, lock)
        if report["sources"][p] != dict(forecasts=digest(lock), outcomes=source):
            raise ValueError("Unrelated forecasts")
        books = inputs(p)
        jobs = [(k, books[k], v, lock["cases"][k]) for k, v in targets.items()]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            cases = dict(pool.map(audit, jobs, chunksize=3))
        groups[p] = analyze(list(cases.values()))
        ledger.update({p + "/" + k: v for k, v in cases.items()})
    groups["primary"] = analyze(list(ledger.values()))
    return dict(study=digest(report), summary=groups, fingerprint=digest(ledger), cases=ledger)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    report = study(args.workers)
    save("options.json", report, args.write)
    print(report["summary"]["primary"])
