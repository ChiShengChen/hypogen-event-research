"""V24 pooling boundaries, evidence costs, abstention, consensus and workbook integration."""

import asyncio
import json
from copy import deepcopy
from decimal import Decimal as D
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from research.industry.forecast.v23 import ablation
from research.industry.forecast.v24 import share_audit, study
from research.industry.forecast.v24.prepare import NEW
from research_app import active_forecast as v
from research_app import economic_forecast as econ
from research_app import sequential_forecast as seq
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.forecast_export import workbook
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

BOOK = study.PRIOR["ADBE"]
SPEC = v.Request(strategy="v24", snapshot=BOOK)
ASOF = SPEC.snapshot.quarters[-1].published
ANSWER = study.read(study.OLD / "2026-Q2" / "outcomes.json")["ADBE"]
PERIOD = ANSWER["end"]
ACTUAL = {**BOOK, "quarters": BOOK["quarters"] + [ANSWER]}
VAL = dict(
    annual_eps="18",
    annual_shares="400000000",
    fiscal_year_end="2026-11-30",
    multiples=["20", "15"],
    assumption="=hypothetical example",
)
POOL = study.pool_for("ADBE")


def predict(book=BOOK, **kwargs):
    return v.predict(v.Request(strategy="v24", snapshot=book, **kwargs), ASOF)


def reference(currency="USD"):
    b = dict(
        key=dict(
            issuer="ADBE",
            period_end=PERIOD,
            duration="quarter",
            basis="US_GAAP",
            scope="consolidated",
            currency=currency,
        ),
        references=dict(consensus=dict(eps=dict(low="4.40", mid="4.60", high="4.80", provider="fixture"))),
    )
    return dict(target="ADBE", as_of=ASOF.isoformat(), forecast_translation=dict(baselines=[b]))


def create(db):
    return db.create(
        Event(event_text="ADBE 產品報價與替代方案", research_target="ADBE", as_of=ASOF), Fixture()
    )["report_id"]


def test_locked_transfer_and_posthoc_analyses():
    assert not set(NEW) & set(study.PRIOR)
    panel = study.read(study.HERE / "transfer" / "inputs.json")
    assert len(NEW) == 46 and len(panel["cases"]) == 21
    assert set(panel["cases"]) | set(panel["excluded"]) == set(NEW)
    study.run("verify", ["transfer"])
    assert share_audit.run() == study.read(study.HERE / "share_audit.json")
    assert ablation.run() == study.read(ablation.DEST)


def test_beta_estimation_and_paid_opex_replaces_inference():
    first = predict(pool=POOL, budget=1)
    assert first["applied"] == ["revenue"]
    fit = first["elasticity"]
    assert all(s["n"] for s in fit["levels"].values()) and 0 < D(fit["beta"]) < 1
    event, prior, base, _ = v.context(SPEC.snapshot.quarters, ASOF, None)
    g = event.revenue / prior.revenue - 1
    expected = v.observe(base, "opex") * D(fit["beta"]) * g
    assert abs(expected - D(fit["expense_delta"])) < D(5)
    after = predict(pool=POOL)
    assert after["applied"] == ["revenue", "opex"]
    assert D(after["elasticity"]["expense_delta"]) == v.observe(event, "opex") - v.observe(prior, "opex")
    assert after["elasticity"]["expense_source"] == "observed_yoy"
    assert after["steps"][1]["before"] == first["rows"]["eps"]["revised"]


def test_prefix_unseen_input_invariance(monkeypatch):
    original = predict(pool=POOL, budget=1)
    started = []
    signal = seq.signal

    def paid(event, prior, key):
        if event.accession == SPEC.snapshot.quarters[-1].accession:
            started.append(key)
        return signal(event, prior, key)

    monkeypatch.setattr(seq, "signal", paid)
    changed = deepcopy(ACTUAL)
    changed["quarters"][-2].update(gross="5700000000", income_tax="5", pretax="12")
    assert predict(book=changed, pool=POOL, budget=1) == original
    assert started == ["revenue"]
    assert all(h["filed"] < ASOF.date().isoformat() for h in original["history"])
    assert predict(pool=POOL, budget=0)["verdict"] == "defer"
    assert started == ["revenue"]


def test_peer_filing_time_and_live_capture():
    peer = deepcopy(study.PRIOR["CRM"])
    peer["quarters"].append(study.read(study.OLD / "2026-Q2" / "outcomes.json")["CRM"])

    def pool(book):
        return dict(industry="software", peers=[dict(industry="software", snapshot=book)])

    assert predict(pool=pool(peer)) == predict(pool=pool(study.PRIOR["CRM"]))
    with pytest.raises(EarningsError):
        predict(book=BOOK | dict(captured_at=ASOF.isoformat()), pool=pool(peer), purpose="live")


