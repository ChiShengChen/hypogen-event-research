"""Rebuild the product without loading target labels. Old arms and action paths must be identical."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from functools import partial
from hashlib import sha256
from pathlib import Path

from research_app import base_filing
from research_app import risk_budget as rb

from ..v27.holdout.prepare import persist
from ..v27.lock import active, checked, digest, old
from ..v28 import filings
from ..v29 import freeze as prev
from ..v29.data import archive, budget, prepare
from .data import BLOCKS, HERE, load

LEGACY = prev.EVAL + prev.DEV
ARMS = ("seasonal", "statistical", "adaptive", "original", "season_only", "tag_floor")


def original_sources(panel):
    if panel == "calendar":
        return {k: v for i in range(4) for k, v in archive.archive(i).items()}
    root = prepare.HERE if panel == "holdout" else budget.HERE / panel
    return old.read(root / "screen.json")["cases"]


def supplement(panel, cache):
    """Only prior outliers need additional source files. V28 panels already include all filings."""
    books, at = prev.inputs(panel)
    sources = original_sources(panel)
    rows = {}
    for key, r in checked(prev.frozen(panel)).items():
        if not r["side"]:
            continue
        book = rb.Snapshot.model_validate(books[key])
        stamp = at or book.quarters[-1].published
        _, _, base, _ = active.context(book.quarters, stamp, None)
        path = cache / (book.cik + ".json")
        if not path.is_file() or sha256(path.read_bytes()).hexdigest() != sources[book.cik]["raw_sha256"]:
            rows[key] = None
            continue
        rows[key] = base_filing.extract(path.read_bytes(), book, base).model_dump(mode="json")
    root = HERE / panel
    root.mkdir(exist_ok=True)
    persist(root / "supplements.json", dict(fingerprint=digest(rows), cases=rows))
    print(panel, len(rows), "prior outliers, missing", sum(x is None for x in rows.values()), flush=True)


def inputs(panel):
    if panel in BLOCKS:
        records = load(panel)
        return (
            {k: v["snapshot"] for k, v in records.items()},
            {k: v["filing"] for k, v in records.items()},
            None,
        )
    books, at = prev.inputs(panel)
    if panel in prev.DEV:
        records = filings.filings(panel.removeprefix("dev-"), books)
    else:
        records = checked(old.read(HERE / panel / "supplements.json"))
        original = checked(old.read(prev.HERE / panel / "forecasts.json"))
        sources = original_sources(panel)
        if records.keys() != {k for k, r in original.items() if r["side"]}:
            raise ValueError("Incomplete supplement ledger")
        for k, entry in records.items():
            if entry and entry["raw_sha256"] != sources[books[k]["cik"]]["raw_sha256"]:
                raise ValueError("Wrong supplement archive")
    return books, records, at


def config(panel, books, records, cutoff):
    config = prev.config(panel, books, cutoff)
    config.update(protocol=sha256((HERE / "PLAN.md").read_bytes()).hexdigest(), supplements=digest(records))
    if panel in BLOCKS:
        config["screen"] = digest(old.read(HERE / panel / "screen.json"))
    else:
        config["previous"] = digest(old.read(prev.HERE / panel / "forecasts.json"))
    return config


def pack(row):
    baseline = row["baseline"]
    state = baseline["seasonality"]
    eps = {k: baseline[k + "_eps"] for k in ARMS}
    zero = row["no_extra"]["before_baseline"]
    offset = D(eps["seasonal"]) - D(eps["original"])
    if (
        eps["seasonal"] != row["eps"]
        or D(zero) + offset != D(row["no_extra"]["eps"])
        or row["decision"]["eps"] != eps["original"]
    ):
        raise ValueError("Incorrect terminal offset")
    return dict(
        cik=row["cik"],
        eps=eps,
        no_extra=zero,
        asks=len(row["followups"]),
        status=state["status"],
        retained=state["retained"],
        recurring=state.get("recurring"),
        ready=state.get("complete"),
        component=baseline["selected"],
        filing=baseline["status"],
        binds=state.get("component_binds", False),
        audit=digest(baseline),
    )


def batch(books, records, at, cap):
    req = rb.Batch(
        snapshots=list(books.values()),
        pool=prev.peers(),
        policy="think_or_ask",
        additional_budget=cap,
        cost_eps="0.01",
        rethink_cost_eps="0",
        baseline_mode="seasonal",
        base_filings={k: v for k, v in records.items() if v},
        compare_reuse=True,
    )
    result = rb.run(req, at)
    path = dict(
        asks=[[s["issuer"], s["driver"], s["answer"]["applied"]] for s in result["steps"]],
        rethink={
            k: r["decision"]["candidate"]["weight"]
            for k, r in result["cases"].items()
            if r["decision"]["action"] == "rethink"
        },
    )
    return {k: pack(v) for k, v in result["cases"].items()}, path, digest(result)


def single(job):
    key, raw, record = job
    book = rb.Snapshot.model_validate(raw)
    k = book.issuer
    rows, path, trace = batch({k: book}, {k: record}, book.quarters[-1].published, 2)
    return key, rows[k], path, trace


def check_prior(panel, rows, path):
    lock = prev.frozen(panel)
    prior = checked(lock)
    if path != lock["path"] or rows.keys() != prior.keys():
        raise ValueError("Prior acquisition decisions changed")
    for k, row in rows.items():
        old_row = prior[k]
        if any(
            row["eps"][arm] != old_row["eps"][arm] for arm in ("original", "statistical", "adaptive")
        ) or any(row[a] != old_row[a] for a in ("asks", "no_extra", "cik")):
            raise ValueError("Changed previous estimates")


def predict(panel, workers):
    books, records, at = inputs(panel)
    if at is None:
        rows, path, traces = {}, {}, {}
        jobs = [(k, v, records.get(k)) for k, v in books.items()]
        with ProcessPoolExecutor(max_workers=workers) as pool:
            for k, r, steps, trace in pool.map(single, jobs, chunksize=4):
                rows[k], path[k], traces[k] = r, steps, trace
        fingerprint = digest(traces)
    else:
        rows, path, fingerprint = batch(books, records, at, len(books))
    if panel in LEGACY:
        check_prior(panel, rows, path)
    return dict(
        config=config(panel, books, records, at),
        path=path,
        trace=fingerprint,
        fingerprint=digest(rows),
        cases=rows,
    )


def frozen(panel):
    lock = old.read(HERE / panel / "forecasts.json")
    rows = checked(lock)
    books, records, at = inputs(panel)
    if lock["config"] != config(panel, books, records, at) or {k: v["cik"] for k, v in rows.items()} != {
        k: b["cik"] for k, b in books.items()
    }:
        raise ValueError("Invalid protocol or case identity")
    return lock


def run(panel, *, action, workers=1):
    lock = predict(panel, workers)
    root = HERE / panel
    if action == "seal":
        root.mkdir(exist_ok=True)
        persist(root / "forecasts.json", lock)
    if frozen(panel) != lock:
        raise ValueError("Forecast or action drift")
    print(action, panel, len(lock["cases"]), digest(lock), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["seal", "verify", "supplement"])
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--panels", choices=BLOCKS + LEGACY, nargs="+", default=BLOCKS + LEGACY)
    args = parser.parse_args()
    if args.action == "supplement":
        if not args.cache:
            parser.error("Provide the source cache")
        for name in prev.EVAL:
            supplement(name, args.cache)
    else:
        for name in args.panels:
            if name in (*BLOCKS, "calendar"):
                run(name, action=args.action, workers=args.workers)
        pooled = [p for p in args.panels if p not in (*BLOCKS, "calendar")]
        if pooled:
            with ProcessPoolExecutor(max_workers=args.workers) as executor:
                list(executor.map(partial(run, action=args.action), pooled))
