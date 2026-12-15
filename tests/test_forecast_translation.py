import asyncio
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from research.industry.selection.panels import RAW, read, replay, request
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.forecast_translation import build, compare
from research_app.mcp_server import create_server
from research_app.store import Store


def example():
    return json.loads(Path("research_app/examples/asml-earnings.json").read_text())


def exercise(client, event=None):
    report = client.post("/events", json=event or example()).json()
    root = f"/reports/{report['report_id']}/revisions/1"
    return root, client.get(root).json()


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Store(tmp_path / "test.sqlite3"), Fixture())) as client:
        yield client


def registration(card, metric="revenue", tolerance="50000000"):
    return dict(
        card_id=card,
        metric=metric,
        tolerance=tolerance,
        deadline="2025-01-31T23:59:59Z",
        purpose="historical_replay",
        resolution_source="ASML Q4 2024 financial statements",
    )


def reported(spec):
    return {
        "status": "reported",
        "key": spec["key"],
        "value": "9263000000",
        "paragraph_id": "actual",
        "document": next(d for d in example()["documents"] if d["id"] == "asml-q4"),
        "note": "公開財報回放",
    }


def test_original_v20_replay_and_strict_guidance():
    raw = read(RAW / "a3.json")
    for key in ("S1", "S2", "S3", "S4"):
        report = replay(request(2), key, raw[key], True)
        cards = report["forecast_translation"]["cards"]
        assert cards and all(c["missing"] and "rows" not in c for c in cards if c["origin"] != "selected")
        if key != "S4":
            assert all(c["status"] == "needs_inputs" for c in cards)
    card = cards[0]
    assert card["origin"] == "selected" and card["reference_kind"] == "unverified_text"
    assert card["rows"]["gross_profit"] == dict(
        baseline="16900000000", revised="16575000000", delta="-325000000"
    )
    assert "貼上文字" in report["markdown"]
    for text in [
        report["event_text"].replace("ASML 指引", "另一家公司 指引"),
        report["event_text"].replace("300 至", "300 億美元至"),
        report["event_text"].replace("2025 年", "2023 年"),
        report["event_text"].replace("毛利率", "營益率"),
        report["event_text"].replace("，毛利率", "。別家毛利率"),
        report["event_text"] + "ASML 指引 2025 年淨營收 320 至 350 億歐元，毛利率 51% 至 53%。",
    ]:
        assert build({**report, "event_text": text})["cards"][0]["status"] == "needs_inputs"
    evidence = {
        "id": "q3:p",
        "quote": report["event_text"],
        "kind": "disclosure",
        "synthetic": False,
        "obtained_at": report["as_of"],
        "published_at": report["as_of"],
    }
    case = dict(report, event_text="", evidence=[evidence])
    assert build(case)["cards"][0]["reference_kind"] == "disclosure"
    for change in (dict(obtained_at="2025-01-01T00:00:00Z"), dict(synthetic=True), dict(kind="scenario")):
        assert build(dict(case, evidence=[dict(evidence, **change)]))["cards"][0]["status"] == "needs_inputs"


def test_plan_preview_registration_alignment_and_resolution(client):
    root, report = exercise(client)
    path = root + "/forecast-translation"
    data = client.get(path).json()
    assert report["forecast_translation"] == data
    spec = registration(next(c["id"] for c in data["cards"] if c.get("scenario") == "bull"))
    query = {k: spec[k] for k in ("card_id", "metric", "tolerance")}
    result = client.post(path + "/preview", json=query).json()
    assert result["rows"]["revenue"] == dict(baseline="7237000000", revised="9287000000", delta="2050000000")
    assert not result["overlap"] and result["revised_band"]["low"] == "9237000000"
    assert not client.get(root + "/earnings").json()["forecasts"]
    for patch in (
        dict(rows={}),
        dict(purpose="live"),
        dict(tolerance="-1"),
        dict(card_id="F999"),
        dict(deadline="2024-10-01T00:00:00Z"),
    ):
        assert client.post(path + "/register", json=dict(spec, **patch)).status_code == 422
    entry = client.post(path + "/register", json=spec).json()
    assert entry["translation"] == result
    assert client.post(path + "/register", json=spec).json() == entry
    actual = reported(entry)
    resolve = f"{root}/forecasts/{entry['id']}/resolve"
    for change in (
        dict(issuer="NVIDIA"),
        dict(basis="IFRS"),
        dict(currency="USD"),
        dict(scope="service"),
        dict(period_end="2024-12-30"),
        dict(metric="gross_profit"),
        dict(duration="year"),
    ):
        assert client.post(resolve, json=dict(actual, key=dict(entry["key"], **change))).status_code == 422
    outcome = client.post(resolve, json=actual).json()
    assert outcome["comparison"]["verdict"] == "revised_only"
    assert outcome["comparison"]["revised_error"] == "-24000000"
    assert outcome["comparison"]["baseline_error"] == "2026000000"
    assert client.post(resolve, json=dict(actual, value="9100000000")).status_code == 422
    assert client.get(root).json() == report


