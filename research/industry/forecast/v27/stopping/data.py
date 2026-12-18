"""Prepare two non-overlapping masked SEC panels. Keep raw downloads outside the repository."""

import argparse
from pathlib import Path

from ..budget import data as previous
from ..budget.data import PANELS
from ..holdout import prepare as source
from ..lock import old

HERE = Path(__file__).resolve().parent
OFFSETS = {"fresh": 960, "temporal": 1440}


def slate(panel):
    return old.read(HERE / panel / "slate.json")


def check_universes():
    seen = set()
    for manifest in (previous.slate("temporal"), previous.slate("fresh"), slate("fresh"), slate("temporal")):
        names = manifest["cases"].keys()
        if len(names) != 480 or names & seen or manifest["sha256"] != previous.slate("fresh")["sha256"]:
            raise ValueError("Changed source index or repeated company")
        seen.update(names)


def load(panel):
    check_universes()
    return previous.load(panel, root=HERE, universe=slate)


def collect(panel, cache, user_agent):
    check_universes()
    manifest = slate(panel)
    index = (cache / "tickers.json").read_bytes()
    if source.make_slate(index, offset=OFFSETS[panel]) != manifest:
        raise ValueError("Supply the original company index")
    screening, inputs = source.acquire(cache, manifest, user_agent, window=PANELS[panel])
    folder = HERE / panel
    source.persist(folder / "screen.json", screening)
    source.save_inputs(inputs, folder / "inputs")
    return len(load(panel))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--user-agent", required=True)
    args = parser.parse_args()
    print(args.panel, collect(args.panel, args.cache, args.user_agent))
