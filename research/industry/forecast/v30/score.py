"""Paired comparisons on identical paid and no-extra paths. Keep development separate."""

import argparse
from collections import Counter
from decimal import Decimal as D
from statistics import mean

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v28.score import compare
from ..v29 import outcomes as legacy
from ..v29.score import paths
from . import outcomes
from .data import BLOCKS, HERE, screen_log
from .freeze import ARMS, LEGACY, frozen, inputs, prev


def item(key, row, event, state, target):
    eps = row["eps"]
    low, high = sorted((D(eps["statistical"]), D(eps["original"])))
    if row["asks"] != len(state) or any(not low <= D(eps[a]) <= high for a in ARMS):
        raise ValueError("Action count or EPS outside the allowed interval")
    if not row["component"] and (
        eps["seasonal"] != eps["season_only"] or eps["adaptive"] != eps["tag_floor"]
    ):
        raise ValueError("Unsupported component effect")
    if row["retained"] is not None and not 0 <= D(row["retained"]) <= 1:
        raise ValueError("Invalid retention")
    result = dict(
        issuer=key.split("@")[0],
        event=event,
        failed=sum(not ok for _, ok in state),
        **{k: v for k, v in row.items() if k not in ("audit", "no_extra")},
    )
    if target:
        offset = D(row["no_extra"]) - D(eps["original"])
        result.update(
            end=target.end.isoformat(),
            actual=fmt(target.eps),
            loss={k: fmt(abs(D(eps[k]) - target.eps)) for k in ARMS},
            fallback={k: fmt(abs(D(eps[k]) + offset - target.eps)) for k in ARMS},
        )
    return result


def score(panel):
    lock = frozen(panel)
    rows = checked(lock)
    if panel in BLOCKS:
        labels = old.read(HERE / panel / "outcomes.json")
        actual = outcomes.validate(panel, lock, labels)
    else:
        labels = old.read(legacy.reference(panel)[0] / "outcomes.json")
        prior = prev.frozen(panel)
        actual = legacy.validate(panel, prior, labels)
        if prior["path"] != lock["path"] or rows.keys() != checked(prior).keys():
            raise ValueError("Prior actions or cohort changed")
    books, _, at = inputs(panel)
    states = paths("calendar" if at is None else panel, rows, lock["path"])
    records = {
        panel + "/" + k: item(k, r, books[k]["quarters"][-1]["end"], states[k], actual.get(k))
        for k, r in rows.items()
    }
    return records, dict(locked=digest(lock), labels=digest(labels), records=digest(records))


def mae(rows, field):
    return {a: fmt(mean(D(r[field][a]) for r in rows)) for a in ARMS}


def changed(rows, control):
    subset = [r for r in rows if r["eps"][control] != r["eps"]["seasonal"]]
    return dict(
        n=len(subset), firms=len({r["cik"] for r in subset}), mae=mae(subset, "loss") if subset else None
    )


def summarize(records, *, detailed=False):
    valid = [r for r in records if "loss" in r]
    if len({(r["cik"], r["end"]) for r in valid}) != len(valid):
        raise ValueError("Repeated issuer and outcome")
    extra = sum(r["asks"] for r in records)
    result = dict(
        eligible=len(records),
        firms=len({r["cik"] for r in records}),
        matched=len(valid),
        issuers=len({r["cik"] for r in valid}),
        missing=len(records) - len(valid),
        extra=extra,
        failed=sum(r["failed"] for r in records),
        unmatched_reads=sum(r["asks"] for r in records if "loss" not in r),
        total_cost_eps=fmt(D(".01") * extra),
        triggers=sum(r["retained"] is not None for r in records),
        statuses=dict(Counter(r["status"] for r in records)),
        tags=dict(Counter(r["component"] for r in records if r["component"])),
        matched_tags=sum(bool(r["component"]) for r in valid),
        binding=sum(r["binds"] for r in records),
        matched_binding=sum(r["binds"] for r in valid),
    )
    if not valid:
        return result
    controls = ARMS[1:] if detailed else ("statistical", "adaptive")
    result.update(mae=mae(valid, "loss"), seasonal_minus={k: compare(valid, "seasonal", k) for k in controls})
    if detailed:
        fallback = [dict(r, loss=r["fallback"]) for r in valid]
        result.update(
            changed_only={k: changed(valid, k) for k in ("statistical", "adaptive", "season_only")},
            season_only_minus_adaptive=compare(valid, "season_only", "adaptive"),
            tag_floor_minus_adaptive=compare(valid, "tag_floor", "adaptive"),
            no_extra=dict(
                mae=mae(valid, "fallback"),
                seasonal_minus={k: compare(fallback, "seasonal", k) for k in ("statistical", "adaptive")},
            ),
        )
    return result


def report():
    if screen_log(BLOCKS[0]).keys() & screen_log(BLOCKS[1]).keys():
        raise ValueError("Overlapping slates")
    panels, provenance, ledger = {}, {}, {}
    for p in BLOCKS + LEGACY:
        records, provenance[p] = score(p)
        panels[p] = list(records.values())
        ledger.update({k: r for k, r in records.items() if r["retained"] is not None})
    summaries = {}
    seen = set()
    for name, names in [
        ("primary", BLOCKS),
        ("legacy_calendar", ["calendar"]),
        ("legacy_transfer", prev.TRANSFER),
        ("legacy_v28", prev.DEV),
    ]:
        rows = [r for p in names for r in panels[p]]
        issuers = {r["cik"] for r in rows}
        if issuers & seen:
            raise ValueError("Issuer overlap across studies")
        seen.update(issuers)
        summaries[name] = summarize(rows, detailed=True)
        if name == "primary":
            for p in BLOCKS:
                summaries[p] = summarize(panels[p])
            for y in range(2020, 2027):
                summaries[str(y)] = summarize([r for r in rows if r["event"].startswith(str(y))])
    return (
        dict(artifacts=provenance, fingerprint=digest(summaries), cases=summaries),
        dict(fingerprint=digest(ledger), cases=ledger),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    summary, ledger = report()
    for p, obj in (("summary", summary), ("outliers", ledger)):
        path = HERE / (p + ".json")
        if args.write:
            persist(path, obj)
        if old.read(path) != obj:
            raise ValueError("Changed " + p)
    for name, record in summary["cases"].items():
        print(name, record["matched"], record.get("mae"), record.get("seasonal_minus", {}).get("statistical"))
