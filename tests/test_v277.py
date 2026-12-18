"""Budget isolation, tail weighting, expected random losses and public product entry points."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D
from itertools import combinations
from statistics import mean

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v27.budget import data, freeze, score
from research.industry.forecast.v27.holdout import experiment
from research.industry.forecast.v27.lock import active, digest, old
from research_app import risk_budget as rb
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

ASOF = data.cutoff("temporal")
INPUTS = list(data.load("temporal").values())[:6]
POOL = experiment.pool()


def batch(count=2, **kwargs):
    return rb.Batch(**({"snapshots": INPUTS, "additional_budget": count} | kwargs))


def cards():
    return {
        k: dict(cik=str(i), risk_eps=str(risk), candidates=[dict(gain_eps=str(gain), driver="opex")])
        for i, (k, risk, gain) in enumerate(
            [("A", 2, 7), ("B", 3, 6), ("C", 5, 5), ("D", 10, -1), ("E", 9, 1)]
        )
    }


@pytest.mark.parametrize(
    "options",
    [
        {"additional_budget": -1},
        {"additional_budget": True},
        {"additional_budget": 7},
        {"seed": -1},
        {"policy": "unsupported"},
        {"snapshots": []},
        {"snapshots": [INPUTS[0], INPUTS[0]]},
        {"snapshots": [INPUTS[0], INPUTS[0] | dict(issuer="OTHER")]},
        {"pool": dict(industry="x", peers=[dict(industry="y", snapshot=INPUTS[1])])},
    ],
)
def test_batch_validation(options):
    with pytest.raises(ValidationError):
        batch(**options)


def test_fractional_tail_and_previous_forecast_limit():
    # The worst fifth contains 0.5 units at 12 plus 1.5 units at 4.
    assert rb.tail_mean([(D(2), D("7.5")), (D(12), D(".5")), (D(4), D(2))]) == 6
    assert rb.tail_mean([(D(1), D(3)), (D(2), D(1))]) == 2
    with pytest.raises(ValueError):
        rb.tail_mean([])
    with pytest.raises(EarningsError):
        rb.run(batch(cutoff=ASOF + timedelta(seconds=1)), ASOF)


def test_policy_overlap_no_double_spending_and_ties():
    c = cards()
    assert rb.allocate(c, 3, "reserve") == {"D": "risk", "A": "gain", "B": "gain"}
    assert list(rb.allocate(c, 3, "gain")) == ["A", "B", "C"]
    assert list(rb.allocate(c, 3, "risk")) == ["D", "E", "C"]
    assert rb.allocate(c, 4, "reserve") == {"D": "risk", "E": "risk", "A": "gain", "B": "gain"}
    c["A"]["risk_eps"] = "20"
    assert rb.allocate(c, 3, "reserve") == {"A": "risk", "B": "gain", "C": "gain"}
    c["C"]["candidates"] = []
    assert len(rb.allocate(c, 5, "gain")) == 4
    c["B"]["candidates"][0]["gain_eps"] = "7"
    alt = dict(reversed(c.items()))
    assert list(rb.allocate(alt, 1, "gain")) == ["A"]
    assert rb.allocate(c, 3, "random", 71) == rb.allocate(alt, 3, "random", 71)
    assert all(not rb.allocate(c, 0, mode) for mode in ("gain", "reserve", "random", "risk"))


@pytest.mark.parametrize("policy", ["gain", "reserve", "random", "risk"])
def test_query_once_per_issuer_and_no_second_before_all_first(monkeypatch, policy):
    signals = []
    call = rb.seq.signal
    events = {r["quarters"][-1]["accession"]: r["issuer"] for r in INPUTS}

    def spy(event, previous, driver):
        if event.accession in events:
            signals.append((events[event.accession], driver))
        return call(event, previous, driver)

    monkeypatch.setattr(rb.seq, "signal", spy)
    result = rb.run(batch(3, policy=policy), ASOF)
    assert result["queries"] == len(signals) == 9
    assert {k for k, d in signals[:6] if d == "revenue"} == set(result["cases"])
    assert len(set(signals)) == 9
    assert {k for k, d in signals[6:] if d != "revenue"} == set(result["selection"])
    for issuer, card in result["cases"].items():
        if issuer in result["selection"]:
            follow = card["followup"]
            assert card["candidates"][0]["driver"] == follow["driver"]
            assert abs(D(card["eps"]) - (D(follow["full_eps"]) + D(card["anchor_eps"])) / 2) <= D(".00000001")
        else:
            assert card["followup"] is None and card["eps"] == card["anchor_eps"]


def test_unpaid_and_future_values_do_not_affect_allocation():
    original = rb.run(batch(2), ASOF)
    corrupted = deepcopy(INPUTS)
    for raw in corrupted:
        q = raw["quarters"][-1]
        # Keep accounting valid while changing every candidate driver.
        q.update(gross="1", operating_income="-5000000", pretax="100", income_tax="61")
        later = (active.date.fromisoformat(q["end"]) + timedelta(days=90)).isoformat()
        raw["quarters"].append(q | dict(end=later, filed=later, fp="Q3", accession="0000000000-26-123456"))
    new = rb.run(batch(2, snapshots=list(reversed(corrupted))), ASOF)
    assert original["fingerprint"] == new["fingerprint"] and original["selection"] == new["selection"]
    for k, card in original["cases"].items():
        if k not in original["selection"]:
            assert card == new["cases"][k]


def test_failed_observation_keeps_charge_and_does_not_fall_through(monkeypatch):
    call = rb.seq.signal
    events = {r["quarters"][-1]["accession"] for r in INPUTS}
    reads = []

    def fail(event, prev, key):
        if event.accession in events and key != "revenue":
            reads.append(key)
            return None, {}
        return call(event, prev, key)

    monkeypatch.setattr(rb.seq, "signal", fail)
    result = rb.run(batch(), ASOF)
    assert result["queries"] == 8 and result["failed"] == 2 and len(reads) == 2
    assert all(c["anchor_eps"] == c["eps"] for c in result["cases"].values())


def test_unknown_history_does_not_spend_extra():
    raw = INPUTS[0]
    req = active.Request(snapshot=raw, strategy="v27")
    a, p, b, _ = active.context(req.snapshot.quarters, ASOF, None)
    limited = raw | dict(quarters=[q.model_dump(mode="json") for q in (p, b, a)])
    result = rb.run(batch(1, snapshots=[limited]), ASOF)
    assert result["queries"] == 1 and result["unused"] == 1
    assert not result["cases"][raw["issuer"]]["candidates"]


def test_random_reference_matches_every_subset_and_budgets_with_missing_labels():
    c = cards()
    c["E"]["candidates"] = []
    errors = {"A": (D(9), D(2)), "B": (D(3), D(8)), "C": (D(1), D(1)), "E": (D(4), D(4))}
    eligible = {"A", "B", "C", "D"}  # D has no target and can still be selected.
    forecasts = {k: dict(applied=True) if k in eligible else None for k in c}
    for menu in freeze.assign(c).values():
        expected = score.summarize(c, forecasts, menu, errors)
        values = [
            [pair[int(k in group)] for k, pair in errors.items()]
            for group in combinations(eligible, menu["used"])
        ]
        random = expected["methods"]["random"]
        assert expected["queries"] == len(c) + menu["used"]
        assert D(random["mae"]) == mean(mean(v) for v in values)
        assert abs(D(random["worst"]) - mean(max(v) for v in values)) < D("1e-8")
        assert D(random["scored_extras"]) == D(3) * menu["used"] / 4


def test_masked_replay_rejects_changed_slate_and_uses_same_first_estimate():
    root = data.HERE / "temporal"
    locked = old.read(root / "allocation.json")
    followups = old.read(root / "forecasts.json")
    result = rb.run(batch(0, pool=POOL), ASOF)
    for raw in INPUTS[:2]:
        issuer = raw["issuer"]
        req = active.Request(strategy="v27", adoption="half", snapshot=raw, pool=POOL, budget=1)
        baseline = active.predict(req, ASOF)
        assert (
            locked["cases"][issuer]["anchor_eps"]
            == result["cases"][issuer]["eps"]
            == baseline["rows"]["eps"]["revised"]
        )
    altered = deepcopy(locked)
    altered["menus"]["50"]["allocation"]["reserve"].clear()
    with pytest.raises(ValueError):
        freeze.simulate(altered, {})
    with pytest.raises(ValueError):
        score.score(altered, followups, {})
    assert digest(locked) == followups["plan"]


def test_rest_mcp_results_agree_and_do_not_change_report(tmp_path):
    db = Store(tmp_path / "risk.sqlite")
    rid = db.create(Event(event_text="查證預算", research_target="HALO", as_of=ASOF), Fixture())["report_id"]
    before = db.revision(rid, 1)
    url = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    payload = batch().model_dump(mode="json")
    with TestClient(create_app(db, Fixture())) as api:
        response = api.post(url, json=payload)
        assert response.status_code == 200, response.text
        assert api.post(url, json=payload | {"cutoff": "2026-09-01T00:00:00Z"}).status_code == 422
        assert api.post(url, json=payload | {"additional_budget": 7}).status_code == 422
    server = create_server(db, Fixture())

    async def invoke():
        _, data = await server.call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=payload)
        )
        return data

    assert asyncio.run(invoke()) == response.json() == rb.run(batch(), ASOF)
    assert before == db.revision(rid, 1)


@pytest.mark.parametrize("panel", ["fresh", "temporal"])
def test_frozen_replay_resolves_only_identifiable_issuers_and_never_backfills(panel):
    from research.industry.forecast.v27.budget import diagnostics, outcomes

    root = data.HERE / panel
    locked = old.read(root / "allocation.json")
    forecasts = old.read(root / "forecasts.json")
    labels = old.read(root / "outcomes.json")
    results = old.read(root / "results.json")
    actual = outcomes.validate(panel, forecasts, labels)
    assert set(results["missing"]) == (locked["cases"].keys() - actual.keys())
    assert results["matched"] == len(actual)
    assert diagnostics.describe(panel) == old.read(root / "diagnostics.json")
    for percentage, menu in locked["menus"].items():
        summary = results["budgets"][percentage]
        for mode, names in menu["allocation"].items():
            assert len(names) + len(locked["cases"]) == summary["queries"]
            loss = []
            for ticker, y in actual.items():
                estimate = (
                    forecasts["cases"][ticker]["eps"]
                    if ticker in names
                    else locked["cases"][ticker]["anchor_eps"]
                )
                loss.append(abs(D(estimate) - y))
            assert D(summary["methods"][mode]["mae"]) == D(rb.fmt(mean(loss)))
            assert summary["methods"][mode]["scored_extras"] == len(names.keys() & actual.keys())
    example = labels["cases"][next(iter(actual))]
    example["raw_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="fingerprint"):
        outcomes.validate(panel, forecasts, labels)
    labels["fingerprint"] = digest(labels["cases"])
    with pytest.raises(ValueError, match="source"):
        outcomes.validate(panel, forecasts, labels)


def test_slates_disjoint_and_temporal_archive_unchanged():
    from research.industry.forecast.v27.holdout import prepare as source

    fresh, temporal = data.slate("fresh"), data.slate("temporal")
    assert fresh["sha256"] == temporal["sha256"]
    assert not fresh["cases"].keys() & temporal["cases"].keys()
    old_screen = old.read(source.SCREEN)["cases"]
    current = old.read(data.HERE / "temporal" / "screen.json")["cases"]
    for cik, row in current.items():
        assert row.get("raw_sha256") == old_screen[cik].get("raw_sha256")
