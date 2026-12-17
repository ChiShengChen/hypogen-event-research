"""Base comparisons use only pre-event seasons and do not purchase or relabel any observation."""

import asyncio
import json
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v28 import data, filings, freeze, outcomes, score
from research_app import base_filing as bf
from research_app import comparable_baseline as cb
from research_app import risk_budget as rb
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

AT = data.cutoff("dev_followup")
SOURCE = data.load("dev_followup")
TICKERS = ["CNC", *[k for k in SOURCE if k != "CNC"][:5]]
BOOKS = [SOURCE[k] for k in TICKERS]
SUPPLEMENTS = filings.filings("dev_followup", SOURCE)
RECORDS = {k: SUPPLEMENTS[k] for k in TICKERS}
CNC = rb.Snapshot.model_validate(BOOKS[0])
EVENT, _, BASE, HISTORY = rb.active.context(CNC.quarters, AT, None)
RECORD = bf.BaseFiling.model_validate(RECORDS["CNC"])


def batch(**kwargs):
    options = dict(
        snapshots=BOOKS,
        policy="think_or_ask",
        additional_budget=len(BOOKS),
        baseline_mode="tagged",
        base_filings=RECORDS,
    )
    return rb.Batch(**(options | kwargs))


def raw_facts():
    template = {
        "form": "10-Q",
        "fp": BASE.fp,
        "start": "2025-07-01",
        "end": BASE.end.isoformat(),
        "accn": BASE.accession,
        "filed": BASE.filed.isoformat(),
    }
    data = {"cik": int(CNC.cik), "facts": {"us-gaap": {}}}
    gaap = data["facts"]["us-gaap"]

    def add(tag, value, **changes):
        rows = gaap.setdefault(tag, {"units": {}})["units"].setdefault(bf.unit(tag), [])
        rows.append(template | {"val": value} | changes)

    add(bf.EPS, str(BASE.eps))
    return data, add


def test_filing_isolation_ambiguous_starts_and_values():
    raw, add = raw_facts()
    charge, assets, long_lived, intangible = bf.CHARGES
    add(charge, 200)
    add(charge, "200.0")
    add(charge, 900, start="2025-01-01")
    add(charge, 999, filed="2026-01-01")
    add(charge, 998, accn=EVENT.accession)
    add(charge, 997, form="10-Q/A")
    add(charge, 996, fp="Q2")
    add(charge, 995, end="2025-09-29")
    add(assets, 10)
    add(assets, 11)
    add(long_lived, 150, start="2025-07-02")
    add(intangible, -12)
    add(bf.SALES[0], -40)
    add(bf.DISCONTINUED, "0.4")
    record = bf.extract(json.dumps(raw).encode(), CNC, BASE)
    assert record.facts == {charge: 200, bf.SALES[0]: -40, bf.DISCONTINUED: D(".4")}
    assert record.rejected == [assets, long_lived, intangible]
    assert record.eps == BASE.eps
    add(bf.EPS, "2.25")
    untrusted = bf.extract(json.dumps(raw).encode(), CNC, BASE)
    assert untrusted.start is None and not untrusted.facts
    raw["cik"] = 123
    with pytest.raises(EarningsError):
        bf.extract(json.dumps(raw).encode(), CNC, BASE)


@pytest.mark.parametrize(
    "bad",
    [
        {"baseline_mode": "apply"},
        {"policy": "stop"},
        {"baseline_mode": "unchanged"},
        {"base_filings": {"OTHER": RECORD}},
        {"base_filings": {"CNC": RECORDS["CNC"] | {"facts": {"BadTag": "1"}}}},
        {"base_filings": {"CNC": RECORDS["CNC"] | {"facts": {bf.CHARGES[0]: "-1"}}}},
        {"base_filings": {"CNC": RECORDS["CNC"] | {"start": None}}},
        {"base_filings": {"CNC": RECORDS["CNC"] | {"start": "2025-01-01"}}},
        {"base_filings": {"CNC": RECORDS["CNC"] | {"rejected": [bf.CHARGES[0]]}}},
    ],
)
def test_bad_batch_or_supplement(bad):
    with pytest.raises(ValidationError):
        batch(**bad)


