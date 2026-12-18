"""The three-way decision may use only historical seasons and already charged observations."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v27.budget import data as dev
from research.industry.forecast.v27.holdout import prepare
from research.industry.forecast.v27.think import data, freeze, score
from research_app import risk_budget as rb
from research_app import think_or_ask as think
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

INPUTS = list(dev.load("temporal").values())[:10]
AT = dev.cutoff("temporal")


def batch(**options):
    return rb.Batch(**(dict(snapshots=INPUTS, policy="think_or_ask", additional_budget=10) | options))


@pytest.mark.parametrize(
    "bad",
    [
        dict(rethink_cost_eps=True),
        dict(rethink_cost_eps="0.000000001"),
        dict(rethink_cost_eps="-0.001"),
        dict(rethink_cost_eps="NaN"),
        dict(rethink_cost_eps="Infinity"),
        dict(rethink_cost_eps="0", policy="adaptive"),
        dict(rethink_cost_eps="1", policy="random"),
        dict(additional_budget=21),
    ],
)
def test_bad_requests(bad):
    with pytest.raises(ValidationError):
        batch(**bad)


def test_empty_sec_body_preserves_screening():
    assert prepare.screen(b"{}", "HPI", "0001176199", AT) == ("no_usable_statements", None)
    with pytest.raises(KeyError):
        prepare.screen(b'{"malformed":true}', "HPI", "0001176199", AT)
    data.validate_slates()


def test_stop_on_equal_net_and_stable_rethink_ties():
    menu = [dict(gain_eps="0.04", eps="0.3"), dict(gain_eps="0.04", eps="0.4")]
    assert think.decide("0.2", menu, D(".04"))["action"] == "stop"
    d = think.decide("0.2", menu, D(".01"))
    assert d["eps"] == "0.3" and d["net_eps"] == "0.03"
    cards = {"A": dict(cik="01", candidates=[dict(driver="opex", gain_eps=".04")])}
    path = rb.schedule(cards, {}, 1, revisit=True, cost=D(".01"), fallback=lambda k, p: d)
    assert path["steps"] == [] and path["stopped"] == "alternative"
    assert path["next_action"]["surplus_eps"] == "0"


def test_global_priority_compares_net_gains_to_outside_option():
    cards = {"A": dict(cik="02"), "B": dict(cik="01")}
    bids = {"A": [dict(gain_eps=".15")], "B": [dict(gain_eps=".08")]}
    alternatives = {"A": dict(opportunity_eps=".09"), "B": dict(opportunity_eps="0")}
    assert rb.best_action(cards, bids)["issuer"] == "A"
    assert rb.best_action(cards, bids, alternatives)["issuer"] == "B"
    alternatives["A"]["opportunity_eps"] = ".07"
    assert rb.best_action(cards, bids, alternatives)["issuer"] == "B"


@pytest.mark.parametrize("limit", [0, 1, 10, 20])
def test_charged_fields_only_and_terminal_estimate(monkeypatch, limit):
    events = {r["quarters"][-1]["accession"]: r["issuer"] for r in INPUTS}
    paid = []
    signal = rb.seq.signal

    def spy(event, previous, key):
        if event.accession in events:
            paid.append((events[event.accession], key))
        return signal(event, previous, key)

    monkeypatch.setattr(rb.seq, "signal", spy)
    result = rb.run(batch(additional_budget=limit), AT)
    steps = result["steps"]
    assert result["version"] == "27.9"
    assert result["allocated"] == len(steps) <= limit
    assert paid == [(k, "revenue") for k in result["cases"]] + [(s["issuer"], s["driver"]) for s in steps]
    assert len(paid) == len(set(paid)) == result["queries"]
    assert result["rethought"] > 0
    assert result["rethought"] == sum(r["decision"]["action"] == "rethink" for r in result["cases"].values())
    assert all(D(s["surplus_eps"]) > 0 for s in steps)
    for k, case in result["cases"].items():
        d = case["decision"]
        assert case["eps"] == d["eps"]
        if d["action"] == "rethink":
            assert D(d["net_eps"]) > 0
            assert d["candidate"]["weight"] in (("0.25", "0.75") if case["followups"] else ("0.5", "0.75"))
            assert len(case["followups"]) <= 1
        else:
            assert d["before_eps"] == d["eps"]


def test_unpaid_values_future_and_input_order_do_not_change_decisions():
    first = rb.run(batch(), AT)
    assert first["allocated"] == 1 and first["steps"][0]["driver"] == "gross_margin"
    changed = deepcopy(INPUTS)
    for r in changed:
        event = r["quarters"][-1]
        event.update(pretax="100", income_tax="84", operating_income="-5000000")
        if r["issuer"] not in first["selection"]:
            event["gross"] = "1"
        event_later = (AT.date() + timedelta(days=105)).isoformat()
        r["quarters"].append(
            event | dict(end=event_later, filed=event_later, fp="Q3", accession="0000000000-26-123456")
        )
    assert rb.run(batch(snapshots=changed[::-1]), AT) == first


def test_rethink_reuses_exact_statement_and_cannot_retry_failed_read(monkeypatch):
    cards, readers = rb.prepare(batch(), AT)
    reader = readers["VICR"]
    first = rb.attempt(reader, "gross_margin")
    menu = think.menu(reader, first)
    assert len(menu) == 2
    for item in menu:
        x = D(item["weight"])
        before = D(cards["VICR"]["anchor_eps"])
        full = D(first.answer["full_eps"])
        assert abs(D(item["eps"]) - ((1 - x) * before + x * full)) <= D(".00000001")
    monkeypatch.setattr(rb.seq, "signal", lambda *args: (None, {}))
    path = rb.schedule(
        cards, readers, 1, revisit=True, cost=D(".01"), fallback=think.choices(cards, readers, D(0))
    )
    assert len(path["steps"]) == 1 and path["terminal"]["VICR"]["reason"] == "failed"
    assert path["terminal"]["VICR"]["eps"] == cards["VICR"]["anchor_eps"]


def test_prohibitive_rethink_price_recovers_v278():
    old = rb.run(batch(policy="adaptive"), AT)
    new = rb.run(batch(rethink_cost_eps="9999"), AT)
    assert new["allocated"] == old["allocated"] and not new["rethought"]
    assert new["selection"] == old["selection"]
    assert all(new["cases"][k]["eps"] == v["eps"] for k, v in old["cases"].items())


def test_controls_equal_cost_missing_targets_and_invalid_traces():
    cards, readers = rb.prepare(batch(), AT)
    lock = dict(cases=cards, fingerprint=rb.digest(cards))
    f = freeze.simulate(lock, readers)
    result = score.score(lock, f, {k: D("2") for k in cards if k != "VICR"})
    summary = result["trials"][freeze.PRIMARY]["methods"]
    assert summary["joint"]["extra"] == summary["equal"]["extra"] == 1
    assert summary["joint"]["unmatched_asks"] == summary["joint"]["unmatched_rethinks"] == 1
    assert summary["joint"]["cost"] == "0.001"
    for cell in result["trials"].values():
        assert cell["methods"]["terminal"]["extra"] == cell["methods"]["v278"]["extra"]
    with pytest.raises(ValueError, match="Ineligible"):
        score.trace(cards, dict(asks=[["VICR", "opex", False], ["VICR", "tax_rate", True]], rethink={}))
    with pytest.raises(ValueError, match="Invalid rethink"):
        score.trace(cards, dict(asks=[["VICR", "opex", False]], rethink={"VICR": "0.75"}))


def test_read_only_mcp_rest_and_cutoff(tmp_path):
    db = Store(tmp_path / "think.sqlite")
    rid = db.create(Event(event_text="查證與重估", research_target="VICR", as_of=AT), Fixture())["report_id"]
    before = db.revision(rid, 1)
    request = batch(cost_eps=".01", rethink_cost_eps=".002")
    payload = request.model_dump(mode="json")
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        result = api.post(path, json=payload)
        assert result.status_code == 200
        assert (
            api.post(path, json=payload | dict(cutoff=(AT + timedelta(seconds=1)).isoformat())).status_code
            == 422
        )
        assert api.post(path, json=payload | dict(rethink_cost_eps="-1")).status_code == 422
    server = create_server(db, Fixture())

    async def invoke():
        _, answer = await server.call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=payload)
        )
        return answer

    assert asyncio.run(invoke()) == result.json() == rb.run(request, AT)
    assert before == db.revision(rid, 1)


@pytest.mark.parametrize("panel", data.PANELS)
def test_all_frozen_arms_recalculate_and_match_same_companies(panel):
    from statistics import mean

    from research.industry.forecast.v27.lock import fmt, old
    from research.industry.forecast.v27.think import outcomes

    root = data.folder(panel)
    allocation = old.read(root / "allocation.json")
    forecast = old.read(root / "forecasts.json")
    labels = old.read(root / "outcomes.json")
    summary = old.read(root / "results.json")
    assert allocation["snapshot"] == rb.digest(data.load(panel))
    actual = outcomes.validate(panel, forecast, labels)
    assert score.score(allocation, forecast, actual) == summary
    assert sorted(allocation["cases"].keys() - actual.keys()) == summary["missing"]
    assert len(forecast["trials"]) == 8
    for key, trial in forecast["trials"].items():
        pct, ask_price, think_price = key.split("/")
        n = len(allocation["cases"])
        assert trial["cap"] == n * int(pct) // 100
        methods = summary["trials"][key]["methods"]
        for arm, code in trial["methods"].items():
            info = methods[arm]
            path = forecast["paths"][code]
            paid = path["asks"]
            rethought = path["rethink"]
            assert len(paid) == info["extra"] <= trial["cap"]
            assert len(rethought) == info["rethink"]
            assert len(set((k, d) for k, d, _ in paid)) == len(paid)
            assert len(paid) + n == info["total"]
            mae = mean(abs(D(forecast["cases"][k]["eps"][code]) - y) for k, y in actual.items())
            cost = (D(ask_price) * len(paid) + D(think_price) * len(rethought)) / n
            assert fmt(mae) == info["mae"] and fmt(mae + cost) == info["adjusted"]
        assert methods["v278"]["extra"] == methods["terminal"]["extra"]
        assert methods["v278"]["rethink"] == 0 and methods["rethink_only"]["extra"] == 0
        if "equal" in methods:
            assert methods["equal"]["extra"] == methods["joint"]["extra"]
    labels["forecast"] = "0" * 64
    with pytest.raises(ValueError, match="cohort"):
        outcomes.validate(panel, forecast, labels)


def test_followup_uses_same_raw_archive_and_different_period():
    from research.industry.forecast.v27.lock import old
    from research.industry.forecast.v27.stopping import data as earlier

    original = old.read(earlier.HERE / "fresh" / "screen.json")["cases"]
    current = old.read(data.folder("followup") / "screen.json")["cases"]
    assert list(current) == list(original)[: len(current)]
    for cik, row in current.items():
        assert row.get("raw_sha256") == original[cik].get("raw_sha256")
        assert row.get("captured_at") == original[cik].get("captured_at")
    assert all(x["quarters"][-1]["fp"] == "Q2" for x in data.load("followup").values())


def test_figure_matches_both_holdouts_and_followup():
    from research.industry.forecast.v27.think import chart

    assert chart.render() == (data.HERE / "comparison.svg").read_text(encoding="utf-8")


@pytest.mark.parametrize("panel", data.PANELS)
def test_largest_contributor_audit_preserves_original_target(panel):
    from research.industry.forecast.v27.lock import checked, old

    report = old.read(data.HERE / "audit.json")
    assert report["status"] == "post_hoc"
    entry = checked(report)[panel]
    scorecard = old.read(data.folder(panel) / "results.json")
    comp = scorecard["trials"][freeze.PRIMARY]["comparisons"]["joint_minus_v278"]
    assert entry["source_score"] == rb.digest(scorecard)
    assert entry["issuer"] == comp["influence"]["issuer"]
    target = entry["target"]
    assert target["eps"] == scorecard["cases"][entry["issuer"]]["actual"]
    assert target["facts"]["EarningsPerShareDiluted"]["value"] == target["eps"]
    assert (
        target["source"] == old.read(data.folder(panel) / "outcomes.json")["cases"][entry["issuer"]]["source"]
    )


def test_audit_rejects_annual_ambiguous_and_wrong_filing_observations():
    from datetime import date
    from types import SimpleNamespace

    from research.industry.forecast.v27.think import audit

    q = SimpleNamespace(accession="x", end=date(2026, 9, 30), filed=date(2026, 11, 1))
    item = dict(accn="x", start="2026-07-01", end="2026-09-30", filed="2026-11-01", val="1.50")
    rows = [item, item | dict(start="2026-01-01", val="9.9"), item | dict(accn="y", val="99")]
    report = dict(facts={"us-gaap": {"EarningsPerShareDiluted": dict(units={"USD/shares": rows})}})
    assert audit.extract(report, q)["EarningsPerShareDiluted"]["value"] == "1.5"
    rows.append(item | dict(val="2"))
    assert audit.extract(report, q) == {}
