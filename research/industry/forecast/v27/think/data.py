"""Non-overlapping slates from the next 2,000 entries of the frozen SEC ticker index."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from ..budget import data as budget
from ..budget.data import PANELS
from ..holdout import prepare as source
from ..lock import old
from ..stopping import data as stopping

HERE = Path(__file__).resolve().parent
OFFSETS = {"fresh": 0, "temporal": 480}


def make_slate(raw, panel):
    header = source.make_slate(raw)
    if header != budget.slate("temporal"):
        raise ValueError("Supply the original SEC index")
    records = list(json.loads(raw).values())
    prior = {str(row["cik_str"]).zfill(10) for row in records[:2000]}
    excluded = set(header["excluded_ciks"]) | prior
    names = {}
    for row in records[2000:4000]:
        cik, ticker = str(row["cik_str"]).zfill(10), row["ticker"]
        if cik not in excluded and re.fullmatch("[A-Z]{1,5}", ticker):
            names.setdefault(cik, ticker)
    order = sorted(names, key=lambda k: sha256(("hypogen-v276/" + k).encode()).digest())
    offset = OFFSETS[panel]
    return dict(
        header,
        index_rows=[2001, 4000],
        offset=offset,
        cases={k: names[k] for k in order[offset : offset + 480]},
    )


def slate(panel):
    return old.read(HERE / panel / "slate.json")


def validate_slates():
    stopping.check_universes()
    seen = set()
    for study in (budget, stopping, None):
        for panel in PANELS:
            manifest = study.slate(panel) if study else slate(panel)
            names = manifest["cases"].keys()
            if len(names) != 480 or seen & names or manifest["sha256"] != budget.slate("fresh")["sha256"]:
                raise ValueError("Overlapping slates or changed index")
            seen.update(names)


def load(panel):
    validate_slates()
    return budget.load(panel, root=HERE, universe=slate)


def collect(panel, cache, agent):
    validate_slates()
    info = make_slate((cache / "tickers.json").read_bytes(), panel)
    if info != slate(panel) or list(info["cases"]) != list(slate(panel)["cases"]):
        raise ValueError("Company order changed")
    records, inputs = source.acquire(cache, info, agent, window=PANELS[panel])
    source.persist(HERE / panel / "screen.json", records)
    source.save_inputs(inputs, HERE / panel / "inputs")
    print(panel, len(load(panel)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--user-agent", required=True)
    args = parser.parse_args()
    collect(args.panel, args.cache, args.user_agent)
