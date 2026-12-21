"""Exploratory document-level probes. Their review manifest stays with source rows."""

import re
from functools import lru_cache

from research.hypogen2.reasoning_r2.sources import digest, read
from research_app.cross_source import _valid, shipment_check
from research_app.market_evidence import cost_panel
from research_app.mechanism_research import blocks

from .archive import END, reader


def inspect(root, cases, pool):
    if (
        digest((root / "links.json").read_bytes())
        != "2a5f1d8b013530b3ea81c74f95bd3872232251e489a0df3a21795d50e4422dff"
    ):
        raise ValueError("changed link review")
    config = read(root / "links.json")
    get = reader(root)
    companies = {r["ticker"]: r for r in cases + pool}

    @lru_cache(None)
    def source(t):
        c = companies[t]
        m = c["passages"][0]
        data = get(m["url"])
        if digest(data) != m["sha256"]:
            raise ValueError("changed filing")
        return blocks(data)

    def record(t, i):
        c = companies[t]
        m = c["passages"][0]
        s = source(t)[i]
        r = {k: m[k] for k in ("url", "filed", "kind", "accession", "issuer", "sha256")}
        r.update(quote=s, block=i, id=digest(s.encode()))
        _valid(c, r, END)
        return r

    records = []
    for t, j, k in config["price_volume"]:
        c = companies[t]
        p = record(t, j)
        q = record(t, k)
        if not all(
            "gallon" in r["quote"].lower() and "fuel" in r["quote"].lower()
            for r in (p, q)
        ):
            raise ValueError("bad unit")

        def numbers(r):
            return [
                float(v.replace(",", ""))
                for v in re.findall(
                    r"\d[\d,]*\.?\d*", re.sub(r"\([^)]*\)", "", r["quote"])
                )[:2]
            ]

        records.append(
            {
                "firm": {a: c[a] for a in ("cik", "end", "accepted")},
                "origin": c["cik"],
                "p": p,
                "q": q,
                "price": numbers(p),
                "quantity": numbers(q),
                "series": [
                    "reported jet fuel",
                    "USD/gal",
                    "million gal",
                    "2025Q1",
                    "2026-03-31",
                ],
            }
        )
    parts = cost_panel(records, END)
    # Independently reported deliveries are downstream of parts sales, not a match.
    t, intro, header, now, before = config["customer"]
    docs = [record(t, j) for j in (intro, header, now, before)]
    if not re.search(r"\b\d{3}\b", docs[1]["quote"]) or "Total" not in docs[1]["quote"]:
        raise ValueError("changed delivery table")
    relationships = []
    for firm, index, phrase, offset in config["downstream"]:
        ref = record(firm, index)
        if phrase not in ref["quote"] or companies[t]["cik"] == companies[firm]["cik"]:
            raise ValueError("missing link")

        def observed(s, offset=offset):
            return int(s.split()[-1 - offset])

        check = shipment_check(
            companies[firm],
            ref,
            companies[t],
            docs[0],
            END,
            relationship=phrase,
            items=False,
            invoice_unit="supplier sales",
            dispatch_unit="aircraft deliveries",
        )
        relationships.append(
            dict(
                link=ref,
                downstream=docs,
                units=[observed(d["quote"]) for d in docs[-2:]],
                scope="program" if offset else "all programs",
                **check,
            )
        )
    return {"records": records, "decomposition": parts, "links": relationships}


def external_reference(root, parts):
    """Post-vote reference. Never read by selection, writers or the blind judges."""
    import gzip

    from lxml import html

    from research_app.market_evidence import reference_check

    with gzip.open(root / "market.gz", "rb") as f:
        raw = f.read(100_001)
    key = digest(raw)
    if key != "83c5fe33e04190a07cb17febe438884fb1940e8cccdbc1f0153e213036a85df5":
        raise ValueError("changed external index")
    page = html.fromstring(raw, parser=html.HTMLParser(no_network=True))
    years = {}
    for row in page.xpath("//tr"):
        cells = [" ".join(z.text_content().split()) for z in row.xpath("./td")]
        if cells and cells[0] in ("2025", "2026"):
            years[cells[0]] = list(map(float, cells[1:4]))
    return {
        "source": "https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EER_EPJK_PF4_RGC_DPG&f=M",
        "snapshot_sha256": key,
        "release": "2026-12-16",
        "used_for_forecasting": False,
        **reference_check(years["2026"], years["2025"], parts),
    }
