"""Build a dated, issuer-keyed archive of supported one-read counterfactuals on V30 and V31 only."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal as D
from pathlib import Path

from research_app import comparable_baseline as baseline
from research_app import risk_budget as rb
from research_app import think_or_ask as think

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v29.freeze import peers
from ..v31 import freeze as prior
from ..v31 import outcomes

ROOT = Path(rb.__file__).resolve().parent / "calibration"
PANELS = prior.DEV + prior.BLOCKS


def context(item):
    book = rb.Snapshot.model_validate(item["snapshot"])
    user = book.issuer
    batch = rb.Batch(
        snapshots=[book],
        pool=peers(),
        policy="think_or_ask",
        additional_budget=2,
        cost_eps=".01",
        rethink_cost_eps="0",
        baseline_mode="seasonal",
        base_filings={user: item["filing"]},
        compare_reuse=True,
    )
    cards, readers = rb.prepare(batch, book.quarters[-1].published)
    reader = readers[user]
    audit = baseline.check(book, reader.event, reader.base, batch.base_filings[user], seasonal=True)
    shifts = {a: audit[a + "_delta"] for a in ("statistical", "tagged", "adaptive", "seasonal")}
    shifts["unchanged"] = "0"
    return reader, cards[user]["candidates"], think.choices(cards, readers, D(0)), shifts


def options(d):
    # Prefix, best terminal EPS under free rethinking and its gross advantage.
    return [d["before_eps"], d["eps"], d["net_eps"]]


def enumerate_paths(key, item, actual):
    reader, menu, choose, shifts = context(item)
    name = reader.replay.issuer
    choices = []

    def expand(prior, candidates):
        alt = options(choose(name, prior))
        for c in candidates:
            nxt = rb.attempt(reader, c["driver"], prior)
            terminal = options(choose(name, nxt))
            choices.append(
                [
                    prior.answer["driver"] if prior else "",
                    c["driver"],
                    c["gain_eps"],
                    nxt.answer["applied"],
                    alt,
                    terminal,
                ]
            )
            if prior is None and nxt.answer["applied"]:
                expand(nxt, rb.rerank(reader, nxt))

    first = options(choose(name, None))
    expand(None, menu)
    return key, dict(
        cik=item["snapshot"]["cik"],
        event=reader.event.filed.isoformat(),
        filed=actual.filed.isoformat(),
        y=fmt(actual.eps),
        unit=fmt(rb.econ.scale(reader.base)),
        shifts=shifts,
        free=first,
        paths=choices,
    )


def generate(job):
    key, item, actual, source = job
    _, row = enumerate_paths(key, item, actual)
    if (
        row["cik"] != source["cik"]
        or row["shifts"]["seasonal"] != source["shift"]
        or D(row["free"][1]) + D(source["shift"]) != D(source["free"])
        or row["event"] >= row["filed"]
        or D(row["unit"]) <= 0
    ):
        raise ValueError("Archive does not reproduce the original fallback")
    for policy in ("v30", "v31"):
        arm = source["arms"][policy]
        prefix = ""
        eps = row["free"][1]
        for field, ok in arm["asks"]:
            selected = [r for r in row["paths"] if r[0] == prefix and r[1] == field]
            if len(selected) != 1 or selected[0][3] != ok:
                raise ValueError("Published purchase missing from candidate log")
            eps = selected[0][-1][1]
            prefix = field
        if D(eps) + D(source["shift"]) != D(arm["eps"]):
            raise ValueError("Unexpected terminal value")
    return key, row


def build(panel, workers):
    lock = prior.frozen(panel)
    actual, labels = outcomes.actual(panel, lock)
    books = prior.inputs(panel)
    jobs = [(key, books[key], actual[key], src) for key, src in checked(lock).items() if key in actual]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        rows = dict(pool.map(generate, jobs, chunksize=3))
    return dict(panel=panel, source=digest(lock), labels=labels, fingerprint=digest(rows), cases=rows)


def run(write, workers):
    ledger = {}
    for panel in PANELS:
        data = build(panel, workers)
        path = ROOT / (panel + ".json")
        if write:
            ROOT.mkdir(exist_ok=True)
            persist(path, data)
        if old.read(path) != data:
            raise ValueError("Historical trace changed")
        rows = checked(data)
        choices = [r for row in rows.values() for r in row["paths"]]
        ledger[panel] = digest(data)
        print(
            panel,
            len(rows),
            len(set(v["cik"] for v in rows.values())),
            sum(not c[0] for c in choices),
            sum(bool(c[0]) for c in choices),
            sum(not c[3] for c in choices),
            ledger[panel],
            flush=True,
        )
    print("archive", digest(ledger), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    run(args.write, args.workers)
