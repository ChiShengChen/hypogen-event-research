"""Replay SEC discovery against a URL-indexed, immutable archive."""

import gzip
import re

from research.hypogen2.reasoning_r2.sources import digest
from research.hypogen2.reasoning_r3.sources import cutoff
from research_app.mechanism_research import collect, extract


def archive(root, q):
    folder = root / "text"
    files = {}
    for p in [*folder.glob("*-sub.gz"), *folder.glob(f"*-{q}-*.gz")]:
        with gzip.open(p, "rb") as f:
            files[digest(f.read(8_000_001))] = p
    urls = {}
    for t in sorted({2, q}):
        for line in (root / f"sources{t}.log").read_text().splitlines():
            match = re.search(r"([0-9a-f]{64}) (https://[^ ]+)$", line.strip())
            if match and match[1] in files:
                urls[match[2]] = files.pop(match[1])
    if files:
        raise ValueError("uncatalogued archive")

    def get(url):
        if url in urls:
            with gzip.open(urls[url], "rb") as f:
                return f.read(8_000_001)
        return None

    return get


def macro(root, q):
    from lxml import html

    m, day, lock = {
        2: (
            "05",
            "May 13, 2026",
            "7c4d4285547fe405404eee6f137822e5547dfe8820279415e50affbd4a09af9c",
        ),
        3: (
            "08",
            "August 13, 2026",
            "cb37c6bcc34b5d8139bb3f3bb822918fb4f07cc8cffe41d139bd0c7024c89793",
        ),
    }[q]
    raw = (root / "text" / f"ppi{m}13.htm").read_bytes()
    body = " ".join(" ".join(html.fromstring(raw).xpath("//pre//text()")).split())
    if digest(raw) != lock or day not in body[:170]:
        raise ValueError("unexpected BLS bulletin")
    lines = [
        s
        for s in re.split(r"(?<=\.) ", body[:5000])
        if "final demand goods" in s and "percent" in s
    ]
    return {
        "url": f"https://www.bls.gov/news.release/archives/ppi_{m}132026.htm",
        "sha256": lock,
        "filed": "2026-" + m + "-13",
        "kind": "BLS",
        "role": "context",
        "quote": lines[0],
    }


def panel(root, q, inputs, audit):
    get = archive(root, q)
    event = macro(root, q)
    selected = [r["cik"] for r in audit if r["status"] == "eligible"][:36]
    results = {}
    for c in selected:
        ref = inputs[c].get(f"2026Q{q - 1}")
        end = cutoff(2026, q)
        if not ref or ref["filed"] > end:
            results[c] = None
            continue
        docs, trace = collect(
            c,
            {2: "2026-04-01", 3: "2026-07-01"}[q],
            end,
            get,
            accession=ref["accession"],
        )
        items = {}
        for d in docs:
            out = extract(d, end)
            items[d["kind"]] = {
                "meta": {k: v for k, v in d.items() if k != "raw"},
                **out,
            }
        results[c] = {"sources": items, "trace": trace, "event": event}
    return results


def industry(root, q):
    """Retrieve narrower price developments only when an exposure is mentioned."""
    from lxml import html

    event = macro(root, q)
    raw = (root / "text" / ("ppi0513.htm" if q == 2 else "ppi0813.htm")).read_bytes()
    body = " ".join(" ".join(html.fromstring(raw).xpath("//pre//text()")).split())
    return {
        k: dict(
            event,
            topic=k,
            quote=next(s for s in re.split(r"(?<=\.) ", body[:4200]) if term in s),
        )
        for k, term in {
            "energy": "prices for final demand energy",
            "freight": "truck transportation of freight",
            "fuel": "prices for gasoline" if q == 3 else "index for gasoline",
            "food": "index for final demand foods"
            if q == 3
            else "for final demand foods also moved",
        }.items()
    }