def test_history_cannot_predict_itself():
    sample = study.read(study.HERE / "transfer" / "inputs.json")["cases"]["AMAT"]
    q = v.Request(snapshot=sample, strategy="v24")
    ev, old, base, history = v.context(q.snapshot.quarters, q.snapshot.quarters[-1].published, None)
    rows, _, _ = econ.training_set(q, ev.published, ev, history)
    assert rows[0].beta == D(".5")
    noisy = [(rows[0], D(1), D(-1))]
    assert econ.estimate(noisy, q.snapshot.issuer, "unassigned", rows[0].season.target.filed)[0] == D(".5")
    assert econ.estimate(noisy, q.snapshot.issuer, "unassigned")[0] == 0


def test_no_zero_confidence_flat_and_no_free_followup():
    zero = predict(budget=0)
    assert zero["verdict"] == "defer" and zero["interval"] is None and zero["point_verdict"] is None
    assert v.resolve(zero, v.Snapshot.model_validate(ACTUAL))["verdict_hit"] is None
    sparse = BOOK | dict(quarters=BOOK["quarters"][-4:])
    result = predict(book=sparse)
    assert result["verdict"] == "defer" and result["queries"] == 1
    assert result["interval"] is None and result["stop_code"] == "history"
    costly = predict(pool=POOL, cost_eps="200")
    assert costly["queries"] == 1 and costly["stop_code"] == "cost" and costly["total_cost_eps"] == "200"
    wide = predict(pool=POOL, material_eps=100)
    assert wide["verdict"] == "within" and wide["stop_code"] == "stable"
    assert predict(pool=POOL)["verdict"] == "defer"


def test_consensus_sensitivity_annual_shares_and_excel(tmp_path):
    req = v.Request(strategy="v24", snapshot=BOOK, period_end=PERIOD, sensitivity=VAL, pool=POOL)
    p = v.preview(reference(), req)
    assert p["target_kind"] == "consensus" and p["eps_gap"]["consensus"]["mid"] == "4.60"
    delta = D(p["eps_gap"]["vs_mid"]) * D(p["revised_inputs"]["diluted_shares"]) / D(VAL["annual_shares"])
    price = p["sensitivity"]["scenarios"]["point"]
    assert abs(D(price["annual_eps"]) - 18 - delta) < D("1e-8")
    assert abs(D(price["values"][0]["delta"]) - 15 * delta) < D("1e-8")
    assert set(p["sensitivity"]["scenarios"]) == {"low", "point", "high"}
    assert D(p["thresholds"]["margin_to_consensus"]) == D(p["flip"]["gross_margin"])
    db = Store(tmp_path / "book.db")
    report = db.revision(create(db), 1)
    book = load_workbook(BytesIO(workbook(report, [], [dict(id="F", forecast=p, recorded_at="now")])))
    assert book["V24 步驟"].max_row == 3 and book["V24 費用與區間"]["A2"].value == "ADBE"
    assert book["V24 估值敏感度"].max_row == 7 and book["V24 估值敏感度"]["N2"].data_type == "s"
    unmatched = v.preview(reference("TWD"), req)
    assert unmatched["sensitivity"]["status"] == "no_consensus" and unmatched["eps_gap"] is None
    assert (
        v.preview(reference(), req.model_copy(update={"sensitivity": None}))["sensitivity"]["status"]
        == "no_assumptions"
    )
    busted = req.sensitivity.model_copy(update={"annual_eps": D(".01")})
    negative = v.preview(reference(), req.model_copy(update={"sensitivity": busted}))
    assert negative["sensitivity"]["scenarios"]["point"]["values"] == []
    stale = v.Request(
        strategy="v24", snapshot=BOOK, period_end=PERIOD, sensitivity=VAL | {"fiscal_year_end": "2024-12-31"}
    )
    with pytest.raises(EarningsError):
        v.preview(reference(), stale)


@pytest.mark.parametrize(
    "options",
    [
        dict(strategy="v22", pool=POOL),
        dict(strategy="v23", period_end=PERIOD, sensitivity=VAL),
        dict(strategy="v24", sensitivity=VAL),
        dict(strategy="v24", budget=5),
        dict(strategy="v24", period_end=PERIOD, sensitivity=VAL | dict(multiples=[1, 1])),
        dict(strategy="v24", period_end=PERIOD, sensitivity=VAL | dict(annual_shares=0)),
        dict(strategy="v24", pool=dict(industry="a", peers=[dict(industry="a", snapshot=BOOK)])),
        dict(strategy="v24", pool=dict(industry="a", peers=[POOL.peers[0]] * 2)),
    ],
)
def test_invalid_inputs(options):
    with pytest.raises(ValidationError):
        v.Request(snapshot=BOOK, **options)


