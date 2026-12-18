"""Paid-field isolation, adaptive stopping, shared budgets and same-issuer contrasts."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D
from statistics import mean

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v27.budget import data as dev
from research.industry.forecast.v27.lock import digest, fmt, old
from research.industry.forecast.v27.stopping import chart, data, freeze, outcomes, score
from research_app import risk_budget as rb
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

ASOF = dev.cutoff("temporal")
INPUTS = list(dev.load("temporal").values())[:10]


def batch(**kwargs):
    return rb.Batch(**(dict(snapshots=INPUTS, policy="adaptive", additional_budget=10) | kwargs))


@pytest.mark.parametrize(
    "bad",
    [
        dict(cost_eps="-1"),
        dict(cost_eps="0.000000001"),
        dict(cost_eps="NaN"),
        dict(cost_eps=True),
        dict(cost_eps="Infinity"),
        dict(additional_budget=21),
        dict(additional_budget=11, policy="stop"),
        dict(cost_eps="0.01", policy="gain"),
    ],
)
def test_validation(bad):
    with pytest.raises(ValidationError):
        batch(**bad)


def test_no_free_checks_including_equal_price_and_zero_budget():
    cards = {"B": {"cik": "2"}, "A": {"cik": "1"}}
    cards = {k: v | dict(candidates=[dict(driver="opex", gain_eps=".012")]) for k, v in cards.items()}
    for n, threshold, reason in [(0, D("0"), "budget"), (2, D(".012"), "cost"), (2, D(".02"), "cost")]:
        result = rb.schedule(cards, {}, n, revisit=True, cost=threshold)
        assert result["stopped"] == reason and not result["steps"]
        assert result["next_action"]["issuer"] == "A"
    assert rb.schedule({"A": dict(candidates=[])}, {}, 1, revisit=True, cost=D(0)) == dict(
        stopped="exhausted", steps=[], next_action=None
    )


def test_observations_charged_once_and_half_updates_compose(monkeypatch):
    accessions = {r["quarters"][-1]["accession"]: r["issuer"] for r in INPUTS}
    signals = []
    signal = rb.seq.signal

    def spy(event, previous, key):
        if event.accession in accessions:
            signals.append((accessions[event.accession], key))
        return signal(event, previous, key)

    monkeypatch.setattr(rb.seq, "signal", spy)
    result = rb.run(batch(), ASOF)
    steps = result["steps"]
    assert result["cost_eps"] == "0.01" and result["stopped"] == "cost"
    assert result["queries"] == len(signals) == len(set(signals)) == 10 + len(steps)
    assert signals[:10] == [(k, "revenue") for k in result["cases"]]
    assert signals[10:] == [(s["issuer"], s["driver"]) for s in steps]
    assert result["selection"]["ENSG"] == [1, 2]
    assert steps[1]["driver"] == steps[0]["next_candidates"][0]["driver"]
    assert all(D(s["gain_eps"]) > D(".01") for s in steps)
    assert D(result["next_action"]["gain_eps"]) <= D(".01")
    estimates = {k: row["anchor_eps"] for k, row in result["cases"].items()}
    for step in steps:
        ans = step["answer"]
        k = step["issuer"]
        assert step["before_eps"] == estimates[k]
        assert abs(D(ans["eps"]) - (D(estimates[k]) + D(ans["full_eps"])) / 2) <= D(".00000001")
        estimates[k] = ans["eps"]
    assert estimates == {k: row["eps"] for k, row in result["cases"].items()}


def test_changing_only_paid_tax_can_trigger_a_second_question():
    raw = deepcopy(next(r for r in INPUTS if r["issuer"] == "NDAQ"))

    def run():
        return rb.run(batch(snapshots=[raw], additional_budget=2, cost_eps="0"), ASOF)

    original = run()
    raw["quarters"][-1].update(pretax="100", income_tax="40")
    changed = run()
    assert original["fingerprint"] == changed["fingerprint"]
    assert [s["driver"] for s in original["steps"]] == ["tax_rate"]
    assert [s["driver"] for s in changed["steps"]] == ["tax_rate", "opex"]
    assert changed["stopped"] == "budget"


def test_unseen_fields_and_order_cannot_influence_path():
    result = rb.run(batch(), ASOF)
    modified = deepcopy(INPUTS)
    for r in modified:
        q = r["quarters"][-1]
        assert all(s["driver"] != "tax_rate" for s in result["steps"])
        q.update(pretax="100", income_tax="99")
        if r["issuer"] not in result["selection"]:
            q.update(gross="1", operating_income="-500000")
    assert rb.run(batch(snapshots=modified[::-1]), ASOF) == result


def test_failure_stops_issuer_and_charges_the_attempt(monkeypatch):
    original = rb.seq.signal
    seen = []
    accession = next(r for r in INPUTS if r["issuer"] == "ENSG")["quarters"][-1]["accession"]

    def missing(event, previous, key):
        if event.accession == accession and key != "revenue":
            seen.append(key)
            return None, {}
        return original(event, previous, key)

    monkeypatch.setattr(rb.seq, "signal", missing)
    result = rb.run(batch(additional_budget=2), ASOF)
    assert seen == ["opex"] and result["failed"] == 1 and result["allocated"] == 2
    assert result["steps"][0]["next_candidates"] == []
    assert result["steps"][1]["issuer"] != "ENSG"
    row = result["cases"]["ENSG"]
    assert row["eps"] == row["anchor_eps"] and row["followups"] == [1]


def test_fixed_queue_equivalence_and_no_lookahead_in_prefixes():
    request = batch()
    cards, readers = rb.prepare(request, ASOF)
    first = dict(fingerprint=digest(cards), cases=cards)
    forecast = freeze.simulate(first, readers)
    fixed = rb.run(batch(policy="gain"), ASOF)
    adaptive = rb.run(request, ASOF)
    assert [s["issuer"] for s in score.ordered(forecast["cases"], "gain")] == list(fixed["selection"])
    for k, row in fixed["cases"].items():
        assert row["followup"] == forecast["cases"][k]["gain"]["answer"]
    assert adaptive["steps"] == score.ordered(forecast["cases"], "adaptive")[: adaptive["allocated"]]
    stopped = rb.run(batch(policy="stop"), ASOF)
    assert list(stopped["selection"]) == list(fixed["selection"])[: stopped["allocated"]]
    assert all(fixed["cases"][k]["eps"] == stopped["cases"][k]["eps"] for k in stopped["selection"])
    assert all(x["driver"] != "revenue" for x in adaptive["steps"])
    actual = {k: D("1") for k in cards if k != "ENSG"}
    result = score.score(first, forecast, actual)
    methods = result["budgets"]["100"]["0.01"]["methods"]
    assert methods["adaptive"]["extra"] == methods["equal_gain"]["extra"]
    assert methods["adaptive"]["unmatched_attempts"] == 2
    assert methods["adaptive"]["adjusted"] == fmt(
        mean(abs(D(adaptive["cases"][k]["eps"]) - y) for k, y in actual.items())
        + D(".01") * adaptive["allocated"] / len(cards)
    )
    forecast["policies"]["100"]["adaptive"]["0.01"]["used"] += 1
    with pytest.raises(ValueError, match="prefix"):
        score.score(first, forecast, actual)


def test_mcp_rest_and_cutoff(tmp_path):
    db = Store(tmp_path / "offline.sqlite")
    rid = db.create(Event(event_text="查證預算", research_target="ENSG", as_of=ASOF), Fixture())["report_id"]
    before = db.revision(rid, 1)
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    payload = batch(cost_eps=".01").model_dump(mode="json")
    with TestClient(create_app(db, Fixture())) as api:
        result = api.post(path, json=payload)
        assert result.status_code == 200
        assert (
            api.post(path, json=payload | dict(cutoff=(ASOF + timedelta(seconds=1)).isoformat())).status_code
            == 422
        )
        assert api.post(path, json=payload | dict(cost_eps="-1")).status_code == 422
    server = create_server(db, Fixture())

    async def run():
        _, response = await server.call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=payload)
        )
        return response

    assert asyncio.run(run()) == result.json() == rb.run(batch(), ASOF)
    assert db.revision(rid, 1) == before


def test_all_four_slates_disjoint():
    data.check_universes()
    assert set(data.OFFSETS.values()) == {960, 1440}


@pytest.mark.parametrize("panel", ["fresh", "temporal"])
def test_scored_panels_have_identical_cohorts_and_charged_paths(panel):
    where = data.HERE / panel
    locked = old.read(where / "allocation.json")
    forecasts = old.read(where / "forecasts.json")
    labels = old.read(where / "outcomes.json")
    results = old.read(where / "results.json")
    actual = outcomes.validate(panel, forecasts, labels)
    assert score.score(locked, forecasts, actual) == results
    inputs = data.load(panel)
    assert len(inputs) == results["n"] and len(actual) == results["matched"]
    assert results["missing"] == sorted(inputs.keys() - actual.keys())
    assert digest(inputs) == locked["snapshot"]
    fixed = score.ordered(forecasts["cases"], "gain")
    sequential = score.ordered(forecasts["cases"], "adaptive")
    for pct, menu in results["budgets"].items():
        for price, result in menu.items():
            methods = result["methods"]
            for mode, steps in [("stop", fixed), ("adaptive", sequential)]:
                item = methods[mode]
                cap = len(inputs) * int(pct) // 100
                path = steps[: item["extra"]]
                assert item["total"] == len(inputs) + len(path) and len(path) <= cap
                assert all(D(s["gain_eps"]) > D(price) for s in path)
                if len(path) < cap and len(path) < len(steps):
                    assert D(steps[len(path)]["gain_eps"]) <= D(price)
                values = {k: row["anchor_eps"] for k, row in locked["cases"].items()}
                for step in path:
                    values[step["issuer"]] = step["answer"]["eps"]
                mae = mean(abs(D(values[k]) - y) for k, y in actual.items())
                assert item["mae"] == fmt(mae)
                assert item["adjusted"] == fmt(mae + D(price) * len(path) / len(inputs))
            if "equal_gain" in methods:
                assert methods["adaptive"]["extra"] == methods["equal_gain"]["extra"]
    labels["forecast"] = "0" * 64
    with pytest.raises(ValueError, match="cohort"):
        outcomes.validate(panel, forecasts, labels)


def test_interval_figure_uses_frozen_results():
    assert chart.render() == (data.HERE / "stopping.svg").read_text(encoding="utf-8")


def test_replay_conditions_on_successful_prefix_and_prices_missing_proposals_at_zero():
    from types import SimpleNamespace as Object

    base = Object(revenue=D(100), shares=D(1))
    season = Object(base=base, target=Object(eps=D(4)))
    paid = dict(revenue=D(".1"), opex=D(".01"))
    rows = [Object(issuer="A", scales=paid, season=season) for _ in range(5)]

    def predictions(keys):
        return {
            ("revenue",): [D(1)] * 5,
            ("revenue", "opex"): [D(3)] * 4 + [None],
            ("revenue", "opex", "gross_margin"): [D(4)] * 3 + [None, D(4)],
            ("revenue", "opex", "tax_rate"): [D(4)] * 2 + [None, None, D(4)],
        }[tuple(keys)]

    replay = Object(rows=rows, issuer="A", predictions=predictions)
    risk, options, n = rb.history(replay, D(".1"), base, paid={"opex": D(".01")})
    # A half step from 1 to 3 gives 2. A second half step to 4 gives 3.
    # Three histories improve by one, one is missing. The fifth lacks a valid prefix.
    assert n == 4 and risk == "2" and len(options) == 1
    assert options[0]["driver"] == "gross_margin" and options[0]["support"] == 3
    assert options[0]["gain_eps"] == "0.75"


@pytest.mark.parametrize("panel", ["fresh", "temporal"])
def test_exploratory_second_step_control_uses_only_first_answer(panel):
    from research.industry.forecast.v27.stopping import diagnostics

    root = data.HERE / panel
    reuse = diagnostics.describe(panel)
    assert reuse == old.read(root / "reuse.json")
    primary = old.read(root / "results.json")["budgets"]["100"]["0.01"]["methods"]
    assert reuse["status"] == "post_hoc_fixed_slots"
    assert reuse["methods"]["paid"]["mae"] == primary["adaptive"]["mae"]
    assert reuse["methods"]["once"]["mae"] == primary["stop"]["mae"]
    assert reuse["methods"]["reuse"]["extra"] == primary["adaptive"]["distinct"]
    forecasts = old.read(root / "forecasts.json")["cases"]
    for issuer, item in reuse["cases"].items():
        case = forecasts[issuer]
        anchor = D(case["anchor_eps"])
        full = D(case["adaptive"][0]["answer"]["full_eps"])
        assert abs(D(item["reuse"]) - (anchor + 3 * full) / 4) <= D(".00000001")
