"""Non-overlapping slates from the next 2,000 entries of the frozen SEC ticker index."""

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

from ..budget import data as budget
from ..budget.data import PANELS as WINDOWS
from ..holdout import prepare as source
from ..lock import old
from ..stopping import data as stopping

HERE = Path(__file__).resolve().parent
OFFSETS = {"fresh": 0, "temporal": 480}
PANELS = (*OFFSETS, "followup")


def window(panel):
    return "temporal" if panel == "followup" else panel


def root(panel):
    return HERE / "archive" if panel == "followup" else HERE


def folder(panel):
    return root(panel) / window(panel)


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
    if panel == "followup":
        return stopping.slate("fresh")
    return old.read(HERE / panel / "slate.json")


def validate_slates():
    stopping.check_universes()
    seen = set()
    for study in (budget, stopping, None):
        for panel in OFFSETS:
            manifest = study.slate(panel) if study else slate(panel)
            names = manifest["cases"].keys()
            if len(names) != 480 or seen & names or manifest["sha256"] != budget.slate("fresh")["sha256"]:
                raise ValueError("Overlapping slates or changed index")
            seen.update(names)


def load(panel):
    validate_slates()
    if panel == "followup":
        return budget.load("temporal", root=root(panel), universe=lambda _: slate(panel))
    return budget.load(panel, root=HERE, universe=slate)


def followup(cache):
    """Re-screen the full archived slate without selecting on V27.8 outcomes."""
    original = old.read(stopping.HERE / "fresh" / "screen.json")["cases"]
    records, inputs = {}, {}
    for cik, ticker in slate("followup")["cases"].items():
        row = original[cik]
        if row["ticker"] != ticker:
            raise ValueError("Archived ticker mismatch")
        status = "unavailable"
        if row["status"] != "unavailable":
            raw = (cache / (cik + ".json")).read_bytes()
            if sha256(raw).hexdigest() != row["raw_sha256"]:
                raise ValueError("Archived SEC file changed")
            status, book = source.screen(
                raw, ticker, cik, source.datetime.fromisoformat(row["captured_at"]), **WINDOWS["temporal"]
            )
            if book is not None:
                if ticker in inputs:
                    raise ValueError("Duplicate ticker")
                inputs[ticker] = book
        records[cik] = row | dict(status=status)
        if len(inputs) == source.N:
            break
    dest = folder("followup")
    dest.mkdir(parents=True, exist_ok=True)
    source.persist(dest / "screen.json", dict(cases=records))
    source.save_inputs(dict(cases=inputs), dest / "inputs")
    print("followup", len(load("followup")))


def collect(panel, cache, agent):
    validate_slates()
    if panel == "followup":
        return followup(cache)
    if not agent:
        raise ValueError("Supply the SEC request contact")
    info = make_slate((cache / "tickers.json").read_bytes(), panel)
    if info != slate(panel) or list(info["cases"]) != list(slate(panel)["cases"]):
        raise ValueError("Company order changed")
    records, inputs = source.acquire(cache, info, agent, window=WINDOWS[panel])
    source.persist(HERE / panel / "screen.json", records)
    source.save_inputs(inputs, HERE / panel / "inputs")
    print(panel, len(load(panel)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--user-agent")
    args = parser.parse_args()
    collect(args.panel, args.cache, args.user_agent)
