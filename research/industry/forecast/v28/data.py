"""Re-screen frozen SEC archives by date. No reading of outcome files or matching of targets."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime
from hashlib import sha256
from pathlib import Path

from research_app.sec_quarters import Snapshot

from ..v27.holdout import prepare
from ..v27.lock import active, digest, old
from ..v27.think import data as prev

HERE = Path(__file__).resolve().parent
ARCHIVES = ("stopping/fresh", "stopping/temporal", "think/fresh", "think/temporal")
ROTATED = {"primary": (2, 2026, 2), "rotation1": (1, 2026, 1), "rotation2": (3, 2026, 1)}
STRESS = {f"history{i + 1}q{q}": (i, 2025, q) for i in range(4) for q in (1, 2)}
DEV = {"dev_fresh": (2, 2026, 1), "dev_temporal": (3, 2026, 2), "dev_followup": (0, 2026, 2)}
EARLIER = {f"y{y}s{i + 1}q{q}": (i, y, q) for y in (2022, 2023, 2024) for i in range(4) for q in (1, 2)}
PANELS = ROTATED | STRESS | DEV | EARLIER


def spec(panel):
    _, year, quarter = PANELS[panel]
    m = 3 * quarter
    return dict(
        fp=f"Q{quarter}",
        start=date(year, m, 15),
        end=date(year, m + 1, 15),
        cutoff=date(year, m + 2, 31).isoformat(),
    )


def cutoff(panel):
    return datetime.fromisoformat(spec(panel)["cutoff"] + "T23:59:59+00:00")


def archive(i):
    root = prev.HERE.parent / ARCHIVES[i]
    rows = old.read(root / "screen.json")["cases"]
    slate = old.read(root / "slate.json")["cases"]
    if len(rows) != 480 or [(c, r["ticker"]) for c, r in rows.items()] != list(slate.items()):
        raise ValueError("Source order or issuer mismatch")
    return rows


def original(cache, cik, record):
    raw = (cache / (cik + ".json")).read_bytes()
    if sha256(raw).hexdigest() != record["raw_sha256"]:
        raise ValueError("Company Facts archive changed")
    return raw


def screen_cik(args):
    cache, cik, r, panels = args
    if r["status"] == "unavailable":
        return {p: ("unavailable", None) for p in panels}
    raw = original(cache, cik, r)
    at = datetime.fromisoformat(r["captured_at"])
    return {p: prepare.screen(raw, r["ticker"], cik, at, **spec(p)) for p in panels}


def collect(i, cache, workers, study):
    prev.validate_slates()
    records = archive(i)
    panels = [p for p, (idx, _, _) in study.items() if idx == i]
    selected = {p: {} for p in panels}
    status = {p: {} for p in panels}
    args = [(cache, cik, r, panels) for cik, r in records.items()]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for n, (cik, answers) in enumerate(zip(records, pool.map(screen_cik, args)), 1):
            for p, (reason, snapshot) in answers.items():
                if len(selected[p]) == prepare.N:
                    continue
                status[p][cik] = reason
                if snapshot:
                    ticker = records[cik]["ticker"]
                    if ticker in selected[p]:
                        raise ValueError("Duplicate ticker")
                    selected[p][ticker] = snapshot
            if n % 60 == 0:
                print(i, n, {k: len(v) for k, v in selected.items()}, flush=True)
    for p in panels:
        root = HERE / p
        root.mkdir(exist_ok=True)
        prepare.persist(root / "screen.json", dict(archive=digest(records), cases=status[p]))
        prepare.save_inputs(dict(cases=selected[p]), root / "inputs")
        print(p, len(load(p)), flush=True)


def load(panel):
    prev.validate_slates()
    if panel in DEV:
        return prev.load(panel.removeprefix("dev_"))
    root = HERE / panel
    source = archive(PANELS[panel][0])
    screen = old.read(root / "screen.json")
    rows = screen["cases"]
    if screen["archive"] != digest(source) or list(rows) != list(source)[: len(rows)]:
        raise ValueError("Source manifest changed")
    selected = [(source[c]["ticker"], c) for c, status in rows.items() if status == "selected"]
    if (
        len(selected) > prepare.N
        or (len(rows) != len(source) and len(selected) < prepare.N)
        or (len(selected) == prepare.N and selected[-1][1] != list(rows)[-1])
    ):
        raise ValueError("Invalid stopping point")
    inputs = {}
    for path in sorted((root / "inputs").glob("*.json")):
        books = old.read(path)["cases"]
        if inputs.keys() & books.keys():
            raise ValueError("Duplicate input")
        inputs.update(books)
    if [(k, b["cik"]) for k, b in inputs.items()] != selected:
        raise ValueError("Changed sample")
    window = spec(panel)
    for ticker, raw in inputs.items():
        book = Snapshot.model_validate(raw)
        event = book.quarters[-1]
        if (
            book.issuer != ticker
            or book.captured_at != datetime.fromisoformat(source[book.cik]["captured_at"])
            or event.fp != window["fp"]
            or not window["start"] <= event.end <= window["end"]
            or event.published > cutoff(panel)
            or any(q.end >= event.end or q.filed > event.filed for q in book.quarters[:-1])
        ):
            raise ValueError("Issuer, date or filing cutoff mismatch")
        active.context(book.quarters, cutoff(panel), None)
    return inputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache278", type=Path)
    parser.add_argument("cache279", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--slates", type=int, nargs="+", choices=range(4), default=[2, 1, 3, 0])
    parser.add_argument("--earlier", action="store_true", help="Only prepare the 2022–24 extension")
    args = parser.parse_args()
    for i in args.slates:
        collect(
            i,
            args.cache278 if i < 2 else args.cache279,
            args.workers,
            EARLIER if args.earlier else ROTATED | STRESS,
        )
