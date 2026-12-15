import json
from decimal import Decimal as D
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from research.industry.forecast.reverse.demo import EVENT, HERE, query, run
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings_baseline import Book
from research_app.reverse_consensus import solve
from research_app.store import Store


def sample():
    return json.loads((HERE / "sample.json").read_bytes())


def test_two_targets_one_product():
    data = run()
    assert data == json.loads((HERE / "results.json").read_bytes())
    firm, product = data["automatic"]
    assert [c["threshold"] for c in firm["checks"]] == ["1049382716.04938272", "0.425", "180000000"]
    assert all(c["status"] == "unrated" for c in firm["checks"])
    q, p, c = product["checks"]
    assert [q["threshold"], p["threshold"], c["threshold"]] == ["2500000", "110", "50"]
    assert q["eps_max"] == "1.704" and q["priority"] and q["status"] == "outside"
    assert p["eps_max"] == "1.8" and p["status"] == "crosses" and not p["priority"]
    assert c["direction"] == "at_most" and c["status"] == "crosses"
    assert product["joint"]["can_reach"] and product["joint"]["eps_max"] == "2.0736"
    after = data["manual"]
    assert after["break_even_recognized"] == "2000000"
    (group,) = after["reverse_checks"]
    assert group["anchor_eps"] == after["eps"]["revised"] == "1.704"
    assert [item["threshold"] for item in group["checks"]] == ["2500000", "105.45454546", "54.54545454"]
    assert all(not item["priority"] for item in group["checks"])


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.delenv("RESEARCH_BASELINE_FILE", raising=False)
    with TestClient(create_app(Store(tmp_path / "db.sqlite3"), Fixture())) as client:
        root = "/reports/" + client.post("/events", json=EVENT).json()["report_id"] + "/revisions/"
        yield client, root


def load(api, book):
    client, root = api
    result = client.post(root + "1/forecast-translation/baselines", json=book)
    assert result.status_code == 200, result.text
    return result.json()


def test_export_and_frozen_assumptions(api):
    client, root = api
    child = load(api, sample())
    url = root + str(child["revision"]) + "/forecast-translation"
    assert "2,500,000 件" in child["markdown"] and "優先查核" in child["markdown"]
    body = query(child)
    body["case"]["disclosure"] = dict(
        id="proof",
        kind="disclosure",
        source="https://issuer.example/item",
        paragraphs={"q": "柏河科技產品的認列口徑。"},
        published_at="2025-03-28T00:00:00Z",
        obtained_at="2025-03-29T00:00:00Z",
    )
    preview = client.post(url + "/preview", json=body).json()
    registered = client.post(
        url + "/register",
        json=dict(
            body, purpose="historical_replay", deadline="2026-03-30T00:00:00Z", resolution_source="年報"
        ),
    )
    assert registered.status_code == 200, registered.text
    assert registered.json()["translation"]["reverse_checks"] == preview["reverse_checks"]
    book = load_workbook(BytesIO(client.get(url + ".xlsx").content))
    assert any(r[1] == "優先查核" and "2,500,000 件" in r[2] for r in book["原始假說"].values)
    assert any(r[6] == "product" for r in book["來源"].values)
    assert not client.get(root + "1").json()["forecast_translation"]["baselines"]


@pytest.mark.parametrize(
    "change",
    [
        "future",
        "wrong_period",
        "other_issuer",
        "conflicting",
        "multiple",
        "no_target",
        "wrong_currency",
        "no_model",
    ],
)
def test_no_unsupported_product_tests(api, change):
    book = sample()
    rows = book["rows"]
    product = rows[-1]
    if change == "future":
        product["obtained_at"] = EVENT["as_of"]
    if change == "wrong_period":
        product["duration"] = "quarter"
    if change == "other_issuer":
        product["issuer"] = "其他公司"
    if change == "wrong_currency":
        product["currency"] = "USD"
    if change == "no_target":
        rows.pop(1)
    if change == "no_model":
        rows.pop(0)
    if change in ("conflicting", "multiple"):
        edit = {"name": "另一型號"} if change == "multiple" else {"other_gross_profit": "1"}
        rows.append(dict(product, product=product["product"] | edit))
    baselines = load(api, book)["forecast_translation"]["baselines"]
    assert all(not group.get("product") for b in baselines for group in b.get("reverse_checks", []))


def test_signed_slopes_zero_quantities_and_infeasible_targets():
    key = dict(issuer="A", period_end="2027-03-31", currency="USD")
    fixed = dict(opex=D(2), tax_rate=D(0), other_after_tax=D(0), diluted_shares=D(1))
    ref = dict(mid="3", provider="test", source="https://example.org/eps")
    vals = dict(recognized=D(3), net_price=D(2), unit_cogs=D(3))

    def check(units, other=9, **edits):
        return solve(key, ref, fixed=fixed | edits, values=units, other_gp=D(other), name="X", unit="件")

    q, p, c = check(vals)["checks"]
    assert (q["threshold"], q["direction"]) == ("4", "at_most")
    assert check(vals, other=0)["checks"][0]["status"] == "infeasible"
    assert check(vals | dict(net_price=D(3)))["checks"][0]["status"] == "flat"
    zero = check(vals | dict(recognized=D(0)))
    assert all(r["status"] == "flat" and "threshold" not in r for r in zero["checks"][1:])
    assert check(vals, tax_rate=D(1)) is None
    firm = solve(key, ref, fixed=fixed, values=dict(revenue=D(3), gross_margin=D(0), opex=D(2)))
    assert [c["status"] for c in firm["checks"]] == ["flat", "infeasible", "infeasible"]


def test_same_priority_for_identical_evidence_tier(api):
    book = sample()
    entry = book["rows"][-1]["product"]
    entry["net_price"] = dict(low="99", high="101")
    entry["unit_cogs"] = dict(low="59", high="61")
    b = load(api, book)["forecast_translation"]["baselines"][0]
    product = b["reverse_checks"][1]
    assert all(c["priority"] for c in product["checks"])
    assert not product["joint"]["can_reach"]
    entry["recognized"] = dict(low="2200000", high="1000000")
    with pytest.raises(ValueError):
        Book.model_validate(book)
