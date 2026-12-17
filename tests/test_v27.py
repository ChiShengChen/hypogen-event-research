"""Paid-field boundaries, matched replay, routing stability, live reporting and settlement."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pydantic import ValidationError

from research.industry.forecast.v27 import followup, influence, lock, stability, study
from research_app import active_forecast as active
from research_app import adaptive_forecast as policy
from research_app import adaptive_routing as route
from research_app import economic_forecast as econ
from research_app import sequential_forecast as seq
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.enrichment import digest
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

old = lock.old
BOOK = old.PRIOR["ADBE"]
REQ, ASOF, CONTEXT = lock.request(BOOK)
ACTUAL = old.read(old.OLD / "2026-Q2" / "outcomes.json")["ADBE"]
UPDATED = BOOK | {"quarters": BOOK["quarters"] + [ACTUAL]}
TRANSFER = old.read(old.HERE / "transfer" / "inputs.json")["cases"]


def run(raw=BOOK, **kwargs):
    return active.predict(active.Request(strategy="v27", snapshot=raw, **kwargs), ASOF)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"strategy": "v24", "followup": "stable"},
        {"strategy": "v27", "budget": True},
        {"strategy": "v27", "followup": "other"},
        {"strategy": "v27", "budget": 5},
        {"strategy": "v27", "cost_eps": -1},
    ],
)
def test_validation(kwargs):
    with pytest.raises(ValidationError):
        active.Request(snapshot=BOOK, **kwargs)


def test_default_unchanged_and_time_filter():
    assert active.Request(snapshot=BOOK).strategy == "v22" and REQ.budget == 2
    assert run(UPDATED) == run()
    peer = deepcopy(old.PRIOR["CRM"])

    def forecast(peer):
        return run(pool={"industry": "A", "peers": [{"industry": "A", "snapshot": peer}]})

    expected = forecast(peer)
    peer["quarters"].append(old.read(old.OLD / "2026-Q2" / "outcomes.json")["CRM"])
    assert expected == forecast(peer)
    with pytest.raises(EarningsError):
        run(purpose="live")


@pytest.mark.parametrize("followup", ["expected", "stable"])
def test_never_observe_unpaid_event(monkeypatch, followup):
    event = CONTEXT[0]
    seen = []
    signal = seq.signal

    def read(q, old, k):
        if q.accession == event.accession:
            seen.append(k)
        return signal(q, old, k)

    monkeypatch.setattr(seq, "signal", read)
    zero = run(budget=0, followup=followup)
    assert seen == [] and not zero["queries"] and zero["verdict"] == "defer" and zero["routing"] is None
    p = run(budget=1, followup=followup)
    assert seen == ["revenue"] and list(p["routing"]["nodes"]) == seen
    changed = deepcopy(BOOK)
    changed["quarters"][-1].update(gross="5700000000", pretax="8", income_tax="1")
    assert run(changed, budget=1, followup=followup) == p
    assert seen == ["revenue", "revenue"]
    high = run(pool=REQ.pool, cost_eps="100", followup=followup)
    assert high["queries"] == 1 and high["total_cost_eps"] == "100" and high["stop_code"] == "cost"
    assert run(pool=REQ.pool, material_eps=100, followup=followup)["stop_code"] == "stable"


def test_strict_prior_and_continuous_weights():
    event, prev, base, history = CONTEXT
    rows, fit, beta = econ.training_set(REQ, ASOF, event, history)
    past = route.Replay(rows, "ADBE", fit["industry"], event.filed)
    with pytest.raises(ValueError):
        route.Replay(rows, "ADBE", fit["industry"], rows[-1].season.target.filed)
    for s, profile in zip(past.rows, past.profiles):
        assert all(past.rows[i].season.target.filed < s.event.filed for i in profile.local)
    assert not past.profiles[0].local
    x = seq.signal(event, prev, "revenue")[0]
    p = past.predict(base, prev.revenue, {"revenue": x}, beta)
    assert abs(sum(p["weights"].values()) - 1) < D("1e-15")
    assert p["candidates"]["elasticity"] == econ.model(base, {"revenue": x}, beta)
    assert p["support"] == len(past.current.local)


def test_robust_ratio_and_conditional_support():
    s = econ.training_set(REQ, ASOF, CONTEXT[0], CONTEXT[-1])[0][0]
    s.season.scales.update(revenue=D(".00001"), gross_margin=D(".01"), opex=D(".005"))
    row = route.Observation.from_sample(s)
    assert "revenue" not in row.ratios and all(0 < x <= 2 for x in row.ratios.values())
    row.continued.update(revenue=False, gross_margin=True)
    assert not row.eligible("gross_margin")
    assert route.estimate("gross_margin", [row] * 4, [])["probability"] is None
    row.continued.update(revenue=True)
    row.ratios["revenue"] = D(2)
    est = route.estimate("revenue", [row] * 4, [])
    assert est["probability"] == D(5) / 6 and est["multiplier"] == D("1.5")
    assert route.estimate("revenue", [], [])["probability"] is None


def test_regime_flags_are_diagnostics_not_causal_labels():
    def obs(x, issuer="own", lag=100):
        return SimpleNamespace(
            sample=SimpleNamespace(
                issuer=issuer,
                scales={"revenue": D(x)},
                season=SimpleNamespace(target=SimpleNamespace(filed=ASOF.date() - timedelta(days=lag))),
            )
        )

    own = [obs("0") for _ in range(3)] + [obs(".25"), obs(".3")]
    others = [obs(x, str(i), days) for i in range(3) for x, days in [("0", 600), (".2", 200)]]
    _, _, flags, n = route.regime("revenue", own, others, ASOF.date())
    assert n == 3 and flags == ["issuer_shift", "industry_shift"]
    profile = route.Profile([], "A", "B", ASOF.date())
    profile.regimes["revenue"] = (D(".3"), D(".1"), [], 0)
    for value in (D(2), D("-.4"), D(0)):
        x, nodes = profile.transform({"revenue": value}, True)
        assert nodes["revenue"]["check"] and abs(x["revenue"]) <= abs(value)
        assert value * x["revenue"] >= 0


def test_controls_shrink_historical_weight_and_guard_does_not_ignore_a_company():
    profile = SimpleNamespace(local=[])
    normal = route.weights([], profile, False)[0]
    assert normal == route.PRIOR and route.weights([], profile, True)[0]["history"] < normal["history"]
    rows = [("A", "other", D(1), D(".04"), True)] * 3 + [("B", "other", D(1), D("-.01"), True)] * 3
    levels = {k: [D(0), D(0), 0] for k in econ.LEVELS}
    levels["other"] = [D(6), D(".09"), 6]
    low, trace = policy.lower_gain(levels, rows, 6, D(1), D(".01"))
    assert low < 0 and trace["deletions"] == 2 and trace["unit"] == "company"
    assert policy.lower_gain(levels, rows, 5, D(1), D(".01")) is None


def test_failed_tax_probe_costs_one_and_preserves_estimate():
    req, cutoff, _ = lock.request(TRANSFER["SNPS"])
    result = active.predict(req, cutoff)
    assert result["queries"] == 2 and result["applied"] == ["revenue"]
    assert result["observed"]["tax_rate"]["failure"]
    assert result["steps"][0]["after"] == result["steps"][1]["after"]
    assert result["steps"][0]["routing"] == result["routing"]
    changed = active.predict(req.model_copy(update={"followup": "stable"}), cutoff)
    assert not changed["tax_anchor"] and "tax_rate" not in changed["observed"]


def test_score_only_identifiable_nodes():
    nodes = {k: {"direction": 1, "probability": "0.7"} for k in ("revenue", "gross_margin")}
    f = {"routing": {"nodes": nodes}}
    residuals = {k: {"vs_baseline": "1"} for k in nodes}
    assert policy.resolve_nodes(f, residuals)["gross_margin"]["brier"] == "0.09"
    residuals["revenue"]["vs_baseline"] = "-1"
    r = policy.resolve_nodes(f, residuals)
    assert r["gross_margin"]["brier"] is None and r["revenue"]["brier"] == "0.49"
    assert "opex" not in r


def test_share_review_and_sparse_history():
    req, cutoff, _ = lock.request(TRANSFER["NOW"])
    p = active.preview(
        {"target": "NOW", "as_of": cutoff.isoformat(), "forecast_translation": {"baselines": []}}, req
    )
    assert p["verdict"] == "defer" and p["sensitivity"]["status"] == "share_review"
    assert not p["thresholds"] and "flip" not in p
    sparse = run(BOOK | {"quarters": BOOK["quarters"][-4:]})
    assert sparse["stop_code"] == "history" and sparse["routing"]["support"] == 0
    assert sparse["interval"] is None and sparse["routing"]["nodes"]["revenue"]["probability"] is None


def create(db):
    return db.create(Event(event_text="ADBE 訂閱收入與折扣", research_target="ADBE", as_of=ASOF), Fixture())[
        "report_id"
    ]


def test_automatic_mode_and_hypothesis_isolation(tmp_path, monkeypatch):
    db = Store(tmp_path / "auto.db")
    original = db.revision(create(db), 1)
    monkeypatch.setenv("RESEARCH_V22_SEC_DIR", str(tmp_path))
    monkeypatch.setenv("RESEARCH_FORECAST_STRATEGY", "v27")
    monkeypatch.setenv("RESEARCH_V27_FOLLOWUP", "stable")
    monkeypatch.setenv("RESEARCH_V27_BUDGET", "1")
    old.save(tmp_path / "ADBE.json", BOOK | {"captured_at": ASOF.isoformat()})
    report = db.revision(create(db), 1)
    assert report["hypotheses"] == original["hypotheses"]
    assert report["v27"]["followup"] == "stable" and report["v27"]["queries"] == 1
    assert "V27 財報查證" in report["markdown"] and "模型權重" in report["markdown"]
    monkeypatch.setenv("RESEARCH_V27_FOLLOWUP", "bad")
    assert "rows" not in active.configured("ADBE", ASOF)


def test_rest_mcp_excel_and_immutable_chain(tmp_path):
    db = Store(tmp_path / "test.db")
    rid = create(db)
    before = db.revision(rid, 1)
    url = f"/reports/{rid}/revisions/1/forecast-translation/active"
    payload = {
        "strategy": "v27",
        "followup": "stable",
        "snapshot": BOOK,
        "pool": REQ.pool.model_dump(mode="json"),
        "card_id": "F1",
    }
    with TestClient(create_app(db, Fixture())) as api:
        p = api.post(url + "/preview", json=payload).json()
        assert p["routing"]["nodes"]["revenue"]["probability"] and p["original"]["id"] == "F1"
        assert p["queries"] == 2 and p["steps"][1]["ranking"][0]["deletions"] > 1
        record = api.post(url + "/register", json=payload).json()
        assert record["id"] == p["fingerprint"]
        link = url + "/" + record["id"] + "/resolve"
        actual = api.post(link, json=UPDATED).json()
        assert actual["continuation"]["revenue"]["brier"] is not None
        assert actual == api.post(link, json=UPDATED).json()
        xlsx = api.get(url.removesuffix("/active") + ".xlsx")
        book = load_workbook(BytesIO(xlsx.content))
        assert book["V27 步驟"].max_row == 3 and book["V27 模型權重"]["S2"].value is not None
        assert book["V27 模型權重"]["T2"].value == "穩健" and "V27 費用與區間" in book.sheetnames
    assert before == db.revision(rid, 1)
    server = create_server(db, Fixture())

    async def preview():
        _, r = await server.call_tool("forecast_active", {"report_id": rid, "revision": 1, "inputs": payload})
        return r

    assert asyncio.run(preview())["fingerprint"] == p["fingerprint"]


def test_locked_artifacts_and_episode_reproduction():
    archive = old.read(lock.LOCK)
    rows = lock.checked(archive)
    assert len(rows) == 97 and sum(not r["review"] for r in rows.values()) == 94
    frozen = rows["2026-Q2/ADBE"]
    assert digest(active.predict(REQ, ASOF)) == frozen["trace"]
    assert all(
        r["order"]["v24"] == r["order"]["shift_at_v24"] and r["order"]["v27"] == r["order"]["v24_at_v27"]
        for r in rows.values()
    )
    result = old.read(study.RESULTS)
    stress = old.read(stability.FILE)
    assert result["lock"] == archive["fingerprint"] == stress["lock"]
    assert stress["summary"] == stability.summarize(stress["cases"], rows)
    single = old.read(stability.SINGLE)
    assert stress["trials"] == single["trials"] == 598
    assert single["lock"] == stress["lock"]
    for key, tests in stress["cases"].items():
        assert single["cases"][key].keys() == tests.keys()
    assert single["summary"] == stability.summarize(single["cases"], rows, ("v24_one", "v27_one"))
    assert influence.build() == old.read(influence.FILE)
    exploratory = old.read(followup.DEST)
    assert exploratory["primary"] == archive["fingerprint"] and exploratory["exploratory"]
    assert (
        digest(active.predict(REQ.model_copy(update={"followup": "stable"}), ASOF))
        == exploratory["cases"]["2026-Q2/ADBE"]["trace"]
    )
    frozen["eps"]["v27"] = "0"
    with pytest.raises(ValueError):
        lock.checked(archive)
