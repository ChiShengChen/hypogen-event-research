"""Extract qualitative statements without promoting them to hard numerical guidance."""

import re
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
from urllib.parse import urlsplit

from research.hypogen2.analyst_v2.panel import Panel
from research.hypogen2.evidence_replay.extract import extract, render
from research_app.analyst_followup import TZ

from .blind import read

QUARTERS = ("first", "second", "third", "fourth")


def classify(phrase):
    """Retain qualifiers. An approximate value is not an interval or a point."""
    value = re.sub(r"^will be ", "", phrase.strip().lower())
    if re.fullmatch(
        r"(?:(?:approximately )?in the )?(?:low|mid|high)-\d0% range", value
    ):
        return "qualitative_band"
    if re.fullmatch(r"(?:approximately|close to) \d{1,2}(?:\.\d+)?%", value):
        return "approximate"
    if re.fullmatch(r"(?:higher|lower) than \d{1,2}%(?: with [\w -]+ impact)?", value):
        return "one_sided"
    if re.fullmatch(r"approximately q[1-4] gross margin subject to fx effect", value):
        return "conditional_relative"
    return None


def qualitative(text, target, day, url):
    link = urlsplit(url)
    if (
        link.scheme != "https"
        or link.netloc != "www.sec.gov"
        or link.query
        or link.fragment
        or not re.fullmatch(
            r"/Archives/edgar/data/1033767/\d{18}/umc-ex99(?:_1)?\.htm", link.path
        )
        or "www.umc.com" not in text[:300]
        or day.strftime("%Y/%m/%d") not in text[:2000]
        or target != f"{day.year}Q{(day.month + 2) // 3}"
    ):
        return
    label = f"{QUARTERS[int(target[-1]) - 1]} Quarter {day.year} Outlook & Guidance"
    matches = list(
        re.finditer(
            re.escape(label)
            + r" ‧Wafer Shipments: ([^‧]{1,170}) ‧ASP in USD: ([^‧]{1,180}) ‧Gross Profit Margin: ([^‧]{1,120}) ‧Capacity Utilization:",
            text,
            re.IGNORECASE,
        )
    )
    if len(matches) != 1 or text.lower().count(label.lower()) != 1:
        return
    m = matches[0]
    if re.search(
        r"\b(not|withdrawn?|revised|cancelled)\b",
        text[max(0, m.start() - 60) : m.end()],
        re.IGNORECASE,
    ):
        return
    kind = classify(m[3])
    if not kind:
        return
    return {
        "kind": kind,
        "span": [m.start(), m.end()],
        "quote": m[0],
        "shipments": m[1],
        "asp_usd": m[2],
        "gross": m[3],
        "hard_band": None,
        "follow_up": "查核同季實際毛利率與匯率影響，分別核對出貨、美元售價及台幣營收。",
    }


def read_release(row, packet, fetch, *, historical=False):
    day = date.fromisoformat(row["published"])
    acquired = datetime.fromisoformat(row["retrieved"])
    if (
        acquired.utcoffset() is None
        or acquired.astimezone(TZ).date() < day
        or day > packet.as_of
        or day != packet.quarters[-1].published
        or row["code"] != packet.code
        or row["target"] != packet.sales.brief.target
    ):
        raise ValueError("issuer or clock mismatch")
    if not historical and acquired.astimezone(TZ).date() > packet.as_of:
        return {"kind": "too_late"}
    raw = fetch()
    if sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("untrusted original")
    text = render(raw)
    if row["code"] == "2303":
        found = qualitative(text, row["target"], day, row["source"])
    else:
        try:
            guide = extract(row["code"], row["target"], day, row["source"], text)
            found = {"kind": "hard_band", "hard_band": guide.model_dump(mode="json")}
        except ValueError:
            found = None
    return dict(
        found or {"kind": "abstain"},
        source=row["source"],
        sha256=row["sha256"],
        target=row["target"],
        historical=historical,
        text_sha256=sha256(text.encode()).hexdigest(),
    )


def scan(folder):
    counts = Counter()
    receipts = []
    host = Panel()
    index = read(folder / "index.json")
    for row in index:
        path = (folder / row["file"]).resolve()
        if path.parent != folder.resolve():
            raise ValueError("outside archive")
        packet = host.packet(row["code"], row["target"], 2)
        strict = read_release(row, packet, path.read_bytes)
        r = read_release(row, packet, path.read_bytes, historical=True)
        receipts.append(r)
        counts[r["kind"]] += 1
        counts["strict_too_late"] += strict["kind"] == "too_late"
    return dict(
        releases=len(index), issuers=len({r["code"] for r in index}), **counts
    ), receipts
