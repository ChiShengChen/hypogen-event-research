"""Exploratory order-sensitivity check on already purchased successful pairs. Keep decisions fixed."""

import argparse
from collections import Counter
from decimal import Decimal as D
from decimal import localcontext

from research_app import order_audit
from research_app import risk_budget as rb

from ..v27.lock import checked, digest, old
from ..v31 import score as metrics
from .data import BLOCKS, HERE, inputs
from .freeze import SETTINGS, frozen, prior
from .outcomes import actual
from .score import arms, save


def replay(reader, fields, shift):
    with localcontext() as ctx:
        ctx.prec = 60
        paid = {}
        for field in fields:
            v, _ = rb.seq.signal(reader.event, reader.previous, field)
            if v is None:
                raise ValueError("Cannot recover paid field")
            paid[field] = v

        result = order_audit.evaluate(reader, paid)
        return order_audit.adjusted(result, shift) if result else None


def study():
    obs = old.read(HERE / "summary.json")
    checked(obs)
    ledger = {}
    rows = []
    missing = Counter()
    for p in BLOCKS:
        books = inputs(p)
        lock = frozen(p)
        targets, source = actual(p, lock)
        paired, refs = metrics.unpack(lock, targets, source)
        if refs != obs["sources"][p]:
            raise ValueError("Changed study")
        for r in paired:
            key = r["key"]
            reader = None
            seen = {}
            changes = {}
            for arm, selected in r["paths"].items():
                if len(selected) != 2 or r["failed"][arm]:
                    continue
                if reader is None:
                    batch, at = prior.request(books[key], "v33", settings=SETTINGS)
                    _, readers = rb.prepare(batch, at)
                    reader = next(iter(readers.values()))
                pair = tuple(selected)
                if pair not in seen:
                    seen[pair] = replay(reader, pair, D(lock["cases"][key]["shift"]))
                result = seen[pair]
                if result is None:
                    missing[arm] += 1
                    continue
                if D(result["forward"]) != r["eps"][arm]:
                    raise ValueError("Half-step formula does not reproduce locked EPS")
                changes[arm] = result
                if "loss" in r:
                    r["loss"][arm] = abs(D(result["symmetric"]) - r["actual"])
            if changes:
                ledger[p + "/" + key] = changes
            rows.append(r)
    stats = arms(rows)
    delta = metrics.compare(rows, "v32", treatment="v33", seed=33)
    return dict(
        study=digest(obs),
        summary=stats,
        v33_minus_v32=delta,
        unavailable=dict(missing),
        fingerprint=digest(ledger),
        cases=ledger,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    result = study()
    save("order.json", result, parser.parse_args().write)
    print(result["v33_minus_v32"], result["unavailable"])
    print({k: v["objective"] for k, v in result["summary"].items()})
