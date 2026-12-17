"""Screen the next two SEC blocks by filing date, before looking for subsequent outcomes."""

import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from research_app import base_filing
from research_app.sec_quarters import Snapshot

from ..v27.holdout.prepare import persist, save_inputs
from ..v27.lock import active, checked, digest, old
from ..v29.data import archive, candidates, masked

HERE = Path(__file__).resolve().parent
BLOCKS = ("block1", "block2")


def eligible(end, fp):
    return fp in ("Q1", "Q2") and 2020 <= end.year <= 2026


def slates(raw):
    prev = archive.prev
    prev.validate_slates()
    if prev.make_slate(raw, "temporal") != prev.slate("temporal"):
        raise ValueError("Different SEC index")
    index = list(json.loads(raw).values())
    banned = {str(r["cik_str"]).zfill(10) for r in index[:2000]} | set(prev.slate("fresh")["excluded_ciks"])
    names = {}
    for row in index[2000:4000]:
        cik, ticker = str(row["cik_str"]).zfill(10), row["ticker"]
        if cik not in banned and re.fullmatch("[A-Z]{1,5}", ticker):
            names.setdefault(cik, ticker)
    order = sorted(names, key=lambda k: sha256(("hypogen-v276/" + k).encode()).digest())
    if order[:960] != [k for p in ("fresh", "temporal") for k in prev.slate(p)["cases"]] or len(order) < 1920:
        raise ValueError("Invalid order or incomplete blocks")
    return {p: {k: names[k] for k in order[i : i + 480]} for p, i in zip(BLOCKS, (960, 1440))}


def screen_one(job):
    cache, cik, name, stamp = job
    path = cache / (cik + ".json")
    info = dict(ticker=name, status="unavailable", events=[])
    inputs = {}
    if not path.exists():
        return cik, info, inputs
    raw = path.read_bytes()
    # An SEC response may contain facts and an entity name but no issuer identifier.
    # Keep it outside the eligible cohort even when its date metadata looks usable.
    try:
        source = json.loads(raw, parse_float=str)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return cik, info, inputs
    if not isinstance(source, dict) or (
        source and (str(source.get("cik", "")).zfill(10) != cik or not isinstance(source.get("facts"), dict))
    ):
        return cik, info, inputs
    del source
    at = stamp or datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat()
    info.update(status="screened", captured_at=at, raw_sha256=sha256(raw).hexdigest())
    for end, filed, accn, fp in candidates(raw, eligible=eligible):
        status, snapshot = masked(raw, cik, info, end, filed, accn, fp)
        key = name + "@" + end.isoformat()
        info["events"].append(dict(key=key, fp=fp, filed=filed.isoformat(), accession=accn, status=status))
        if snapshot:
            book = Snapshot.model_validate(snapshot)
            _, _, base, _ = active.context(book.quarters, book.quarters[-1].published, None)
            filing = base_filing.extract(raw, book, base).model_dump(mode="json")
            inputs[key] = dict(snapshot=snapshot, filing=filing)
    return cik, info, inputs


def collect(panel, cache, workers, *, screen=screen_one):
    source = (cache / "tickers.json").read_bytes()
    names = slates(source)[panel]
    screen_slate(HERE / panel, panel, cache, source, names, workers, screen)
    load(panel)


def screen_slate(root, panel, cache, source, names, workers, screen=screen_one):
    """Persist the same filing-date mask for a caller-supplied, frozen issuer list."""
    root.mkdir(exist_ok=True)
    manifest = root / "screen.json"
    prior = checked(old.read(manifest)) if manifest.exists() else {}
    jobs = [(cache, cik, name, prior.get(cik, {}).get("captured_at")) for cik, name in names.items()]
    logs, inputs = {}, {}
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i, (cik, row, selected) in enumerate(pool.map(screen, jobs), 1):
            if inputs.keys() & selected.keys():
                raise ValueError("Duplicate symbol and quarter")
            logs[cik] = row
            inputs.update(selected)
            if i % 60 == 0:
                print(panel, i, "issuers", len(inputs), "selected", flush=True)
    if not inputs:
        raise ValueError("No eligible cases")
    persist(
        manifest, dict(index=sha256(source).hexdigest(), panel=panel, fingerprint=digest(logs), cases=logs)
    )
    save_inputs(dict(cases=inputs), root / "inputs")
    if read_inputs(root, logs) != inputs:
        raise ValueError("Masked records changed")


def screen_log(panel):
    log = old.read(HERE / panel / "screen.json")
    if panel not in BLOCKS or log["panel"] != panel or log["index"] != archive.prev.slate("fresh")["sha256"]:
        raise ValueError("Invalid source index")
    rows = checked(log)
    excluded = set(archive.prev.slate("fresh")["excluded_ciks"])
    for study in (archive.prev.budget, archive.prev.stopping, archive.prev):
        for p in ("fresh", "temporal"):
            excluded.update(study.slate(p)["cases"])
    if len(rows) != 480 or rows.keys() & excluded:
        raise ValueError("Repeated issuer or incomplete slate")
    return rows


def validate_input(key, item, info, cik, spec):
    book = Snapshot.model_validate(item["snapshot"])
    event = book.quarters[-1]
    if (
        book.cik != cik
        or book.issuer != info["ticker"]
        or key != book.issuer + "@" + event.end.isoformat()
        or datetime.fromisoformat(info["captured_at"]) != book.captured_at
        or (event.fp, event.filed.isoformat(), event.accession)
        != (spec["fp"], spec["filed"], spec["accession"])
        or not eligible(event.end, event.fp)
        or any(q.filed > event.filed or q.end >= event.end for q in book.quarters[:-1])
    ):
        raise ValueError("Invalid event mask or identity")
    _, _, base, _ = active.context(book.quarters, event.published, None)
    record = base_filing.BaseFiling.model_validate(item["filing"])
    if record.raw_sha256 != info["raw_sha256"]:
        raise ValueError("Incorrect filing digest")
    record.validate_source(book, base)


def load(panel):
    return read_inputs(HERE / panel, screen_log(panel))


def read_inputs(root, names):
    expected = {}
    for cik, info in names.items():
        if info["status"] not in ("screened", "unavailable") or (
            info["status"] == "unavailable" and info["events"]
        ):
            raise ValueError("Invalid screening status")
        for e in info["events"]:
            if e["status"] == "selected":
                if e["key"] in expected:
                    raise ValueError("Repeated selected event")
                expected[e["key"]] = cik, e
    cases = {}
    for path in sorted((root / "inputs").glob("*.json"), key=lambda p: int(p.stem)):
        rows = old.read(path)["cases"]
        if cases.keys() & rows.keys():
            raise ValueError("Duplicate event")
        cases.update(rows)
    if list(cases) != list(expected) or not cases:
        raise ValueError("Cohort changed")
    for key, item in cases.items():
        cik, spec = expected[key]
        validate_input(key, item, names[cik], cik, spec)
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--panels", nargs="+", choices=BLOCKS, default=list(BLOCKS))
    args = parser.parse_args()
    for p in args.panels:
        collect(p, args.cache, args.workers)
