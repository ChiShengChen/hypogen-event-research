"""Hypothesis 2.0 P0. An unanswered mechanism is never a financial observation."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.hypogen2.cases import cases
from research.industry.forecast.v25 import study
from research.industry.forecast.v27 import lock
from research_app import causal_graph, causal_model, causal_session, risk_budget
from research_app import hypothesis_route as h
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store


def draft_report(card):
    return {"forecast_translation": {"cards": [card]}}


def record(p, *observations):
    frozen = causal_model.evaluate(p)
    current = causal_model.evaluate(p, observations)
    events = [
        {"version": i, "finding": f.model_dump(mode="json")}
        for i, f in enumerate(observations)
    ]
    return {
        "id": "a" * 64,
        "version": len(events),
        "events": events,
        "plan": p.model_dump(mode="json"),
        "current": current,
        "frozen": frozen,
        "score": None,
        "actual": None,
        "score_at_resolution": None,
    }


def plan(p, *observations, **kwargs):
    entry = record(p, *observations)
    req = h.Route(key=entry["id"], version=entry["version"], **kwargs)
    return h.registered(study.GPU, entry, req)


@pytest.mark.parametrize(
    "invalid",
    [
        {},
        {"key": "a" * 64},
        {"card_id": "F1", "key": "a" * 64, "version": 0},
        {"card_id": "F1", "max_cost_eps": 1},
        {"card_id": "F1", "version": 0},
        {"card_id": "F1", "budget": True},
        {"card_id": "F1", "budget": 25},
        {"card_id": "F1", "budget": -1},
        {"card_id": "F1", "graph": {}},
        {"key": "b" * 64, "version": 1, "max_cost_eps": "-0.01"},
    ],
)
def test_invalid_inputs(invalid):
    with pytest.raises(ValidationError):
        h.Route(**invalid)


def test_original_observable_survives_an_inappropriate_keyword_template():
    card = next(row["card"] for row in cases() if row["id"] == "D06")
    before = deepcopy(card)
    report = draft_report(card)
    out = h.draft(report, card["id"], 1)
    assert out["graph_source"] == "original" and out["next"]["node_id"] == "observable"
    assert "iOS" in out["next"]["question"] and "庫存" not in out["next"]["question"]
    assert out["next"]["gain_brier"] is out["spent_eps"] is None
    assert out["candidates"][1]["role"] == "alternative"
    assert out["draft"]["graph"]["nodes"][0]["check"] == card["public_check"]
    assert h.draft(report, card["id"], 0)["next"] is None
    assert card == before
    with pytest.raises(EarningsError):
        h.draft(report, "Q-unknown", 1)


def test_matching_model_graph_precedes_public_hint_and_does_not_cross_revisions():
    card = {**study.GPU, "public_check": "另一條原題觀察"}
    report = draft_report(card)
    saved = {**causal_graph.generate(report, card), "method": "model"}
    report["v25"] = {"items": [saved]}
    assert h.draft(report, card["id"], 1)["graph_source"] == "model"
    card["question"] += "補充"
    assert h.draft(report, card["id"], 1)["graph_source"] == "original"
    del card["public_check"]
    assert h.draft(report, card["id"], 1)["graph_source"] == "local"


def test_joint_brier_matches_bayes_risk_and_eps_does_not_decide():
    p = study.gpu()
    r = plan(p)
    assert r["states"]["both"] == pytest.approx(0.052416)
    assert r["next"]["node_id"] == "net"
    assert causal_model.evaluate(p)["next_check"] == "price"

    def risk(w):
        return 1 - sum(x * x for x in w.values())

    for item in r["candidates"]:
        branches = item["outcomes"]
        assert sum(v["probability"] for v in branches.values()) == pytest.approx(1)
        assert branches["unknown"]["states"] == r["states"]
        after = sum(v["probability"] * risk(v["states"]) for v in branches.values())
        assert risk(r["states"]) - after == pytest.approx(item["gain_brier"], abs=1e-10)
    p.assumptions["net"].availability = 0.01
    assert plan(p)["next"]["node_id"] == "rival"
    for a in p.assumptions.values():
        a.reliability = 0.5
    assert plan(p)["action"] == "stop"


def test_cost_unknown_failure_and_capacity_are_enforced():
    p = study.gpu()
    for a in p.assumptions.values():
        a.cost_eps = Decimal("0.1")
    unknown = causal_model.Finding(
        node_id="net",
        source="未揭露",
        quote="未提供本數字",
        note="無法判讀",
        judgment="unknown",
        **study.SIM,
    )
    r = plan(p, unknown, budget=2, max_cost_eps="0.20")
    assert r["used"] == 1 and r["spent_eps"] == "0.1" and r["remaining"] == 1
    assert r["next"]["node_id"] != "net"
    assert r["states"] == plan(p)["states"]
    assert plan(p, unknown, budget=1)["next"] is None
    assert plan(p, unknown, max_cost_eps="0.19999999")["next"] is None
    assert plan(p, max_cost_eps="0")["action"] == "stop"


def test_discounting_order_and_mismatched_card():
    p = study.gpu()
    a = study.observation(p, "fit", 81)
    b = study.observation(p, "migration", 2)
    x, y = plan(p, a, b, budget=3), plan(p, b, a, budget=3)
    for field in ("states", "next", "spent_eps", "action"):
        assert x[field] == y[field]
    d = plan(p, b.model_copy(update={"credibility": 0.0}))
    assert d["states"] == plan(p)["states"] and d["used"] == 1
    with pytest.raises(EarningsError):
        h.registered(
            dict(study.GPU, question="changed"),
            record(p),
            h.Route(key="a" * 64, version=0),
        )


def test_ledger_end_to_end_with_revision_check_and_immutable_settlement(tmp_path):
    db = Store(tmp_path / "route.db")
    rid = db.create(
        Event(
            event_text="自研晶片", research_target="GPU", as_of="2024-09-30T12:00:00Z"
        ),
        Fixture(),
    )["report_id"]
    report = db.revision(rid, 1)
    card = causal_graph.cards(report)[0]
    p = study.gpu().model_copy(
        update={"card_id": card["id"], "original_sha256": causal_graph.digest(card)}
    )
    root = f"/reports/{rid}/revisions/1/forecast-translation/causal"
    with TestClient(create_app(db, Fixture())) as api:
        path = root + "/route"
        draft = api.post(path, json={"card_id": card["id"]}).json()
        assert draft["action"] == "ask"
        assert not causal_session.records(db, rid, 1)
        saved = api.post(root + "/register", json=p.model_dump(mode="json")).json()
        key = saved["id"]
        req = {"key": key, "version": 0}
        first = api.post(path, json=req).json()

        async def call():
            _, result = await create_server(db, Fixture()).call_tool(
                "forecast_causal_route",
                {"report_id": rid, "revision": 1, "inputs": req},
            )
            return result

        assert asyncio.run(call()) == first
        assert first["next"]["node_id"] == "net"
        url = root + "/" + key + "/update"
        finding = study.observation(p, "net", 1200).model_dump(mode="json")
        assert api.post(url, json={"version": 0, "finding": finding}).is_success
        assert api.post(path, json=req).status_code == 409
        r = api.post(path, json=dict(req, version=1)).json()
        assert r["next"]["node_id"] != "net" and r["states"] != first["states"]
        actual = dict(
            **study.SIM,
            eps="0.92",
            quote="EPS 0.92",
            key=saved["plan"]["baseline"]["key"],
            source="模擬",
        )
        assert api.post(url, json={"version": 1, "actual": actual}).is_success
        before = api.post(path, json=dict(req, version=2)).json()
        assert before["next"] is None and before["states"] == r["states"]
        later = study.observation(p, "migration", 2).model_dump(mode="json")
        assert api.post(url, json={"version": 2, "finding": later}).is_success
        settled = api.post(path, json=dict(req, version=3)).json()
        assert settled["audit"]["at_resolution"]["status"] == "eps_hit_unverified"
        assert settled["audit"]["status"] == "eps_hit_refuted"
    assert db.revision(rid, 1) == report


def test_batch_preserves_default_and_does_not_forge_observations(tmp_path):
    req, at, _ = lock.request(lock.old.PRIOR["ADBE"])
    db = Store(tmp_path / "batch.db")
    rid = db.create(
        Event(event_text="訂閱收入", research_target="ADBE", as_of=at), Fixture()
    )["report_id"]
    report = db.revision(rid, 1)
    card = causal_graph.cards(report)[0]
    b = risk_budget.Batch(
        snapshots=[req.snapshot],
        pool=req.pool,
        policy="think_or_ask",
        acquisition_guard="multistep",
        additional_budget=2,
    )
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    body = b.model_dump(mode="json")
    with TestClient(create_app(db, Fixture())) as api:
        assert api.post(path, json=body).json() == risk_budget.run(b, at)
        query = dict(body, hypothesis_card_id=card["id"])
        r = api.post(path, json=query).json()
        assert r.pop("hypothesis")["reserved"] == 1
        assert r == risk_budget.run(b.model_copy(update={"additional_budget": 1}), at)
        assert (
            api.post(
                path, json=dict(query, cutoff=(at - timedelta(days=1)).isoformat())
            ).status_code
            == 422
        )
        zero = api.post(path, json=dict(query, additional_budget=0)).json()
        assert zero["hypothesis"]["reserved"] == 0 and zero["queries"] == 1
    with pytest.raises(EarningsError):
        h.allocate(dict(report, target="OTHER"), h.Allocation(**query))


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("本季合併毛利率較去年同期上升嗎？", "gross_margin"),
        ("當季合併營業費用年減嗎？", "opex"),
        ("本季全公司有效稅率較上年同期下降？", "tax_rate"),
        ("Did consolidated operating expenses rise YoY this quarter?", "opex"),
        ("下季合併毛利率年增？", None),
        ("本季合併營業費用率年增？", None),
        ("本季分部毛利率年增？", None),
        ("本季合併淨價年增？", None),
        ("本季合併毛利率和營業費用年增？", None),
        ("本季合併毛利率季增？", None),
    ],
)
def test_explicit_consolidated_annual_comparison_only(question, expected):
    assert h.financial_focus(question) == expected


def test_focus_disables_unrelated_two_step_bids_and_prevents_unpaid_reads(monkeypatch):
    req, at, _ = lock.request(lock.old.PRIOR["ADBE"])
    original = risk_budget.attempt
    charged = []

    def guarded(reader, driver, prior=None):
        assert driver == "opex" and prior is None
        charged.append(driver)
        return original(reader, driver, prior)

    monkeypatch.setattr(risk_budget, "attempt", guarded)
    batch = risk_budget.Batch(
        snapshots=[req.snapshot],
        pool=req.pool,
        policy="think_or_ask",
        acquisition_guard="multistep",
        additional_budget=2,
    )
    result = risk_budget.run(batch, at, focus=("ADBE", "opex"))
    assert result["allocated"] == len(charged) <= 1
    assert result["planned_first"] == 0
    assert not any(s["next_candidates"] for s in result["steps"])
    with pytest.raises(EarningsError):
        risk_budget.run(batch, at, focus=("ADBE", "revenue"))


def test_ballots_are_mirrored_and_no_gain_over_reusing_source():
    from research.hypogen2 import compare

    a, b, key = compare.ballots()
    assert len(a) == len(b) == 30 and key.count("A") == 15
    assert all(i["A"] == j["B"] and i["B"] == j["A"] for i, j in zip(a, b, strict=True))
    assert all(row["copy_matches"] for row in compare.decode())
