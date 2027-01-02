"""Figures and tagging patterns are taken from real filings: Apple, BorgWarner, IBM and Disney."""
from datetime import datetime, timezone
from decimal import Decimal
import json

import pytest

from research_app import product_revenue as pr
from research_app.schema import Event

SALES = "RevenueFromContractWithCustomerExcludingAssessedTax"
PRODUCT, SEGMENT = "srt:ProductOrServiceAxis", "us-gaap:StatementBusinessSegmentsAxis"
OPERATING = {"us-gaap:ConsolidationItemsAxis": "us-gaap:OperatingSegmentsMember"}
NOW, BEFORE = ("2024-12-29", "2025-03-29"), ("2023-12-31", "2024-03-30")


def instance(rows, form="10-Q", end="2025-03-29", unit="iso4217:USD", name="Apple Inc.", head=""):
    """``rows``: (tag, (start, end), dims, millions)."""
    out = [f'<?xml version="1.0"?>{head}<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:link="http://www.xbrl.org/2003/linkbase" '
           'xmlns:xlink="http://www.w3.org/1999/xlink" xmlns:xbrldi="http://xbrl.org/2006/xbrldi" xmlns:us-gaap="http://fasb.org/us-gaap/2024" '
           'xmlns:dei="http://xbrl.sec.gov/dei/2024"><link:schemaRef xlink:href="aapl-20250329.xsd"/>'
           f'<unit id="u"><measure>{unit}</measure></unit><context id="d"><period><startDate>{NOW[0]}</startDate><endDate>{end}</endDate></period></context>'
           f'<dei:DocumentType contextRef="d">{form}</dei:DocumentType><dei:DocumentPeriodEndDate contextRef="d">{end}</dei:DocumentPeriodEndDate>'
           f'<dei:EntityRegistrantName contextRef="d">{name}</dei:EntityRegistrantName>']
    for n, (tag, (start, stop), dims, millions) in enumerate(rows):
        members = "".join(f'<xbrldi:explicitMember dimension="{a}">{m}</xbrldi:explicitMember>' for a, m in dims.items())
        out.append(f'<context id="c{n}"><entity><segment>{members}</segment></entity><period><startDate>{start}</startDate><endDate>{stop}</endDate></period></context>'
                   f'<us-gaap:{tag} contextRef="c{n}" unitRef="u" decimals="-6">{millions}000000</us-gaap:{tag}>')
    return ("".join(out) + "</xbrl>").encode()


LABELS = b"""<link:linkbase xmlns:link="http://www.xbrl.org/2003/linkbase" xmlns:xlink="http://www.w3.org/1999/xlink"><link:labelLink>
<link:label xlink:label="l" xlink:role="http://www.xbrl.org/2003/role/label" xml:lang="en-US">iPhone [Member]</link:label>
<link:loc xlink:label="k" xlink:href="aapl-20250329.xsd#aapl_IPhoneMember"/><link:labelArc xlink:from="k" xlink:to="l"/>
</link:labelLink></link:linkbase>"""

APPLE = [(SALES, NOW, {}, 95359), (SALES, BEFORE, {}, 90753)] + [
    (SALES, when, {PRODUCT: member}, value) for member, now, before in (
        ("us-gaap:ProductMember", 68714, 66886), ("aapl:IPhoneMember", 46841, 45963), ("us-gaap:ServiceMember", 26645, 23867))
    for when, value in ((NOW, now), (BEFORE, before))] + [
    (SALES, NOW, {SEGMENT: "aapl:GreaterChinaSegmentMember"}, 16002), (SALES, NOW, {SEGMENT: "aapl:AmericasSegmentMember"}, 79357),
    # Year to date, a region inside a segment and an interest figure must not enter the tables.
    (SALES, ("2024-09-29", "2025-03-29"), {PRODUCT: "aapl:IPhoneMember"}, 115979),
    (SALES, NOW, {SEGMENT: "aapl:AmericasSegmentMember", "srt:StatementGeographicalAxis": "country:US"}, 1)]


def test_quarter_table_has_shares_and_year_earlier_growth():
    text = pr.paragraphs(pr.breakdown(instance(APPLE), lambda name: LABELS if name == "aapl-20250329_lab.xml" else b""))
    assert "公司總營收 95,359 百萬美元，去年同期 90,753 百萬美元，年增 +5.1%" in text["product"]
    assert "iPhone 46,841 百萬美元，占總營收 49.1%，去年同期 45,963 百萬美元，年增 +1.9%" in text["product"]
    assert "不可相加" in text["product"] and "115,979" not in text["product"]
    assert "Greater China 16,002 百萬美元，占總營收 16.8%；" not in text["segment"]  # smallest last
    assert text["segment"].endswith("Greater China 16,002 百萬美元，占總營收 16.8%。")


