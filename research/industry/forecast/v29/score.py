"""Score the fixed paid paths, no-extra sensitivity and margin diagnostics separately."""

import argparse
from collections import Counter
from decimal import Decimal as D
from statistics import mean

from research_app.margin_persistence import fraction

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v27.think.score import trace
from ..v28.score import compare
from .data import HERE, TRANSFER
from .freeze import ARMS, DEV, EVAL, frozen, inputs
from .outcomes import reference, validate


def retention(row, target):
    """Compare fractions of the same signed departure, using the frozen eight-place boundary."""
    edge, excess, side = D(row["edge"]), D(row["excess"]), row["side"]
    if excess <= 0 or side not in (-1, 1):
        raise ValueError("Invalid signed margin departure")
    actual = fraction(target.net / target.revenue, edge, excess, side)
    net = D(row["support"]["net"]) if row["support"] else D(".5")
    binary = D(int(net > 0)) if row["support"] else D(".5")
    estimates = dict(
        adaptive=D(row["retained"]), statistical=0, original=1, half=D(".5"), net=net, binary=binary
    )
    return {
        "fraction": fmt(actual),
        "same_side": actual > 0,
        "error": {a: fmt(abs(actual - estimates[a])) for a in ARMS},
    }


def paths(panel, rows, path):
    if panel == "calendar":
        if path.keys() != rows.keys():
            raise ValueError("Missing individual path")
        return {k: trace({k.split("@")[0]: row}, path[k])[k.split("@")[0]] for k, row in rows.items()}
    if len(path["asks"]) > len(rows):
        raise ValueError("Batch budget exceeded")
    return trace(rows, path)


def score(panel):
    lock = frozen(panel)
    rows = checked(lock)
    labels = old.read(reference(panel)[0] / "outcomes.json")
    actual = validate(panel, lock, labels)
    states = paths(panel, rows, lock["path"])
    books, _ = inputs(panel)
    records = {}
    for key, row in rows.items():
        eps = row["eps"]
        low, high = sorted((D(eps["statistical"]), D(eps["original"])))
        if row["asks"] != len(states[key]) or not all(low <= D(eps[a]) <= high for a in ARMS):
            raise ValueError("Invalid action count or adjustment")
        event = books[key]["quarters"][-1]["end"]
        r = dict(
            issuer=key.split("@")[0],
            cik=row["cik"],
            event=event,
            status=row["status"],
            extra=row["asks"],
            failed=sum(not ok for _, ok in states[key]),
            eps=eps,
            retained=row["retained"],
        )
        if key in actual:
            q = actual[key]
            offset = D(row["no_extra"]) - D(eps["original"])
            r.update(
                actual=fmt(q.eps),
                end=q.end.isoformat(),
                loss={a: fmt(abs(q.eps - D(eps[a]))) for a in ARMS},
                fallback={a: fmt(abs(q.eps - D(eps[a]) - offset)) for a in ARMS},
            )
            if row["side"]:
                r["margin"] = retention(row, q)
        records[panel + "/" + key] = r
    return records, dict(locked=digest(lock), labels=digest(labels), records=digest(records))


def mae(valid, key):
    return {a: fmt(mean(D(r[key][a]) for r in valid)) for a in ARMS}


def summarize(records, *, all_controls=False):
    valid = [r for r in records if "loss" in r]
    if len({(r["cik"], r["end"]) for r in valid}) != len(valid):
        raise ValueError("Duplicate issuer and target quarter")
    n = len(records)
    reads = sum(r["extra"] for r in records)
    result = dict(
        eligible=n,
        firms=len({r["cik"] for r in records}),
        matched=len(valid),
        issuers=len({r["cik"] for r in valid}),
        missing=n - len(valid),
        statuses=dict(Counter(r["status"] for r in records)),
        extra=reads,
        failed=sum(r["failed"] for r in records),
        unmatched_reads=sum(r["extra"] for r in records if "loss" not in r),
        total_cost_eps=fmt(D(".01") * reads),
    )
    if not valid:
        return result
    triggered = [r["margin"] for r in valid if "margin" in r]
    fallback = [dict(r, loss=r["fallback"]) for r in valid]
    result.update(
        mae=mae(valid, "loss"),
        adaptive_minus={
            a: compare(valid, "adaptive", a) for a in (ARMS[1:] if all_controls else ["statistical"])
        },
        no_extra=dict(
            mae=mae(valid, "fallback"),
            adaptive_minus_statistical=compare(fallback, "adaptive", "statistical"),
        ),
        margin=dict(
            n=len(triggered),
            same_side=sum(r["same_side"] for r in triggered),
            mae=mae(triggered, "error") if triggered else None,
        ),
    )
    return result


def report():
    provenance, panels, changed = {}, {}, {}
    for name in EVAL + DEV:
        rows, provenance[name] = score(name)
        panels[name] = list(rows.values())
        changed.update({k: r for k, r in rows.items() if r["eps"]["adaptive"] != r["eps"]["statistical"]})
    calendar = panels["calendar"]
    transfer = [r for p in TRANSFER for r in panels[p]]
    development = [r for p in DEV for r in panels[p]]
    if len({r["cik"] for r in calendar + transfer + development}) != sum(
        len({r["cik"] for r in batch}) for batch in (calendar, transfer, development)
    ):
        raise ValueError("Issuer overlap between studies")
    summary = {}
    for name, records in [("calendar", calendar), ("transfer", transfer), ("development", development)]:
        summary[name] = summarize(records, all_controls=True)
        if name == "transfer":
            for panel in TRANSFER:
                summary[panel] = summarize(panels[panel])
        else:
            for year in range(2022, 2027):
                summary[f"{name}-{year}"] = summarize(
                    [r for r in records if r["event"].startswith(str(year))]
                )
    return (
        dict(artifacts=provenance, fingerprint=digest(summary), cases=summary),
        dict(fingerprint=digest(changed), cases=changed),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    summary, changed = report()
    for name, item in (("summary", summary), ("changed", changed)):
        path = HERE / (name + ".json")
        if args.write:
            persist(path, item)
        if old.read(path) != item:
            raise ValueError("Different " + name)
    for panel, row in summary["cases"].items():
        print(panel, row["matched"], row.get("mae"), row.get("adaptive_minus", {}).get("statistical"))
