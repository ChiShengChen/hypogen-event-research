"""V23 evidence boundary, stopping decisions and the opt-in financial audit trail."""

import asyncio
import json
from copy import deepcopy
from decimal import Decimal as D
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from research.industry.forecast.v23 import study
from research_app import active_forecast as v
from research_app import sequential_forecast as seq
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.sec_quarters import TAX_TAGS, Snapshot, tax_pairs
from research_app.store import Store

PANEL = study.HERE / "2026-Q2"
DATA = study.read(PANEL / "inputs.json")["cases"]
ANSWERS = study.read(PANEL / "outcomes.json")
ASOF = Snapshot.model_validate(DATA["ADBE"]).quarters[-1].published


def raw(name="ADBE", actual=False):
    data = deepcopy(DATA[name])
    if actual:
        data["quarters"].append(deepcopy(ANSWERS[name]))
    return data


def forecast(book=None, **kw):
    req = v.Request(strategy="v23", snapshot=book or raw(), **kw)
    return v.predict(req, ASOF)


def create(db):
    event = Event(event_text="ADBE 產品報價與替代方案", research_target="ADBE", as_of=ASOF)
    return db.create(event, Fixture())["report_id"]


def test_four_panel_frozen_forecasts_and_separate_outcomes():
    study.study("verify")


@pytest.mark.parametrize(
    "options",
    [
        {"budget": 2},
        {"strategy": "v23", "budget": 5},
        {"strategy": "v23", "budget": True},
        {"strategy": "v23", "budget": -1},
        {"strategy": "v23", "material_eps": -1},
        {"strategy": "v23", "cost_eps": "NaN"},
        {"strategy": "other"},
    ],
)
def test_invalid_request(options):
    with pytest.raises(ValidationError):
        v.Request(snapshot=raw(), **options)


def test_no_future_or_unpaid_signals(monkeypatch):
    normal = forecast(budget=1)
    data = raw(actual=True)
    data["quarters"][-2].update(pretax="12", income_tax="1", gross="5800000000")
    paid = []
    real = seq.signal

    def guarded(event, previous, driver):
        if event.published == ASOF:
            paid.append(driver)
            assert driver == "revenue"
        return real(event, previous, driver)

    monkeypatch.setattr(seq, "signal", guarded)
    assert forecast(data, budget=1) == normal
    assert paid == ["revenue"]
    assert normal["stop_code"] == "budget"
    assert not forecast(budget=0)["steps"]
    assert forecast(cost_eps="100")["stop_code"] == "cost"
    assert len(paid) == 1


def test_revealed_value_changes_the_continuation():
    normal = forecast()
    assert normal["applied"] == ["revenue", "opex", "tax_rate", "gross_margin"]
    assert normal["stop_code"] == "complete"
    steps = normal["steps"]
    assert steps[-1]["after"] == normal["rows"]["eps"]["revised"]
    assert [s["after"] for s in steps[:-1]] == [s["before"] for s in steps[1:]]
    changed = raw()
    changed["quarters"][-1]["revenue"] = "7279800000"
    second = forecast(changed)
    assert normal["ranking"] == second["ranking"]
    assert second["applied"] == ["revenue"]
    assert second["stop_code"] == "stable" and not second["remaining_stress"]["can_flip"]
    assert forecast(material_eps="200")["queries"] == 1


def test_cost_and_failed_tax_query():
    req = v.Request(snapshot=raw("INTC"), strategy="v23", cost_eps=".00001")
    out = v.predict(req, req.snapshot.quarters[-1].published)
    last = out["steps"][-1]
    assert last["driver"] == "tax_rate" and not last["applied"]
    assert last["after"] == last["before"] and "failure" in last["value"]
    assert out["queries"] == 2 and out["applied"] == ["gross_margin"]
    assert D(out["total_cost_eps"]) == req.cost_eps * 2
    assert "tax_rate" not in [d["driver"] for d in out["remaining_ranking"]]


def test_empty_history_and_legacy_quarters():
    book = raw()
    for q in book["quarters"]:
        q.pop("income_tax", None)
        q.pop("pretax", None)
    assert "tax_rate" not in forecast(book)["observed"]
    book["quarters"] = book["quarters"][-4:]
    assert forecast(book)["stop_code"] == "history"


def test_tax_rate_and_after_tax_bridge():
    base = Snapshot.model_validate(raw()).quarters[-1]
    assert seq.model(base, {"tax_rate": D(1)}) is None
    assert seq.tax_rate(base.model_copy(update=dict(pretax=D(-1)))) is None
    assert seq.tax_rate(base.model_copy(update=dict(income_tax=D(-1)))) is None
    assert seq.tax_rate(base.model_copy(update=dict(pretax=D(0)))) is None
    assert seq.tax_rate(base.model_copy(update=dict(income_tax=base.pretax + 1))) is None
    shock = seq.model(base, {"tax_rate": D(".02")})
    assert abs(seq.eps(shock) - (base.net - D(".02") * base.pretax) / base.shares) < D(".00000001")
    broken = raw()
    del broken["quarters"][-1]["pretax"]
    with pytest.raises(ValidationError):
        Snapshot.model_validate(broken)