def test_missing_label_file_falls_back_to_the_tag():
    def broken(name):
        raise OSError
    assert "I Phone 46,841" in pr.paragraphs(pr.breakdown(instance(APPLE), broken))["product"]


def test_sales_to_customers_win_over_figures_with_intersegment_sales():
    """BorgWarner states both; IBM's segment subtotal must not be read as the company total."""
    rows = [(SALES, NOW, {}, 3648), (SALES, NOW, OPERATING, 3662)]
    for member, external, gross in (("bwa:TurbosMember", 1440, 1442), ("bwa:DrivetrainMember", 1450, 1455)):
        rows += [(SALES, NOW, {SEGMENT: member}, external), (SALES, NOW, {SEGMENT: member, **OPERATING}, gross)]
    found = pr.breakdown(instance(rows))
    assert found["total"] == Decimal("3648000000")
    assert [r["value"] / 1_000_000 for r in found["tables"]["segment"]] == [1450, 1440]


def test_marked_segments_and_nested_products_are_used_when_nothing_plainer_exists():
    rows = [("Revenues", NOW, {}, 100), ("Revenues", NOW, {PRODUCT: "us-gaap:ServiceMember"}, 60), ("Revenues", NOW, {PRODUCT: "us-gaap:ProductMember"}, 40)]
    for segment, product, value in (("SoftwareMember", "HybridPlatformMember", 70), ("ConsultingMember", "TechnologyMember", 25)):
        rows.append(("Revenues", NOW, {SEGMENT: "ibm:" + segment, PRODUCT: "ibm:" + product, **OPERATING}, value))
        rows.append(("Revenues", NOW, {SEGMENT: "ibm:" + segment, **OPERATING}, value))
    tables = pr.breakdown(instance(rows))["tables"]
    assert [r["label"] for r in tables["product"]] == ["Software / Hybrid Platform", "Consulting / Technology"]
    assert [r["label"] for r in tables["segment"]] == ["Software", "Consulting"]


def test_eliminations_conflicts_and_uninformative_rows():
    rows = [(SALES, NOW, {}, 100), (SALES, NOW, {SEGMENT: "dis:SportsMember"}, 40), (SALES, NOW, {SEGMENT: "dis:EntertainmentMember"}, 62),
            (SALES, NOW, {SEGMENT: "dis:SegmentEliminationsMember"}, -2), (SALES, NOW, {SEGMENT: "dis:TotalMember"}, 100),
            (SALES, NOW, {SEGMENT: "dis:OtherMember"}, 7), (SALES, NOW, {SEGMENT: "dis:OtherMember"}, 9)]
    text = pr.paragraphs(pr.breakdown(instance(rows)))["segment"]
    assert "沖銷或負值項目未列" in text and "Eliminations" not in text and "Total " not in text and "Other" not in text
    single = [(SALES, NOW, {}, 100), (SALES, NOW, {SEGMENT: "x:OnlySegmentMember"}, 100)]
    assert pr.breakdown(instance(single))["tables"] == {}


def test_a_document_type_declaration_is_refused():
    with pytest.raises(ValueError):
        pr.breakdown(instance(APPLE, head='<!DOCTYPE x [<!ENTITY a "b">]>'))


def test_ticker_is_read_only_when_it_is_unambiguous():
    assert pr.find_ticker("Navitas Semiconductor (Nasdaq: NVTS) today announced") == "NVTS"
    assert pr.find_ticker("Berkshire (NYSE: BRK.B)") == "BRK-B"
    assert pr.find_ticker("Navitas (Nasdaq: NVTS) and Microchip (Nasdaq: MCHP)") is None
    assert pr.find_ticker("Guidewire Completes Acquisition") is None