def test_share_review_is_distinct_from_locked_scores():
    sample = study.read(study.HERE / "transfer" / "inputs.json")["cases"]["NOW"]
    req = v.Request(strategy="v24", snapshot=sample, pool=study.pool_for("NOW"))
    cutoff = req.snapshot.quarters[-1].published
    raw = v.predict(req, cutoff)
    assert raw["verdict"] == "above"
    shown = v.preview(
        dict(target="NOW", as_of=cutoff.isoformat(), forecast_translation={"baselines": []}), req
    )
    assert shown["share_basis"]["review"] and shown["verdict"] == "defer"
    assert shown["sensitivity"]["status"] == "share_review" and "flip" not in shown
    assert raw["rows"] == shown["rows"]


def test_api_settlement_mcp_and_cache(tmp_path, monkeypatch):
    db = Store(tmp_path / "v24.db")
    rid = create(db)
    before = db.revision(rid, 1)
    path = f"/reports/{rid}/revisions/1/forecast-translation/active"
    payload = dict(snapshot=BOOK, strategy="v24", pool=POOL.model_dump(mode="json"), card_id="F1")
    with TestClient(create_app(db, Fixture())) as api:
        preview = api.post(path + "/preview", json=payload).json()
        record = api.post(path + "/register", json=payload).json()
        assert preview["fingerprint"] == record["id"] and preview["original"]["id"] == "F1"
        url = path + "/" + record["id"] + "/resolve"
        actual = api.post(url, json=ACTUAL).json()
        assert actual["verdict_hit"] is None and actual["inside_interval"] is True
        assert actual == api.post(url, json=ACTUAL).json()
        saved = api.get(path.removesuffix("/active") + ".xlsx")
        assert load_workbook(BytesIO(saved.content))["V24 費用與區間"]["L2"].value is True
    assert before == db.revision(rid, 1)
    server = create_server(db, Fixture())

    async def ask():
        _, r = await server.call_tool("forecast_active", dict(report_id=rid, revision=1, inputs=payload))
        return r

    assert asyncio.run(ask())["fingerprint"] == preview["fingerprint"]
    monkeypatch.setenv("RESEARCH_FORECAST_STRATEGY", "v24")
    monkeypatch.setenv("RESEARCH_V22_SEC_DIR", str(tmp_path))
    (tmp_path / "ADBE.json").write_text(json.dumps(BOOK | dict(captured_at=ASOF.isoformat())))
    latest = create(db)
    report = db.revision(latest, 1)
    assert latest == create(db) and latest != rid and "V24 財報查證" in report["markdown"]
    assert report["hypotheses"] == before["hypotheses"]
    monkeypatch.setenv("RESEARCH_V24_BUDGET", "0")
    assert db.revision(create(db), 1)["v24"]["queries"] == 0
    monkeypatch.setenv("RESEARCH_V24_POOL_DIR", str(tmp_path / "absent"))
    assert "rows" not in db.revision(create(db), 1)["v24"]


def test_local_pool_build_and_auto_config(tmp_path, monkeypatch):
    from research_app.peer_pool import build

    groups = {"software": ["ADBE", "CRM"], "hardware": ["AAPL"]}
    snapshots = tmp_path / "snapshots"
    out = tmp_path / "pool"
    out.mkdir()
    snapshots.mkdir()
    for ticker in ("ADBE", "CRM", "AAPL"):
        row = deepcopy(study.PRIOR[ticker])
        row["captured_at"] = ASOF.isoformat()
        row["quarters"] = [
            q for q in row["quarters"] if q["filed"] < ASOF.date().isoformat() or ticker == "ADBE"
        ]
        (snapshots / f"{ticker}.json").write_text(json.dumps(row))
    pool = build("ADBE", groups, snapshots)
    assert {p.snapshot.issuer for p in pool.peers} == {"CRM", "AAPL"}
    (out / "ADBE.json").write_text(pool.model_dump_json())
    monkeypatch.setenv("RESEARCH_FORECAST_STRATEGY", "v24")
    monkeypatch.setenv("RESEARCH_V22_SEC_DIR", str(snapshots))
    monkeypatch.setenv("RESEARCH_V24_POOL_DIR", str(out))
    result = v.configured("ADBE", ASOF)
    assert result["version"] == 24 and len(result["elasticity"]["peers"]) == 2
    with pytest.raises(ValueError):
        build("ADBE", groups | {"duplicate": ["CRM"]}, snapshots)
