"""Only original, contemporaneous quarterly reports enter the research index."""

import json
import re
from datetime import date

from research.hypogen2.reasoning_r2.sources import digest, extract, read
from research.hypogen2.reasoning_r7.archive import END, NEED, START, reader, source
from research_app.mechanism_research import collect
from research_app.research_archive import passages

from .cohort import roster


def issuer(row, get, *, focal):
    c = row["cik"]
    audit = dict(row, status="missing")
    history = {}
    if focal:
        raw = get(source(c))
        if not raw:
            return audit, None
        audit["sha256"] = digest(raw)
        h = extract(raw, c, until=END)
        if not all(k in h for k in NEED):
            return dict(audit, status="short_history"), None
        history = {k: h[k] for k in NEED}
    sub = get(f"https://data.sec.gov/submissions/CIK{c}.json")
    if not sub:
        return dict(audit, status="no_metadata"), None
    meta = json.loads(sub)
    sic = str(meta.get("sic", ""))
    if not re.fullmatch(r"[0-9]{4}", sic) or sic == "0000":
        return dict(audit, status="missing_sic"), None

    def filing(url):
        return None if url.endswith("-index.html") else get(url)

    docs, _ = collect(
        c,
        START,
        END,
        filing,
        accession=history["2026Q1"]["accession"] if focal else None,
    )
    if not docs:
        return dict(audit, status="no_report"), None
    (doc,) = docs
    r = meta["filings"]["recent"]
    end = r["reportDate"][r["accessionNumber"].index(doc["accession"])]
    if (
        not end
        or abs((date.fromisoformat(end) - date(2026, 3, 31)).days) > 15
        or (focal and end != history["2026Q1"]["end"])
    ):
        return dict(audit, status="off_period"), None
    if doc["kind"] != "report":
        raise ValueError("unexpected release")
    texts = passages(docs, c, END)
    if len(texts) < (3 if focal else 1):
        return dict(audit, status="too_few"), None
    return dict(audit, status="eligible", passages=len(texts)), dict(
        row,
        history=history,
        sic=sic,
        end=end,
        passages=texts,
        company=meta["name"],
        accepted=doc["accepted"],
    )


def screen(root):
    slate = roster(root)
    if slate != read(root / "slate.json"):
        raise ValueError("changed roster")
    get = reader(root)
    audit = []
    cases = []
    pool = []
    for focal, items in [(True, slate), (False, read(root / "context.json"))]:
        for row in items:
            status, c = issuer(row, get, focal=focal)
            audit.append(dict(status, focal=focal))
            if c:
                (cases if focal else pool).append(c)
    if len(cases) < 32:
        raise ValueError("short cohort")
    if len({x["cik"] for x in cases + pool}) != len(cases + pool):
        raise ValueError("reused issuer")
    return audit, cases, pool
