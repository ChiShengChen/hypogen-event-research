"""Produce a pre-outcome view from URL-keyed SEC snapshots."""

import gzip

from research.hypogen2.reasoning_r2.sources import digest, extract, read
from research_app.mechanism_research import collect
from research_app.research_archive import passages

from .cohort import roster

START = "2026-04-01"
END = "2026-05-31"
NEED = ("2025Q1", "2025Q2", "2026Q1")


def source(c):
    return f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json"


def reader(root):
    manifest = {}
    for row in (root / "captures.log").read_text().splitlines():
        if row.startswith("eligible "):
            continue
        _, url, key = row.split()
        if url in manifest:
            raise ValueError("duplicate capture")
        manifest[url] = key

    def get(url):
        key = manifest.get(url)
        if not key or key == "unavailable":
            return None
        f = root / "text" / (digest(url.encode()) + ".gz")
        with gzip.open(f, "rb") as z:
            raw = z.read(24_000_001)
        if len(raw) > 24_000_000 or digest(raw) != key:
            raise ValueError("changed SEC snapshot")
        return raw

    return get


def screen(root):
    get = reader(root)
    slate = roster(root)
    if read(root / "slate.json") != slate:
        raise ValueError("slate mismatch")
    audit = []
    cases = []
    for item in slate:
        c = item["cik"]
        raw = get(source(c))
        row = dict(item, status="missing" if not raw else "short_history")
        audit.append(row)
        if not raw:
            continue
        row["sha256"] = digest(raw)
        history = extract(raw, c, until=END)
        if not all(k in history for k in NEED):
            continue
        docs, trace = collect(
            c, START, END, get, accession=history["2026Q1"]["accession"]
        )
        row["status"] = "no_matched_report"
        if not any(d["kind"] == "report" for d in docs):
            continue
        texts = passages(docs, c, END)
        row.update(
            passages=len(texts),
            status="too_few_passages" if len(texts) < 3 else "eligible",
        )
        if len(texts) < 3:
            continue
        cases.append(
            dict(
                item, history={k: history[k] for k in NEED}, trace=trace, passages=texts
            )
        )
    return audit, cases


def panel(cases):
    n = 16 if len(cases) >= 16 else 12
    if len(cases) < n:
        raise ValueError("short eligible panel")
    return {f"F{i:02}": c for i, c in enumerate(cases[:n], 1)}


def outcomes(root, audit):
    get = reader(root)
    results = {}
    for r in audit:
        if r["status"] != "eligible":
            continue
        c = r["cik"]
        raw = get(source(c))
        if digest(raw) != r["sha256"]:
            raise ValueError("changed outcome file")
        y = extract(raw, c, until="2026-09-30").get("2026Q2")
        if y and y["filed"] <= END:
            raise ValueError("early target")
        results[c] = y
    return results
