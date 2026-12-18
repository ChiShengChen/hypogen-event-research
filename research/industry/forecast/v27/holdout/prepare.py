"""Screen public SEC filings without consulting target-quarter availability or values."""

import argparse
import json
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from hashlib import sha256
from pathlib import Path
from threading import Lock

from pydantic import ValidationError

from research.industry.forecast.v27.lock import (
    active,
    checked,
    econ,
    old,
    previous,
    save,
)
from research_app.sec_quarters import extract

HERE = Path(__file__).resolve().parent
SLATE = HERE / "slate.json"
INPUTS = HERE / "inputs"
SCREEN = HERE / "screen.json"
INDEX = "https://www.sec.gov/files/company_tickers.json"
FACTS = "https://data.sec.gov/api/xbrl/companyfacts/CIK{}.json"
CUTOFF = "2026-05-31"
N = 100


def make_slate(raw, *, offset=0):
    index = json.loads(raw)
    banned = set(old.GROUPS) | {"ASML"}
    ciks = {r["cik"] for r in checked(old.read(previous.LOCK)).values()}
    ciks.update(str(i["cik_str"]).zfill(10) for i in index.values() if i["ticker"] in banned)
    candidates = {}
    for i in list(index.values())[:2000]:
        cik, symbol = str(i["cik_str"]).zfill(10), i["ticker"]
        if cik not in ciks and symbol not in banned and re.fullmatch("[A-Z]{1,5}", symbol):
            candidates.setdefault(cik, symbol)
    ranked = sorted(candidates, key=lambda c: sha256(("hypogen-v276/" + c).encode()).digest())
    return {
        "source": INDEX,
        "sha256": sha256(raw).hexdigest(),
        "excluded_ciks": sorted(ciks),
        "cases": {c: candidates[c] for c in ranked[offset : offset + 480]},
    }


def mask(raw, *, cutoff=CUTOFF):
    # Parse dates before the extractor sees a single XBRL value. Keep numeric text lossless.
    data = json.loads(raw, parse_float=str)
    data["facts"].setdefault("us-gaap", {})
    for taxonomy in data["facts"].values():
        for concept in taxonomy.values():
            for unit, records in concept["units"].items():
                concept["units"][unit] = [r for r in records if r.get("filed") and r["filed"] <= cutoff]
    return json.dumps(data, separators=(",", ":")).encode()


def screen(
    raw, ticker, cik, captured, *, fp="Q1", start=date(2026, 3, 15), end=date(2026, 4, 15), cutoff=CUTOFF
):
    # SEC can return an empty JSON object for a registered issuer without facts.
    if raw.strip() == b"{}":
        return "no_usable_statements", None
    try:
        snapshot = extract(mask(raw, cutoff=cutoff), ticker, cik, captured)
    except ValidationError as exc:
        if any(err["type"] == "too_short" and err["loc"] == ("quarters",) for err in exc.errors()):
            return "no_usable_statements", None
        raise
    quarters = sorted(snapshot.quarters, key=lambda q: q.end)
    event = active.unique(q for q in quarters if q.fp == fp and start <= q.end <= end)
    if event is None:
        return "no_matching_" + fp.lower(), None
    quarters = [q for q in quarters if q.filed <= event.filed and q.end <= event.end]
    try:
        current, _, base, past = active.context(quarters, event.published, None)
    except active.EarningsError:
        return "no_anchor", None
    if current != event or len(list(active.training(past, event.fp))) < 3:
        return "insufficient_history", None
    if econ.share_review(event.shares, base.shares, base.net)["review"]:
        return "share_review", None
    return "selected", snapshot.model_copy(update={"quarters": quarters}).model_dump(
        mode="json", exclude_none=True
    )


def acquire(cache, slate, agent, *, window=None):
    cache.mkdir(exist_ok=True, parents=True)
    gate = Lock()

    def fetch(cik):
        dest = cache / (cik + ".json")
        if not dest.exists():
            for attempt in range(3):
                with gate:
                    time.sleep(0.55)
                proc = subprocess.run(
                    ["curl", "-fsS", "--compressed", "--max-time", "45", "-A", agent, FACTS.format(cik)],
                    capture_output=True,
                    check=False,
                )
                if not proc.returncode and proc.stdout.startswith(b"{"):
                    dest.write_bytes(proc.stdout)
                    break
                if b"404" in proc.stderr:
                    return None
                time.sleep(5 * (attempt + 1))
        return dest if dest.is_file() else None

    detail, inputs = {}, {}
    names = list(slate["cases"])
    with ThreadPoolExecutor(max_workers=4) as workers:
        for start in range(0, len(names), 8):
            batch = names[start : start + 8]
            for cik, path in zip(batch, workers.map(fetch, batch)):
                ticker = slate["cases"][cik]
                record = {"ticker": ticker}
                if path is None:
                    status = "unavailable"
                else:
                    content = path.read_bytes()
                    captured = datetime.fromtimestamp(path.stat().st_mtime, UTC)
                    status, book = screen(content, ticker, cik, captured, **(window or {}))
                    record.update(raw_sha256=sha256(content).hexdigest(), captured_at=captured.isoformat())
                    if book is not None:
                        if ticker in inputs:
                            raise ValueError("Ambiguous security symbol")
                        inputs[ticker] = book
                detail[cik] = dict(**record, status=status)
                if len(inputs) == N:
                    break
            print("Screened", len(detail), "eligible", len(inputs), flush=True)
            if len(inputs) == N:
                break
    return {"cases": detail}, {"cases": inputs}


def persist(path, data):
    if path.exists() and old.read(path) != data:
        raise ValueError("Refusing to replace " + path.name)
    save(path, data)


def save_inputs(data, directory=INPUTS):
    directory.mkdir(exist_ok=True)
    items = list(data["cases"].items())
    for i in range(0, len(items), 10):
        persist(directory / f"{i // 10:02d}.json", {"cases": dict(items[i : i + 10])})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["slate", "collect"])
    parser.add_argument("cache", type=Path)
    parser.add_argument("--user-agent")
    args = parser.parse_args()
    if args.action == "slate":
        persist(SLATE, make_slate((args.cache / "tickers.json").read_bytes()))
    else:
        if not args.user_agent:
            parser.error("Supply an identifying project contact in --user-agent")
        screening, inputs = acquire(args.cache, old.read(SLATE), args.user_agent)
        persist(SCREEN, screening)
        save_inputs(inputs)