def test_only_same_quarter_tax_pairs():
    r = dict(
        form="10-Q", accn="one", filed="2025-07-10", fp="Q2", start="2025-04-01", end="2025-06-30", val=4
    )

    def data(*rows):
        tags = {
            TAX_TAGS["pretax"]: {"units": {"USD": [r]}},
            TAX_TAGS["income_tax"]: {"units": {"USD": list(rows)}},
        }
        return tax_pairs({"facts": {"us-gaap": tags}})

    assert len(data(r)) == 1
    for diff in [
        dict(start="2025-01-01"),
        dict(start="2025-04-02"),
        dict(accn="two"),
        dict(fp="Q3"),
        dict(filed="2025-07-11"),
    ]:
        assert not data(r | diff)
    assert not data(r, r | dict(val=5))


def test_frozen_consensus_and_boundary():
    key = dict(
        issuer="ADBE",
        basis="US_GAAP",
        duration="quarter",
        currency="USD",
        scope="consolidated",
        period_end=ANSWERS["ADBE"]["end"],
    )
    b = dict(
        key=key,
        references={"consensus": {"eps": dict(low="4.62", high="4.62", mid="4.62", provider="test")}},
    )
    report = dict(target="ADBE", as_of=ASOF.isoformat(), forecast_translation={"baselines": [b]})
    req = v.Request(snapshot=raw(), strategy="v23", period_end=key["period_end"])
    p = v.preview(report, req)
    assert p["target_kind"] == "consensus" and p["target_eps"] == "4.62"
    assert v.resolve(p, Snapshot.model_validate(raw(actual=True)))["actual_verdict"] == "within"
    assert seq.direction("4.63", "4.62", D(".01")) == "within"
    report["forecast_translation"]["baselines"].append(b)
    with pytest.raises(EarningsError):
        v.preview(report, req)
    key["currency"] = "TWD"
    assert v.preview(report, req)["target_kind"] == "prior_year"


def test_settlement_and_excel(tmp_path):
    db = Store(tmp_path / "book.sqlite3")
    rid = create(db)
    path = f"/reports/{rid}/revisions/1/forecast-translation/active"
    payload = dict(snapshot=raw(), strategy="v23", card_id="F1")
    before = db.revision(rid, 1)
    with TestClient(create_app(db, Fixture())) as api:
        prev = api.post(path + "/preview", json=payload).json()
        assert prev["original"]["id"] == "F1" and prev["queries"] == 4
        assert not api.get(path).json()["records"]
        record = api.post(path + "/register", json=payload).json()
        assert record["id"] == prev["fingerprint"]
        assert api.post(path + "/register", json=payload).json() == record
        url = path + "/" + record["id"] + "/resolve"
        assert api.post(url, json=raw()).status_code == 422
        actual = raw(actual=True)
        result = api.post(url, json=actual).json()
        assert set(result["driver_directions"]) == set(prev["applied"])
        assert result["verdict_hit"]
        assert result == api.post(url, json=actual).json()
        actual["quarters"][-1]["income_tax"] = "1"
        assert api.post(url, json=actual).status_code == 422
        assert api.post(path + "/register", json=payload | {"budget": 0}).is_success

        def export():
            return load_workbook(BytesIO(api.get(path.removesuffix("/active") + ".xlsx").content))

        book = export()
        assert book["V23 查證"]["A2"].value == "ADBE"
        sheet = book["V23 步驟"]
        assert sheet.max_row == 6 and sheet["D6"].value == 0 and sheet["P6"].value
        assert sheet["H5"].value == float(prev["rows"]["eps"]["revised"])
        assert sheet["Q2"].value == result["actual_verdict"]
        assert api.post(path + "/register", json={"snapshot": raw()}).is_success
        assert "財報查證" in export().sheetnames
    assert db.revision(rid, 1) == before


def test_mcp_preview(tmp_path):
    db = Store(tmp_path / "mcp.sqlite3")
    rid = create(db)
    server = create_server(db, Fixture())

    async def ask():
        _, result = await server.call_tool(
            "forecast_active", dict(report_id=rid, revision=1, inputs=dict(snapshot=raw(), strategy="v23"))
        )
        return result

    assert asyncio.run(ask())["queries"] == 4


def test_auto_config_cache_and_preserved_discovery(tmp_path, monkeypatch):
    db = Store(tmp_path / "cache.sqlite3")
    monkeypatch.delenv("RESEARCH_V22_SEC_DIR", raising=False)
    original = create(db)
    monkeypatch.setenv("RESEARCH_V22_SEC_DIR", str(tmp_path))
    monkeypatch.setenv("RESEARCH_FORECAST_STRATEGY", "v23")
    file = tmp_path / "ADBE.json"
    book = raw()
    file.write_text(json.dumps(book))
    assert "rows" not in db.revision(create(db), 1)["v23"]
    book["captured_at"] = ASOF.isoformat()
    file.write_text(json.dumps(book))
    new = create(db)
    assert new == create(db) and new != original
    report = db.revision(new, 1)
    assert "第 4 步" in report["markdown"]
    assert report["hypotheses"] == db.revision(original, 1)["hypotheses"]
    monkeypatch.setenv("RESEARCH_V23_BUDGET", "1")
    assert db.revision(create(db), 1)["v23"]["queries"] == 1
    monkeypatch.setenv("RESEARCH_V23_BUDGET", "9")
    assert "rows" not in db.revision(create(db), 1)["v23"]
