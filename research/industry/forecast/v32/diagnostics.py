"""Post-hoc decomposition. Compare the sealed path to an independently capped one-read replay."""

import argparse
from collections import defaultdict
from decimal import Decimal as D
from statistics import mean

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v31.score import PRICE
from .data import BLOCKS, HERE, inputs
from .freeze import SETTINGS, frozen, prior
from .outcomes import actual


def paid_steps(panel, ledger, expected):
    lock = frozen(panel)
    targets, source = actual(panel, lock)
    if expected != dict(forecasts=digest(lock), outcomes=source):
        raise ValueError("Unrelated results")
    books = inputs(panel)
    for key, row in checked(lock).items():
        policy = row["arms"]["v32"]
        if not policy["asks"]:
            continue
        one = prior.product(books[key], "v32", cap=1, settings=SETTINGS)
        first = prior.pack(one)
        if first["asks"] != policy["asks"][:1] or (len(policy["asks"]) == 1 and first != policy):
            raise ValueError("Cap changed a decision")
        points = list(map(D, (row["free"], first["eps"], policy["eps"])))
        for i, (field, ok) in enumerate(policy["asks"]):
            chosen = row["menus"][i][0]
            value = None
            if key in targets:
                y = targets[key].eps
                value = abs(points[i] - y) - abs(points[i + 1] - y)
                if i == 0:
                    option = next(x for x in ledger[panel + "/" + key] if x["driver"] == field)
                    if value != D(option["realized"]) or ok != option["applied"]:
                        raise ValueError("Capped replay disagrees with diagnostic branch")
            yield dict(
                panel=panel,
                key=key,
                cik=row["cik"],
                stage=i + 1,
                field=field,
                applied=ok,
                predicted=chosen["value_eps"],
                before=fmt(points[i]),
                after=fmt(points[i + 1]),
                realized=fmt(value) if value is not None else None,
            )


def describe(rows):
    matched = [r for r in rows if r["realized"] is not None]
    values = [D(r["realized"]) for r in matched]
    return dict(
        reads=len(rows),
        matched=len(values),
        failed=sum(not r["applied"] for r in rows),
        positive=sum(x > 0 for x in values),
        negative=sum(x < 0 for x in values),
        prediction=fmt(mean(D(r["predicted"]) for r in matched)) if matched else None,
        realization=fmt(mean(values)) if values else None,
        gross=fmt(sum(values, D(0))),
        net=fmt(sum(values, D(0)) - PRICE * len(rows)),
    )


def study():
    report, ledger = [old.read(HERE / name) for name in ("summary.json", "options.json")]
    if report["sources"] != ledger["sources"]:
        raise ValueError("Source mismatch")
    primary = checked(report)["primary"]
    options = checked(ledger)
    influential = primary["v32_minus"]["v31"]["influence"]
    groups = defaultdict(list)
    rows = {}
    for panel in BLOCKS:
        for r in paid_steps(panel, options, report["sources"][panel]):
            rows[f"{panel}/{r['key']}/{r['stage']}"] = r
            for name in (
                "all",
                panel,
                r["field"],
                "largest" if r["cik"] == influential["cik"] else "remaining",
            ):
                groups[f"{name}_{r['stage']}"].append(r)
    stats = {k: describe(v) for k, v in groups.items()}
    net = sum(D(stats["all_" + i]["net"]) for i in ("1", "2"))
    if fmt(-net / primary["matched"]) != primary["v32_minus"]["free"]["objective"]:
        raise ValueError("Steps do not add up to the policy comparison")
    return dict(
        sources=report["sources"],
        omitted=influential["issuer"],
        fingerprint=digest(rows),
        summary=stats,
        cases=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = study()
    dst = HERE / "diagnostics.json"
    if args.write:
        persist(dst, report)
    if old.read(dst) != report:
        raise ValueError("Changed marginal effects")
    for key in ("all_1", "all_2", "remaining_1", "remaining_2"):
        print(key, report["summary"][key])