@pytest.mark.parametrize(
    "value,expected", [("20", "baseline_only"), ("25", "both"), ("30", "revised_only"), ("36", "neither")]
)
def test_inclusive_bands(value, expected):
    data = dict(
        baseline_band=dict(low="15", high="25"),
        key={"metric": "revenue"},
        rows={"revenue": {"baseline": "20", "revised": "30"}},
    )
    actual = Decimal(value)
    assert compare(data, "hit" if 25 <= actual <= 35 else "miss", actual)["verdict"] == expected
    for outcome in ("late", "not_disclosed", "redefined"):
        assert compare(data, outcome, None)["verdict"] == "not_comparable"


def unit_case():
    return dict(
        key=dict(
            metric="eps",
            period_end="2024-12-31",
            issuer="ASML",
            duration="quarter",
            basis="US_GAAP",
            currency="EUR",
            scope="consolidated",
        ),
        baseline_source="Analyst model at event",
        assumption="Fewer units and lower ASP",
        falsifier="No price or unit decline",
        model=dict(
            revenue="10000",
            gross_margin="0.4",
            opex="2000",
            opex_delta="50",
            tax_rate="0.2",
            diluted_shares="100",
            other_after_tax="0",
            before=dict(recognized="20", net_price="100", unit_cogs="60"),
            after=dict(recognized="15", net_price="90", unit_cogs="55"),
        ),
    )


def test_manual_product_impact_no_spurious_eps_or_double_count(client):
    root, report = exercise(client)
    path = root + "/forecast-translation"
    card = next(c for c in report["forecast_translation"]["cards"] if c["origin"] == "hypothesis")
    query = dict(card_id=card["id"], metric="eps", tolerance="0.15", case=unit_case())
    assert (
        client.post(path + "/preview", json={k: v for k, v in query.items() if k != "case"}).status_code
        == 422
    )
    result = client.post(path + "/preview", json=query).json()
    assert result["break_even_recognized"] == "24.28571429"
    rows = result["rows"]
    assert rows["revenue"]["delta"] == "-650"
    assert rows["gross_profit"]["delta"] == "-275"
    assert rows["operating_income"]["delta"] == "-325"
    assert rows["eps"] == dict(baseline="16", revised="13.4", delta="-2.6")
    spec = registration(card["id"], "eps", "0.15") | query
    assert client.post(path + "/register", json=spec).status_code == 422
    spec["case"]["evidence_ids"] = ["asml-q3:guidance"]
    assert client.post(path + "/register", json=spec).status_code == 200
    for change in (
        dict(revenue_delta="0"),
        dict(opex=None),
        dict(tax_rate="1.5"),
        dict(diluted_shares=0),
        dict(revenue=20),
        dict(after=None),
        dict(opex_delta="-3000"),
        dict(other_after_tax=None),
    ):
        bad = deepcopy(query)
        bad["case"]["model"].update(change)
        assert client.post(path + "/preview", json=bad).status_code == 422


