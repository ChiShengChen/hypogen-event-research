"""Market comparisons must remain auditable and independent of the provider's forecast."""

from datetime import datetime, timedelta
from decimal import Decimal
from html import escape
from io import BytesIO
import json

from fastapi.testclient import TestClient
import httpx
from openpyxl import load_workbook
import pytest

from research.industry.forecast.consensus.replay import HERE, replay
from research_app import consensus_feed as feed
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings_baseline import Book, gap
from research_app.store import Store

TSV = (HERE / "inputs/2026Q3.tsv").read_bytes()
NOW = datetime.fromisoformat("2026-12-15T05:00:00Z")
SAVED = HERE / "tesla.json"


def html(raw=TSV):
    title, day, *table = raw.decode().splitlines()
    # Mimic a spacer column and nested styling. Non-GAAP must never overwrite the GAAP row.
    table.append(table[-1].replace("EPS - GAAP", "EPS - non-GAAP").replace("0.23", "0.48"))
    body = f"<h2>{title}</h2><time>{day}</time> Tesla company-compiled <table>"
    for i, line in enumerate(table):
        fields = line.split("\t")
        fields.insert(1 if i == 0 else 5, " ")
        body += "<tr>" + "".join("<td><b>" + escape(f) + "</b></td>" for f in fields) + "</tr>"
    return (body + "</table>").encode()


def test_ir_parses_means_without_treating_median_as_an_endpoint(monkeypatch):
    calls = []

    def respond(request):
        calls.append(str(request.url))
        return httpx.Response(200, text=html().decode(), headers={"Content-Type": "text/html; charset=utf-8"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        monkeypatch.setattr(feed.httpx, "stream", client.stream)
        raw = feed.download("2026Q3")
    assert calls == ["https://ir.tesla.com/press-release/earnings-consensus-third-quarter-2026"]
    rows = feed.tesla_html(raw, "2026Q3", NOW)
    assert len(rows) == 6
    assert all(r.currency == "USD" and r.basis == "US_GAAP" and r.panel.count == 23 for r in rows)
    assert [(r.metric, r.low, r.high, r.panel.median) for r in rows] == [
        (r.metric, r.low, r.high, r.panel.median) for r in feed.tesla_table(TSV, "2026Q3", NOW)
    ]
    quarter, annual, _, sales, _, margin = rows
    assert quarter.low == quarter.high == Decimal("0.23") and quarter.panel.median == Decimal("0.21")
    assert annual.low == Decimal("0.90") and sales.low == 107130000000 and margin.low == Decimal(".184")
    assert str(annual.panel.release_date) == "2026-10-19"
    assert (
        feed.tesla_table((HERE / "inputs/2025Q4.tsv").read_bytes(), "2025Q4", NOW)[1].period_end.year == 2026
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Q3-2026", "Q4-2026"),
        ("Oct 19, 2026", "Dec 19, 2026"),
        ("Average", "Median"),
        ("EPS - GAAP", "EPS - non-GAAP"),
        ("0.23", ""),
        ("28,341", "2,8341"),
        ("18.4%", "18.4"),
        ("0.26\t23", "0.26\t0"),
        ("0.90", "NaN"),
        ("17.9%", "117.9%"),
    ],
)
def test_schema_and_availability_drift_fails_closed(before, after):
    assert before.encode() in TSV
    with pytest.raises(ValueError):
        feed.tesla_table(TSV.replace(before.encode(), after.encode()), "2026Q3", NOW)


def test_download_limits_and_fixed_origin(monkeypatch):
    with pytest.raises(ValueError):
        feed.download("2026Q3?extra=1")
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(302, headers={"Location": "https://example.com"})
        )
    ) as client:
        monkeypatch.setattr(feed.httpx, "stream", client.stream)
        with pytest.raises(httpx.HTTPStatusError):
            feed.download("2026Q3")
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, content=b"123456", headers={"Content-Type": "text/html"})
        )
    ) as client:
        monkeypatch.setattr(feed.httpx, "stream", client.stream)
        monkeypatch.setattr(feed, "LIMIT", 5)
        with pytest.raises(ValueError):
            feed.download("2026Q3")