class Sec:
    """The SEC as files: a quarterly report with segments only, an annual one with products."""

    def __init__(self, **files):
        self.asked = []
        rows = [("10-Q", "0000320193-25-000057", "2025-05-02T10:01:00.000Z", "aapl-20250329.htm"), ("8-K", "0000320193-25-000050", "2025-05-01T20:30:00.000Z", "x.htm"),
                ("10-K", "0000320193-24-000123", "2024-11-01T10:01:36.000Z", "aapl-20240928.htm")]
        names = ("form", "accessionNumber", "acceptanceDateTime", "primaryDocument")
        base = "https://www.sec.gov/Archives/edgar/data/320193/"
        annual = [(tag, ("2023-10-01", "2024-09-28"), dims, 4 * value) for tag, when, dims, value in APPLE if when == NOW]
        self.files = {"https://www.sec.gov/files/company_tickers.json": json.dumps({"0": {"cik_str": 320193, "ticker": "AAPL"}}),
                      "https://data.sec.gov/submissions/CIK0000320193.json": json.dumps({"cik": "320193", "filings": {"recent": dict(zip(names, map(list, zip(*rows))))}}),
                      base + "000032019325000057/aapl-20250329_htm.xml": instance([r for r in APPLE if PRODUCT not in r[2]]),
                      base + "000032019324000123/aapl-20240928_htm.xml": instance(annual, form="10-K", end="2024-09-28"), **files}

    def __call__(self, url):
        self.asked.append(url)
        if url not in self.files:
            raise OSError(url)
        return self.files[url]


def event(as_of="2025-06-01T00:00:00+00:00"):
    return Event(event_text="Apple update", as_of=as_of)


def test_quarterly_segments_and_annual_products_become_dated_evidence():
    added, audit = pr.enrich(event(), "aapl", Sec(), live=True)
    assert audit["status"] == "added" and [r["form"] for r in audit["reports"]] == ["10-Q", "10-K"]
    assert [sorted(d.paragraphs) for d in added.documents] == [["segment"], ["product"]]
    assert added.documents[0].published_at == datetime(2025, 5, 2, 10, 1, tzinfo=timezone.utc)
    assert added.documents[0].source.endswith("/000032019325000057/aapl-20250329.htm")


def test_a_past_cutoff_never_sees_a_later_report():
    added, audit = pr.enrich(event("2025-05-02T12:00:00+00:00"), "AAPL", Sec(), live=False)
    assert [r["form"] for r in audit["reports"]] == ["10-K"]
    assert all(d.obtained_at <= added.as_of for d in added.documents)
    assert pr.enrich(event("2024-01-01T00:00:00+00:00"), "AAPL", Sec(), live=False)[1]["status"] == "no_filing"


def test_every_failure_leaves_the_event_alone_and_says_why():
    start = event()
    empty = {"https://www.sec.gov/Archives/edgar/data/320193/000032019325000057/aapl-20250329_htm.xml": b"<broken"}
    cases = [(None, Sec(), "no_ticker"), ("AAPL", None, "unconfigured"), ("ZZZZ", Sec(), "not_listed"), ("AAPL", Sec(**empty), "failed")]
    for ticker, get, status in cases:
        same, audit = pr.enrich(start, ticker, get, live=True)
        assert same is start and audit["status"] == status and audit["reason"]


def test_long_brief_receives_the_table_and_reports_it(monkeypatch):
    from fastapi.testclient import TestClient
    from research_app.api import create_app
    from test_deep_brief import Saved, brief

    sec, engine = Sec(), Saved(brief(facts="iPhone 占總營收 49.1% [E1]。"))
    monkeypatch.setattr(pr, "reader", lambda: sec)
    client = TestClient(create_app(object(), engine))
    got = client.post("/events/deep", json={"text": "Apple Inc. update", "ticker": "AAPL"}).json()
    assert any("依部門" in row["quote"] for row in engine.data["evidence"])
    assert got["filings"]["status"] == "added" and "財報營收拆分　已從最近一份財報加入" in got["markdown"]
    assert "程式讀取財報標記" in got["markdown"]
    # Without a ticker or an opt-in to public search nothing is fetched, even when the text names one.
    sec.asked.clear()
    plain = client.post("/events/deep", json={"text": "Apple Inc. (Nasdaq: AAPL) update"}).json()
    assert plain["filings"] is None and sec.asked == []
    assert client.post("/events/deep", json={"text": "x", "ticker": "../etc"}).status_code == 422


def test_a_refused_download_says_who_refused_it():
    from urllib.error import HTTPError, URLError

    def stop(exc):
        def get(url):
            raise exc
        return pr.enrich(event(), "AAPL", get, live=True)[1]["problem"]

    refused = stop(HTTPError("https://www.sec.gov/files/company_tickers.json", 403, "Forbidden", {}, None))
    assert "SEC 拒絕連線" in refused and "HTTP 403" in refused and "company_tickers.json" in refused
    assert "防火牆" in stop(URLError("timed out")) and "timed out" in stop(URLError("timed out"))