def test_partial_model_and_attached_disclosure_cutoff(client):
    root, report = exercise(client)
    path = root + "/forecast-translation"
    card = next(c for c in report["forecast_translation"]["cards"] if c["origin"] == "hypothesis")
    spec = registration(card["id"], "gross_profit", "100")
    case = unit_case()
    case["key"]["metric"] = "gross_profit"
    case["model"] = dict(revenue="10000", gross_margin=".4", revenue_delta="-500", margin_delta=".02")
    query = {k: spec[k] for k in ("card_id", "metric", "tolerance")} | {"case": case}
    out = client.post(path + "/preview", json=query).json()
    assert set(out["rows"]) == {"revenue", "gross_profit", "gross_margin"}
    assert out["rows"]["gross_profit"]["revised"] == "3990" and out["overlap"]
    case["key"]["metric"] = "eps"
    assert client.post(path + "/preview", json=dict(query, metric="eps")).status_code == 422
    case["key"]["metric"] = "gross_profit"
    spec["case"] = case
    case["disclosure"] = dict(reported({"key": {}})["document"], id="future")
    assert client.post(path + "/register", json=spec).status_code == 422
    original = next(d for d in example()["documents"] if d["id"] == "asml-q3")
    case["disclosure"] = dict(original, paragraphs={"outlook": original["paragraphs"]["guidance"]})
    assert client.post(path + "/register", json=spec).status_code == 422
    case["disclosure"]["id"] = "separate"
    case["disclosure"]["synthetic"] = True
    assert client.post(path + "/register", json=spec).status_code == 422
    case["disclosure"]["synthetic"] = False
    frozen = client.post(path + "/register", json=spec).json()
    assert frozen["evidence_ids"] == ["separate:outlook"]
    assert client.get(root).json() == report


def test_isolated_link_changes_only_one_driver_and_refreshes_on_child(client):
    root, original = exercise(client)

    def link(key, stance, metric, delta, segment=None):
        return dict(
            id=key,
            hypothesis_stance=stance,
            scenario="base",
            hypothesis_summary=key,
            evidence_ids=["asml-q3:guidance"],
            assumption=key,
            public_check="Q4 figures",
            falsifier="no change",
            impacts=[dict(period_end="2024-12-31", metric=metric, delta=delta, segment=segment)],
        )

    links = [
        link("units", "bear", "segment_revenue", "-100000000", "net_system_sales"),
        link("price_mix", "bull", "gross_margin", "0.01"),
    ]
    response = client.post(
        root.split("/revisions/")[0] + "/earnings/branches", json=dict(parent_revision=1, driver_links=links)
    )
    assert response.status_code == 200, response.text
    cards = response.json()["forecast_translation"]["cards"]
    a, b = [c for c in cards if c["origin"] == "link"]
    assert a["rows"]["revenue"] == dict(baseline="9000000000", revised="8900000000", delta="-100000000")
    assert a["rows"]["gross_margin"]["delta"] == "0" and b["rows"]["revenue"]["delta"] == "0"
    assert b["rows"]["gross_profit"]["delta"] == "89000000"
    assert Decimal(a["rows"]["eps"]["delta"]) < 0 < Decimal(b["rows"]["eps"]["delta"])
    assert next(c for c in cards if c["origin"] == "hypothesis" and c["stance"] == "bear")[
        "scenario_ids"
    ] == [a["id"]]
    assert client.get(root).json() == original


def test_mcp_translation(tmp_path):
    db = Store(tmp_path / "mcp.sqlite3")
    with TestClient(create_app(db, Fixture())) as app:
        _, report = exercise(app)
    server = create_server(db, Fixture())

    def invoke(**options):
        _, result = asyncio.run(
            server.call_tool("forecast_translate", dict(report_id=report["report_id"], revision=1, **options))
        )
        return result

    cards = invoke()["cards"]
    assert (
        invoke(inputs=dict(card_id=cards[0]["id"], metric="revenue", tolerance="100"))["rows"]
        == cards[0]["rows"]
    )


def test_export_reopens_and_keeps_user_text_literal(client):
    from io import BytesIO
    from openpyxl import load_workbook

    root, report = exercise(client)
    path = root + "/forecast-translation"
    spec = registration("F3")
    spec["resolution_source"] = "=1+2"
    saved = client.post(path + "/register", json=spec).json()
    actual = reported(saved)
    assert client.post(f"{root}/forecasts/{saved['id']}/resolve", json=actual).status_code == 200
    result = client.get(path + ".xlsx")
    assert result.status_code == 200
    book = load_workbook(BytesIO(result.content))
    assert book.sheetnames == ["原始假說", "財報預估", "實績核對", "來源"]
    row = book["實績核對"][2]
    assert row[8].value == 9263000000 and "revised_only" in row[9].value
    assert row[14].data_type == "s" and row[14].value == "=1+2"
    assert any(row[0].value == saved["id"] for row in book["來源"].iter_rows())
    assert book["財報預估"]["G2"].data_type == "n"