def test_bulk_capture_idempotent_and_existing_book_preserved(tmp_path):
    csv = (
        ",".join(feed.COLUMNS)
        + "\n"
        + "A,2026-12-31,year,US_GAAP,USD,diluted_eps,3.7,3.5,8,2026-12-01T00:00:00Z,Test,https://example.org/file\n"
        + "B,2027-03-31,quarter,IFRS,TWD,revenue,340,330,5,2026-12-01T00:00:00Z,Test,https://example.org/file\n"
    ).encode()
    target = tmp_path / "book.json"
    target.write_bytes(SAVED.read_bytes())
    rows = feed.licensed_csv(csv, NOW)
    assert feed.update_book(target, rows) == 2
    before = target.read_bytes()
    assert feed.update_book(target, feed.licensed_csv(csv, NOW + timedelta(days=1))) == 0
    assert target.read_bytes() == before
    book = Book.model_validate_json(before)
    assert book.rows[0].nine_months and book.rows[-2].obtained_at == NOW
    with pytest.raises(ValueError):
        feed.update_book(target, feed.licensed_csv(csv.replace(b"3.7", b"3.8"), NOW))
    assert target.read_bytes() == before
    for invalid in (
        csv.replace(b"diluted_eps", b"EPS"),
        csv.replace(b"2026-12-01", b"2026-12-18"),
        csv.replace(b",8,", b",0,"),
    ):
        with pytest.raises(ValueError):
            feed.licensed_csv(invalid, NOW)


def test_replay_files_and_subset_consistency():
    book, results = replay()
    assert book == Book.model_validate_json(SAVED.read_bytes())
    assert results == json.loads((HERE / "results.json").read_bytes())
    assert results["mode"] == "retrospective_only"
    assert len(results["quarters"]) == 4
    q3 = results["quarters"][-1]
    assert (q3["actual_minus_mean"], q3["actual_minus_median"]) == ("-0.01", "0.01")
    assert [q3[k] for k in ("gross_profit_delta_m", "expense_delta_m", "operating_delta_m")] == [
        "433",
        "436",
        "-3",
    ]
    assert results["quarters"][2]["rounded_mean_residual_m"] == "1"
    assert results["annual"]["consensus_change"]["delta"] == "-0.35"


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv("RESEARCH_BASELINE_FILE", str(SAVED))
    with TestClient(create_app(Store(tmp_path / "test.db"), Fixture())) as client:
        yield client


def event(client, as_of=NOW):
    r = client.post(
        "/events",
        json=dict(
            research_target="Tesla", event_text="Tesla 全年稀釋 EPS 的目標能否達成？", as_of=as_of.isoformat()
        ),
    )
    assert r.status_code == 200, r.text
    return "/reports/" + r.json()["report_id"] + "/revisions/1"


def test_automatic_threshold_markdown_and_excel(api):
    path = event(api)
    r = api.get(path).json()
    (annual,) = r["forecast_translation"]["baselines"]
    assert "eps_gap" not in annual and annual["values"] == {}
    q = annual["remaining_quarter"]
    assert q["required_diluted_numerator"] == "805100000" and q["required_revenue"] == "28461000000"
    assert q["per_million_shares"] == "900000" and q["predates_interim"]
    assert "805,100,000" in r["markdown"] and "23 份估計" in r["markdown"]
    assert gap("0.91", annual["references"]["consensus"]["eps"])["vs_median"] == "0.01"
    xlsx = load_workbook(BytesIO(api.get(path + "/forecast-translation.xlsx").content))
    assert any(row[2] == q["question"] for row in xlsx["原始假說"].values)
    assert any(row[6] == "nine_months" for row in xlsx["來源"].values)
    assert any(row[6] == "prior_consensus" for row in xlsx["來源"].values)


def test_no_backdating_and_no_cross_basis_or_mixed_vintages(api):
    path = event(api, datetime.fromisoformat("2026-10-21T00:00:00Z"))
    assert not api.get(path).json()["forecast_translation"]["baselines"]
    assert (
        api.post(path + "/forecast-translation/baselines", json=json.loads(SAVED.read_bytes())).status_code
        == 422
    )
    path = event(api)

    def submit(rows):
        return api.post(path + "/forecast-translation/baselines", json=rows)

    payload = json.loads(SAVED.read_bytes())
    interim = payload["rows"][0]
    interim["basis"] = "adjusted"
    results = submit(payload).json()["forecast_translation"]["baselines"]
    assert all("remaining_quarter" not in r for r in results)
    interim["basis"] = "US_GAAP"
    interim["nine_months"]["period_end"] = "2025-09-30"
    assert submit(payload).status_code == 422
    interim["nine_months"]["period_end"] = "2026-09-30"
    sales = next(
        r
        for r in payload["rows"]
        if r.get("metric") == "revenue" and r["panel"]["release_date"] == "2026-10-19"
    )
    sales["source"] = "https://example.org/another"
    (annual,) = submit(payload).json()["forecast_translation"]["baselines"]
    assert "required_revenue" not in annual["remaining_quarter"]
    current = next(
        r for r in payload["rows"] if r.get("metric") == "eps" and r["panel"]["release_date"] == "2026-10-19"
    )
    payload["rows"].append(dict(current, panel=dict(current["panel"], median="1.1")))
    (annual,) = submit(payload).json()["forecast_translation"]["baselines"]
    assert "remaining_quarter" not in annual and "eps" not in annual["references"]["consensus"]
