"""Previously unscored R8 comparison pool. Credentials and snapshots remain private."""

from research.hypogen2.reasoning_r2.sources import digest, extract, read
from research.hypogen2.reasoning_r7.archive import END, NEED, reader, source
from research_app.filing_experiments import catalog, tags

POOL = "101fc2ed4604a1dc34353bf5501f50e0caca62c61a8f6da5e63c998619e8a198"


def panel(root):
    path = root / "pool.json"
    if digest(path.read_bytes()) != POOL:
        raise ValueError("changed candidate pool")
    get = reader(root)
    cases = {}
    audits = []
    for c in read(path):
        cik = c["cik"]
        raw = get(source(cik))
        row = {"cik": cik, "status": "missing"}
        audits.append(row)
        if not raw:
            continue
        row.update({"sha256": digest(raw), "status": "short"})
        history = extract(raw, cik, until=END)
        if not all(q in history for q in NEED):
            continue
        row["status"] = "scope"
        texts = [
            p
            for p in c["passages"]
            if p["filed"] <= END
            and p["accession"] == history["2026Q1"]["accession"]
            and p["issuer"] == cik
        ]
        if len(texts) < 6:
            continue
        row["status"] = "eligible"
        chosen = catalog(texts)
        cases[f"R{len(cases) + 1:02}"] = {
            "cik": cik,
            "ticker": c["ticker"],
            "history": {q: history[q] for q in NEED},
            "index": [tags(p["quote"]) for p in chosen],
            "texts": chosen,
        }
    if len(cases) < 16 or len({c["cik"] for c in cases.values()}) != len(cases):
        raise ValueError("short or repeated panel")
    return cases, audits
