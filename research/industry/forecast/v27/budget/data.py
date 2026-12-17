"""Prepare cohorts from the ordered, frozen SEC company list without checking target availability."""

import argparse
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path

from ..holdout import prepare as source
from ..lock import old

HERE = Path(__file__).resolve().parent
PANELS = {
    "fresh": dict(fp="Q1", start=date(2026, 3, 15), end=date(2026, 4, 15), cutoff="2026-05-31"),
    "temporal": dict(fp="Q2", start=date(2026, 6, 15), end=date(2026, 7, 15), cutoff="2026-08-31"),
}


def cutoff(panel):
    return datetime.fromisoformat(PANELS[panel]["cutoff"] + "T23:59:59+00:00")


def slate(panel):
    return old.read(HERE / "fresh" / "slate.json" if panel == "fresh" else source.SLATE)


def temporal(cache):
    archive = old.read(source.SCREEN)["cases"]
    records, inputs = {}, {}
    for cik, ticker in slate("temporal")["cases"].items():
        row = archive[cik]
        if row["ticker"] != ticker:
            raise ValueError("Issuer mismatch")
        status = "unavailable"
        if row["status"] != "unavailable":
            content = (cache / (cik + ".json")).read_bytes()
            if sha256(content).hexdigest() != row["raw_sha256"]:
                raise ValueError("Company Facts snapshot changed")
            status, book = source.screen(
                content, ticker, cik, datetime.fromisoformat(row["captured_at"]), **PANELS["temporal"]
            )
            if book is not None:
                if ticker in inputs:
                    raise ValueError("Ambiguous security")
                inputs[ticker] = book
        records[cik] = row | dict(status=status)
        if len(records) % 40 == 0:
            print("Screened", len(records), "eligible", len(inputs), flush=True)
        if len(inputs) == source.N:
            break
    return {"cases": records}, {"cases": inputs}


def load(panel, *, root=HERE, universe=slate):
    folder = root / panel
    manifest = universe(panel)
    names = manifest["cases"]
    screened = old.read(folder / "screen.json")["cases"]
    if (
        len(names) != 480
        or list(screened) != list(names)[: len(screened)]
        or names.keys() & set(manifest["excluded_ciks"])
    ):
        raise ValueError("Inconsistent slate")
    if panel == "fresh" and (
        names.keys() & universe("temporal")["cases"].keys()
        or manifest["sha256"] != universe("temporal")["sha256"]
    ):
        raise ValueError("Different index or overlapping issuers")
    selected = {}
    for cik, r in screened.items():
        if r["ticker"] != names[cik]:
            raise ValueError("Wrong company")
        if r["status"] == "selected":
            if r["ticker"] in selected:
                raise ValueError("Duplicate company")
            selected[r["ticker"]] = cik
    if len(selected) > source.N or (
        len(names) != len(screened)
        and (len(selected) != source.N or list(screened)[-1] != list(selected.values())[-1])
    ):
        raise ValueError("Early termination")
    inputs = {}
    for path in sorted((folder / "inputs").glob("*.json")):
        data = old.read(path)["cases"]
        if data.keys() & inputs.keys():
            raise ValueError("Duplicate input")
        inputs.update(data)
    if list(inputs) != list(selected):
        raise ValueError("Sample changed")
    spec = PANELS[panel]
    for issuer, book in inputs.items():
        q = book["quarters"][-1]
        if (
            book["issuer"] != issuer
            or book["cik"] != selected[issuer]
            or q["fp"] != spec["fp"]
            or not (spec["start"] <= date.fromisoformat(q["end"]) <= spec["end"])
        ):
            raise ValueError("Wrong event")
        if q["filed"] > spec["cutoff"] or any(
            v["filed"] > q["filed"] or v["end"] > q["end"] for v in book["quarters"]
        ):
            raise ValueError("Future observation")
    return inputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--user-agent")
    args = parser.parse_args()
    if args.panel == "fresh":
        if not args.user_agent:
            parser.error("Supply an identifying contact")
        screening, inputs = source.acquire(args.cache, slate(args.panel), args.user_agent)
    else:
        screening, inputs = temporal(args.cache)
    folder = HERE / args.panel
    folder.mkdir(exist_ok=True)
    source.persist(folder / "screen.json", screening)
    source.save_inputs(inputs, folder / "inputs")
    print(len(load(args.panel)))
