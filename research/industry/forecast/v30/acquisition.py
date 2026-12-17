"""Exploratory paired extra-read check. No new forecast, tuning, or acquisition policy."""

import argparse
from decimal import Decimal as D
from statistics import mean

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, fmt, old
from ..v28.score import compare
from .data import BLOCKS, HERE
from .freeze import frozen
from .score import score


def contrast(records):
    """Compare the same baseline after the V27.9 path and at the first free fallback."""
    valid = [r for r in records if "loss" in r]
    if not valid:
        raise ValueError("No matched outcomes")
    result = {
        "eligible": len(records),
        "attempts": sum(r["asks"] for r in records),
        "unmatched_attempts": sum(r["asks"] for r in records if "loss" not in r),
        "matched": len(valid),
        "matched_with_attempts": sum(r["asks"] > 0 for r in valid),
    }
    for arm in ("statistical", "adaptive", "seasonal"):
        pairs = []
        for r in valid:
            shift = D(r["eps"][arm]) - D(r["eps"]["original"])
            paid, free = D(r["eps"][arm]), D(r["no_extra"]) + shift
            if not r["asks"] and paid != free:
                raise ValueError("Different forecasts without additional reads")
            loss = dict(paid=D(r["loss"][arm]), free=D(r["fallback"][arm]))
            if abs(free - D(r["actual"])) != loss["free"]:
                raise ValueError("Inconsistent free forecast")
            pairs.append(dict(cik=r["cik"], issuer=r["issuer"], eps=dict(paid=paid, free=free), loss=loss))
        result[arm] = {
            "mae": {a: fmt(mean(p["loss"][a] for p in pairs)) for a in ("paid", "free")},
            "paid_minus_free": compare(pairs, "paid", "free"),
        }
    return result


def report():
    summary = old.read(HERE / "summary.json")
    checked(summary)
    blocks = {}
    for panel in BLOCKS:
        scored, sources = score(panel)
        if sources != summary["artifacts"][panel]:
            raise ValueError("Study inputs differ from the sealed comparison")
        raw = checked(frozen(panel))
        blocks[panel] = [dict(v, no_extra=raw[k.split("/", 1)[1]]["no_extra"]) for k, v in scored.items()]
    cases = {p: contrast(rows) for p, rows in blocks.items()}
    cases["primary"] = contrast([r for rows in blocks.values() for r in rows])
    return dict(study=digest(summary), fingerprint=digest(cases), cases=cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    path = HERE / "acquisition.json"
    result = report()
    if args.write:
        persist(path, result)
    if old.read(path) != result:
        raise ValueError("Acquisition comparison changed")
    for key, values in result["cases"].items():
        print(key, values["seasonal"])
