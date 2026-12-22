"""Opt-in issuer lookup. Read one SEC submission feed, index and earnings exhibit."""

import json
import os
import re
import time
from datetime import UTC, datetime
from hashlib import sha256
from html.parser import HTMLParser
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .filing_search import search, timestamp

LIMIT = 8_000_000


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class _Exhibits(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_row = False
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.in_row = True
            self.label = []
            self.links = []
        elif self.in_row and tag == "a":
            self.links.append(dict(attrs).get("href", ""))

    def handle_data(self, data):
        if self.in_row:
            self.label.append(data.strip().upper())

    def handle_endtag(self, tag):
        if self.in_row and tag == "tr":
            if "EX-99.1" in self.label:
                self.urls.update(self.links)
            self.in_row = False


def sec_reader(limit=LIMIT):
    agent = os.environ.get("SEC_USER_AGENT", "").strip()
    if not agent:
        raise ValueError("set SEC_USER_AGENT to identify your organization and contact")
    opener = build_opener(_NoRedirect())

    def get(url):
        time.sleep(0.35)
        with opener.open(
            Request(url, headers={"User-Agent": agent}), timeout=18
        ) as response:
            if response.geturl() != url or response.status != 200:
                raise ValueError("unexpected response")
            data = response.read(limit + 1)
            if limit > LIMIT and len(data) > limit:
                raise ValueError("invalid response size")
            return data

    return get


def discover(case, get, *, now=lambda: datetime.now(UTC)):
    """No fallback to an older event or an unverified search result."""
    cik = str(case["cik"])
    if not re.fullmatch(r"[0-9]{1,10}", cik) or int(cik) == 0:
        raise ValueError("invalid issuer number")
    trace = []

    def read(url):
        trace.append({"url": url})
        data = get(url)
        if not data or len(data) > LIMIT:
            raise ValueError("invalid response size")
        trace[-1].update(sha256=sha256(data).hexdigest(), retrieved=now().isoformat())
        return data

    try:
        info = json.loads(
            read(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")
        )
        if int(info["cik"]) != int(cik) or case["ticker"] not in info["tickers"]:
            raise ValueError("issuer mismatch")
        items = info["filings"]["recent"]
        events = []
        for form, sections, accession, stamp, day in zip(
            *(
                items[k]
                for k in (
                    "form",
                    "items",
                    "accessionNumber",
                    "acceptanceDateTime",
                    "filingDate",
                )
            ),
            strict=True,
        ):
            if (
                form == "8-K"
                and "2.02" in sections.split(",")
                and day == case.get("filing_date", day)
                and timestamp(stamp) <= timestamp(trace[0]["retrieved"])
            ):
                events.append((timestamp(stamp), accession))
        if not events:
            raise ValueError("no matching earnings filing")
        issued, accession = max(events)
        if not re.fullmatch(r"\d{10}-\d{2}-\d{6}", accession):
            raise ValueError("malformed accession")
        path = f"/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/"
        parser = _Exhibits()
        parser.feed(
            read(f"https://www.sec.gov{path}{accession}-index.html").decode("utf-8-sig")
        )
        parser.close()
        if len(parser.urls) != 1:
            raise ValueError("missing or ambiguous EX-99.1")
        href = parser.urls.pop()
        if not re.fullmatch(re.escape(path) + r"[a-zA-Z0-9_-]+\.html?", href):
            raise ValueError("outside accession")
        url = "https://www.sec.gov" + href
        body = read(url)
        captured = trace[-1]["retrieved"]
        meta = {
            "id": accession,
            "ticker": case["ticker"],
            "source_url": url,
            "sha256": trace[-1]["sha256"],
            "published_at": issued.isoformat(),
            "obtained_at": captured,
        }
        # Always use an actual retrieval clock. Never backdate a research observation.
        if "as_of" in case and timestamp(case["as_of"]) < timestamp(captured):
            raise ValueError("capture after cutoff")
        proof = search(
            dict(case, event_at=issued.isoformat(), as_of=captured, documents=[meta]),
            lambda _: body,
            reads=1,
        )
        return dict(proof, requests=trace, as_of=captured)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {
            "status": "unavailable",
            "proof": None,
            "error": type(exc).__name__,
            "requests": trace,
        }