@pytest.mark.parametrize(
    "changes",
    [
        {"cik": "0000000001"},
        {"accession": EVENT.accession},
        {"filed": EVENT.filed},
        {"snapshot_sha256": "0" * 64},
        {"eps": D("0")},
        {"fp": "Q2"},
    ],
)
def test_swapped_or_revised_source_cannot_adjust(changes):
    with pytest.raises(EarningsError):
        cb.check(CNC, EVENT, BASE, RECORD.model_copy(update=changes))


def test_impairments_are_not_summed_and_total_eps_is_not_rewritten():
    a = cb.check(CNC, EVENT, BASE, RECORD)
    assert a["status"] == "matched"
    assert a["selected"] == "AssetImpairmentCharges"
    assert a["tagged_delta"] == "10.8461114"
    assert a["statistical_delta"] == "13.55716925"
    assert a["base"]["eps"] == "-13.5"
    assert len(a["references"]) == 8
    assert BASE.end.isoformat() not in {q["end"] for q in a["references"]}
    assert all(q["filed"] < EVENT.filed.isoformat() for q in a["references"])


def test_signed_dollar_charges_and_discontinued_eps_use_different_units():
    base = BASE.model_copy(update={"revenue": D(1000), "shares": D(10)})
    record = RECORD.model_copy(
        update={
            "facts": {
                bf.DISCONTINUED: D(1),
                bf.CHARGES[0]: D(20),
                bf.SALES[0]: D("-10"),
            }
        }
    )
    items, impacts = cb.components(record, base)
    assert items[bf.DISCONTINUED]["unit"] == "USD/shares"
    assert impacts == {bf.DISCONTINUED: D(1), bf.CHARGES[0]: D("-1.58")}
    assert items[bf.SALES[0]]["effect_eps"] == "-0.79"
    assert cb.match(D(2), record, impacts) == ("mixed", None, D(0))
    gains = {bf.SALES[0]: D("2.4")}
    assert cb.match(D("-0.4"), record, gains) == ("matched", bf.SALES[0], D("-.4"))
    assert cb.match(D(-3), record, gains)[2] == D("-2.4")
    assert cb.match(D(2), record, gains) == ("opposite", None, D(0))
    assert cb.match(D(0), record, gains) == ("inside", None, D(0))


def test_insufficient_history_and_missing_evidence():
    short = CNC.model_copy(update={"quarters": [*HISTORY[:3], BASE, EVENT]})
    a = cb.check(short, EVENT, BASE, RECORD)
    assert a["band"] is None and a["status"] == "history" and a["statistical_delta"] == "0"
    no_file = cb.check(CNC, EVENT, BASE, None)
    assert no_file["status"] == "missing" and no_file["tagged_delta"] == "0"
    assert cb.check(CNC, EVENT, BASE, RECORD.model_copy(update={"facts": {}}))["status"] == "small"
    empty = RECORD.model_copy(update={"start": None, "eps": None, "facts": {}})
    assert cb.check(CNC, EVENT, BASE, empty)["status"] == "ambiguous"


@pytest.mark.parametrize("budget", [0, 1, 6, 12])
def test_preserves_paid_path_and_applies_one_offset(budget):
    plain = rb.run(batch(baseline_mode="unchanged", base_filings={}, additional_budget=budget), AT)
    assert plain["version"] == "27.9" and "baseline_mode" not in plain
    for mode in ["statistical", "tagged"]:
        result = rb.run(batch(baseline_mode=mode, additional_budget=budget), AT)
        assert result["version"] == "28" and result["adjusted"] >= 1
        for field in ("steps", "selection", "queries", "failed", "stopped", "fingerprint", "next_action"):
            assert result[field] == plain[field]
        for k, row in result["cases"].items():
            a = row["baseline"]
            assert row["decision"] == plain["cases"][k]["decision"]
            assert a["original_eps"] == plain["cases"][k]["eps"] == row["decision"]["eps"]
            assert D(row["eps"]) == D(a["original_eps"]) + D(a[mode + "_delta"])
            assert row["eps"] == a[mode + "_eps"]


