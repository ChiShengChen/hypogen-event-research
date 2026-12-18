"""Two disjoint blocks drawn from rows 6001 to 8000. Reuse the original point-in-time mask."""

import argparse
from pathlib import Path

from ..v27.holdout.prepare import persist
from ..v27.lock import checked, digest, old
from ..v30 import data as source
from ..v31 import data as previous
from ..v32 import data as v32

HERE = Path(__file__).resolve().parent
BLOCKS = ("block1", "block2")
INDEX = previous.INDEX


def slates(raw):
    panels = previous.slates(raw, start=6000, size=600)
    if set().union(*panels.values()) & set().union(*previous.roster().values()):
        raise ValueError("Repeated development issuer")
    return panels


def roster():
    manifest = old.read(HERE / "slates.json")
    panels = checked(manifest)
    if manifest["index"] != INDEX or set(panels) != set(BLOCKS):
        raise ValueError("Unknown index or block")
    seen = set().union(*previous.roster().values())
    seen.update(set().union(*v32.roster().values()))
    for p in source.BLOCKS:
        seen.update(source.screen_log(p))
    for group in panels.values():
        if len(group) != 600 or seen & group.keys():
            raise ValueError("Repeated issuer or incomplete slate")
        seen.update(group)
    return panels


def screen_log(panel):
    if panel not in BLOCKS:
        raise ValueError("Unknown panel")
    log = old.read(HERE / panel / "screen.json")
    rows = checked(log)
    if log["panel"] != panel or log["index"] != INDEX:
        raise ValueError("Wrong screen")
    if [(k, v["ticker"]) for k, v in rows.items()] != list(roster()[panel].items()):
        raise ValueError("Changed roster")
    return rows


def inputs(panel):
    return source.read_inputs(HERE / panel, screen_log(panel))


def collect(panel, cache, workers):
    raw = (cache / "tickers.json").read_bytes()
    panels = slates(raw)
    persist(HERE / "slates.json", dict(index=INDEX, fingerprint=digest(panels), cases=panels))
    names = roster()[panel]
    if list(names.items()) != list(panels[panel].items()):
        raise ValueError("Order changed")
    source.screen_slate(HERE / panel, panel, cache, raw, names, workers)
    print(panel, len(inputs(panel)), "eligible", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--panels", nargs="+", choices=BLOCKS, default=BLOCKS)
    args = parser.parse_args()
    for p in args.panels:
        collect(p, args.cache, args.workers)
