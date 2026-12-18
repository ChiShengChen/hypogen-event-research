"""Screen two disjoint, pre-specified blocks using the V30 filing-date mask."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from ..v27.lock import checked, old
from ..v30 import data as prior

HERE = Path(__file__).resolve().parent
BLOCKS = ("block1", "block2")
DEV = ("dev1", "dev2")
INDEX = prior.archive.prev.slate("fresh")["sha256"]


def slates(raw, *, offset=0, size=600, start=4000):
    if sha256(raw).hexdigest() != INDEX:
        raise ValueError("Supply the frozen SEC ticker index")
    rows = list(json.loads(raw).values())
    excluded = set(prior.archive.prev.slate("fresh")["excluded_ciks"])
    excluded.update(str(r["cik_str"]).zfill(10) for r in rows[:start])
    names = {}
    for r in rows[start : start + 2000]:
        cik, ticker = str(r["cik_str"]).zfill(10), r["ticker"]
        if cik not in excluded and re.fullmatch("[A-Z]{1,5}", ticker):
            names.setdefault(cik, ticker)
    order = sorted(names, key=lambda k: sha256(("hypogen-v276/" + k).encode()).digest())
    if offset < 0 or size < 1 or len(order) < offset + 2 * size:
        raise ValueError("Insufficient issuers")
    return {p: {k: names[k] for k in order[i : i + size]} for p, i in zip(BLOCKS, (offset, offset + size))}


def roster():
    spec = old.read(HERE / "slates.json")
    panels = checked(spec)
    seen = set(prior.archive.prev.slate("fresh")["excluded_ciks"])
    for study in (prior.archive.prev.budget, prior.archive.prev.stopping, prior.archive.prev):
        for p in ("fresh", "temporal"):
            seen.update(study.slate(p)["cases"])
    for p in prior.BLOCKS:
        seen.update(prior.screen_log(p))
    if spec["index"] != INDEX or set(panels) != set(BLOCKS):
        raise ValueError("Invalid roster")
    for panel in BLOCKS:
        rows = panels[panel]
        if len(rows) != 600 or rows.keys() & seen:
            raise ValueError("Repeated issuer or incomplete block")
        seen.update(rows)
    return panels


def screen_log(panel):
    if panel not in BLOCKS:
        raise ValueError("Unknown new block")
    log = old.read(HERE / panel / "screen.json")
    cases = checked(log)
    if log["panel"] != panel or log["index"] != INDEX:
        raise ValueError("Screen source changed")
    if [(k, r["ticker"]) for k, r in cases.items()] != list(roster()[panel].items()):
        raise ValueError("Screen does not match original slate")
    return cases


def inputs(panel):
    if panel in DEV:
        return prior.load(prior.BLOCKS[DEV.index(panel)])
    return prior.read_inputs(HERE / panel, screen_log(panel))


def collect(panel, cache, workers):
    source = (cache / "tickers.json").read_bytes()
    names = slates(source)[panel]
    if list(roster()[panel].items()) != list(names.items()):
        raise ValueError("Slate differs from the frozen order")
    prior.screen_slate(HERE / panel, panel, cache, source, names, workers)
    print(panel, len(inputs(panel)), "eligible", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--panels", nargs="+", choices=BLOCKS, default=list(BLOCKS))
    args = parser.parse_args()
    for p in args.panels:
        collect(p, args.cache, args.workers)