def test_no_visibility_of_unpaid_or_future_values_or_issuer_order():
    expected = rb.run(batch(additional_budget=0), AT)
    changed = deepcopy(BOOKS)
    for book in changed:
        event = book["quarters"][-1]
        future = (AT.date() + timedelta(days=100)).isoformat()
        event.update(operating_income="-5000000", pretax="124", income_tax="57", gross="1")
        book["quarters"].append(
            event | dict(end=future, filed=future, fp="Q3", accession="0000000000-26-987654")
        )
    assert rb.run(batch(snapshots=changed[::-1], additional_budget=0), AT) == expected
    missing = rb.run(batch(base_filings={}, additional_budget=0), AT)
    assert missing["adjusted"] == 0
    assert missing["cases"]["CNC"]["eps"] == expected["cases"]["CNC"]["baseline"]["original_eps"]


def test_read_only_mcp_rest_and_source_validation(tmp_path):
    db = Store(tmp_path / "v28.sqlite")
    rid = db.create(Event(event_text="檢查基準", research_target="CNC", as_of=AT), Fixture())["report_id"]
    before = db.revision(rid, 1)
    payload = batch(compare_reuse=True).model_dump(mode="json")
    endpoint = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        response = api.post(endpoint, json=payload)
        assert response.status_code == 200
        bad = deepcopy(payload)
        bad["base_filings"]["CNC"]["accession"] = EVENT.accession
        assert api.post(endpoint, json=bad).status_code == 422
    server = create_server(db, Fixture())

    async def invoke():
        _, result = await server.call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=payload)
        )
        return result

    assert asyncio.run(invoke()) == response.json() == rb.run(batch(compare_reuse=True), AT)
    assert before == db.revision(rid, 1)


def test_repeated_issuer_deletion_and_unchanged_intervals():
    def row(cik, loss):
        return {
            "cik": cik,
            "issuer": "issuer" + cik,
            "loss": {"x": loss, "y": "1"},
            "eps": {"x": loss, "y": "1"},
        }

    c = score.compare([row("1", "5"), row("2", "0"), row("1", "2")], "x", "y")
    assert c["better"] == 1 and c["worse"] == 2
    assert c["influence"]["rows"] == 2 and c["influence"]["omit_delta"] == "-1"
    assert c["ci95"] == [-1.0, 2.5]
    assert score.compare([row("1", "1"), row("2", "1")], "x", "y")["ci95"] is None


def test_prediction_link_and_mismatched_labels_fail_closed():
    lock = freeze.frozen("primary")
    labels = {"forecast": "unrelated", "cases": {}, "fingerprint": rb.digest({})}
    with pytest.raises(ValueError, match="Changed outcome cohort"):
        outcomes.validate("primary", lock, labels)
    altered = deepcopy(lock)
    next(iter(altered["cases"].values()))["eps"]["original"] = "999"
    with pytest.raises(ValueError, match="fingerprint"):
        freeze.checked(altered)


@pytest.mark.parametrize("panel", data.PANELS)
def test_matched_cases_predictions_and_costs(panel):
    from statistics import mean

    root = data.HERE / panel
    lock = freeze.frozen(panel)
    labels = data.old.read(root / "outcomes.json")
    actual = outcomes.validate(panel, lock, labels)
    results = data.old.read(root / "results.json")
    summary = data.old.read(data.HERE / "summary.json")["cases"][panel]
    assert results["forecast"] == rb.digest(lock)
    assert results["outcomes"] == rb.digest(labels)
    assert results["summary"] == summary
    assert sorted(lock["cases"].keys() - actual.keys()) == results["missing"]
    assert len(actual) == summary["matched"]
    assert len(lock["path"]["asks"]) == summary["extra_reads"] <= summary["eligible"]
    assert sum(k not in actual for k, *_ in lock["path"]["asks"]) == summary["unmatched_reads"]
    for arm in score.ARMS:
        errors = [abs(D(lock["cases"][k]["eps"][arm]) - y) for k, y in actual.items()]
        assert rb.fmt(mean(errors)) == summary["mae"][arm]
    for first, second in score.PAIRS:
        diff = summary["comparisons"][first + "_minus_" + second]
        assert diff["better"] + diff["worse"] + diff["same"] == len(actual)
        assert diff["changed"] == sum(
            lock["cases"][k]["eps"][first] != lock["cases"][k]["eps"][second] for k in actual
        )
    if panel not in data.DEV:
        other = data.old.read(root / "controls.json")
        assert other["forecast"] == rb.digest(lock)
        for k, controls in freeze.checked(other).items():
            row = lock["cases"][k]
            assert D(controls["revenue_clip"]) == D(row["eps"]["revenue"]) + D(row["statistical_delta"])


def test_annual_groups_cluster_repeated_issuers_and_keep_missing_targets_out():
    report = data.old.read(data.HERE / "summary.json")
    for group, panels in (("scheduled_2025", data.STRESS), ("extension", data.EARLIER)):
        records = [v for p in panels for v in data.old.read(data.HERE / p / "results.json")["cases"].values()]
        assert score.summarize(records) == report[group]
        assert report[group]["issuers"] < report[group]["matched"] < report[group]["eligible"]
    rows = data.old.read(data.HERE / "primary" / "results.json")["cases"]
    matched = next(item for item in rows.values() if "loss" in item)
    with pytest.raises(ValueError, match="Repeated"):
        score.summarize([matched, matched])


@pytest.mark.parametrize("mode", ["statistical", "tagged"])
@pytest.mark.parametrize("cap,price", [(0, "0"), (1, "0"), (12, "0"), (12, "0.003")])
def test_no_extra_counterfactual_matches_an_independent_zero_budget_replay(mode, cap, price, monkeypatch):
    options = dict(baseline_mode=mode, cost_eps="0", rethink_cost_eps=price)
    control = rb.run(batch(additional_budget=0, **options), AT)
    base = rb.run(batch(additional_budget=cap, **options), AT)
    calls = []
    original = rb.seq.signal

    def spy(event, prior, driver):
        if any(event.accession == b["quarters"][-1]["accession"] for b in BOOKS):
            calls.append((event.accession, driver))
        return original(event, prior, driver)

    monkeypatch.setattr(rb.seq, "signal", spy)
    result = rb.run(batch(compare_reuse=True, additional_budget=cap, **options), AT)
    assert result["queries"] == len(calls) == len(set(calls)) == base["queries"]
    assert result["steps"] == base["steps"]
    if cap:
        assert result["allocated"] > 0
    for key, item in result["cases"].items():
        alt = item["no_extra"]
        assert alt["eps"] == control["cases"][key]["eps"]
        assert alt["action"] == control["cases"][key]["decision"]["action"]
        assert alt["extra_attempts"] == len(item["followups"])
        assert D(alt["effect_eps"]) == D(item["eps"]) - D(alt["eps"])
        assert "no_extra" not in base["cases"][key]


def test_compare_reuse_is_explicit_and_specific_to_v28():
    with pytest.raises(ValidationError):
        batch(compare_reuse="false")
    with pytest.raises(ValidationError):
        batch(baseline_mode="unchanged", base_filings={}, compare_reuse=True)


def test_control_costs_include_failed_or_unmatched_and_chart_matches():
    from research.industry.forecast.v28 import chart, controls

    report = data.old.read(data.HERE / "controls.json")
    assert report["status"] == "post_hoc"
    for p in data.ROTATED:
        assert controls.evaluate([controls.rows(p)]) == report["cases"][p]
    for group, panels in (("scheduled_2025", data.STRESS), ("extension", data.EARLIER)):
        summary = data.old.read(data.HERE / "summary.json")[group]
        assert summary["unmatched_reads"] > 0
        assert report["cases"][group]["extra_cost_per_eligible"] == rb.fmt(
            D(".01") * summary["extra_reads"] / summary["eligible"]
        )
    assert chart.render() == (data.HERE / "comparison.svg").read_text(encoding="utf-8")


def test_workbench_reference_pool_matches_the_frozen_study():
    peers = data.old.read(data.HERE / "peers.json")
    assert peers == freeze.pool().model_dump(mode="json")
    assert rb.digest(peers) == freeze.frozen("rotation1")["config"]["peers"]
