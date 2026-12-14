import json
from datetime import date

import pytest
from pydantic import ValidationError

from research import stance_playbook as sp


def fact(end, val, filed, accn, start=None):
    row = {"end": end, "val": val, "filed": filed, "accn": accn, "form": "10-Q"}
    return row | ({"start": start} if start else {})


def companyfacts(concepts, unit="USD"):
    return {"entityName": "Test Co", "facts": {"us-gaap": {c: {"units": {unit: rows}} for c, rows in concepts.items()}}}


def quarterly_revenue(values, concept="Revenues", filed_lag=40):
    """Quarters ending 2022-09-30 ... each reported 40 days after quarter end, with its own accession."""
    ends = ["2022-09-30", "2022-12-31", "2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31", "2024-03-31",
            "2024-06-30", "2024-09-30"]
    starts = ["2022-07-01", "2022-10-01", "2023-01-01", "2023-04-01", "2023-07-01", "2023-10-01", "2024-01-01",
              "2024-04-01", "2024-07-01"]
    rows = []
    for i, (start, end, val) in enumerate(zip(starts, ends, values)):
        filed = date.fromordinal(date.fromisoformat(end).toordinal() + filed_lag).isoformat()
        rows.append(fact(end, val, filed, f"A-{i}", start))
    return {concept: rows}


def signpost(**over):
    base = dict(metric="revenue", period_end="2024-09-30", duration="quarter", baseline="prior_period",
                band="relative", lower=-0.05, upper=0.05, p_below=0.2, p_within=0.3, p_above=0.5,
                stance_below="bear", stance_within="base", stance_above="bull", source_text="營收季增")
    return sp.Signpost.model_validate(base | over)


def test_signposts_reject_inconsistent_definitions():
    with pytest.raises(ValidationError, match="sum to 1"):
        signpost(p_above=0.6)
    with pytest.raises(ValidationError, match="does not fit"):
        signpost(metric="cash")
    with pytest.raises(ValidationError, match="no prior period"):
        signpost(duration="half")
    with pytest.raises(ValidationError, match="unknown metrics"):
        signpost(metric="revenue - ebitda")
    with pytest.raises(ValidationError, match="mixes units"):
        signpost(metric="revenue - diluted_shares")
    with pytest.raises(ValidationError, match="not both or neither"):
        sp.Playbook(card="c", event="e", cik="1", as_of="2024-07-19", core_claim="x")
    assert signpost(metric="revenue - interest_expense").metric == "revenue - interest_expense"


def test_a_quarter_reported_only_year_to_date_comes_from_the_difference():
    data = companyfacts({"NetCashProvidedByUsedInOperatingActivities": [
        fact("2024-06-30", 30, "2024-08-05", "Q2", "2024-01-01"),
        fact("2024-09-30", 75, "2024-11-05", "Q3", "2024-01-01"),
    ]})
    [obs] = sp.observations(data, "operating_cash_flow", date(2024, 9, 30), "quarter")
    assert (obs.value, obs.how, obs.filed) == (45, "nine_months minus half", date(2024, 11, 5))


def test_a_filing_reporting_two_concepts_counts_once_under_the_preferred_one():
    data = companyfacts({
        "Revenues": [fact("2024-09-30", 100, "2025-11-05", "LATER", "2024-07-01")],
        "RevenueFromContractWithCustomerExcludingAssessedTax": [
            fact("2024-09-30", 98, "2024-11-05", "ORIGINAL", "2024-07-01"),
            fact("2024-09-30", 99, "2025-11-05", "LATER", "2024-07-01")],
    })
    obs = {o.accn: o for o in sp.observations(data, "revenue", date(2024, 9, 30), "quarter")}
    assert obs["ORIGINAL"].value == 98 and obs["LATER"].concept == "Revenues"
    status, first = sp.first_after(list(obs.values()), date(2024, 7, 19))
    assert (status, first.accn) == ("reported", "ORIGINAL")


def test_resolution_uses_the_first_report_after_the_cutoff_and_scores_the_zone():
    values = [100, 101, 99, 100, 102, 101, 100, 100, 110]
    data = companyfacts(quarterly_revenue(values))
    row = sp.resolve_signpost(data, signpost(), date(2024, 7, 19), date(2026, 12, 9))
    assert row["status"] == "resolved"
    assert row["actual"]["value"] == 110 and row["baseline"]["value"] == 100
    assert row["zone"] == "above" and row["supports"] == "bull"
    assert row["rps"] == pytest.approx(((0.2 - 0) ** 2 + (0.5 - 0) ** 2) / 2)
    assert row["rps_uniform"] == pytest.approx(5 / 18)
    # public at 2024-07-19: Q3 2022 to Q1 2024. Q3 2022 has no prior quarter and Q2 2024 came out on
    # 2024-08-09, which leaves six quarter-on-quarter deviations, all within ±5%.
    assert row["history_zones"] == ["within"] * 6
    assert row["reference"] == pytest.approx((1 / 9, 7 / 9, 1 / 9))


def test_the_baseline_is_the_version_public_when_the_signpost_settles():
    data = companyfacts({"Revenues": [
        fact("2024-06-30", 100, "2024-08-09", "Q2", "2024-04-01"),
        fact("2024-06-30", 120, "2024-12-01", "Q2-RESTATED", "2024-04-01"),
        fact("2024-09-30", 110, "2024-11-08", "Q3", "2024-07-01"),
    ]})
    row = sp.resolve_signpost(data, signpost(), date(2024, 7, 19), date(2026, 12, 9))
    assert row["baseline"]["value"] == 100 and row["deviation"] == pytest.approx(0.10)


def test_periods_public_at_the_cutoff_or_never_reported_are_not_scored():
    data = companyfacts(quarterly_revenue([100] * 9))
    early = sp.resolve_signpost(data, signpost(), date(2024, 12, 31), date(2026, 12, 9))
    assert early["status"] == "already_public"
    empty = companyfacts({"Revenues": []})
    assert sp.resolve_signpost(empty, signpost(), date(2024, 7, 19), date(2024, 12, 1))["status"] == "pending"
    assert sp.resolve_signpost(empty, signpost(), date(2024, 7, 19), date(2026, 12, 9))["status"] == "not_reported"
    late = sp.resolve_signpost(data, signpost(deadline="2024-10-31"), date(2024, 7, 19), date(2026, 12, 9))
    assert late["status"] == "late"


def test_history_ignores_restatements_filed_after_the_cutoff():
    rows = quarterly_revenue([100, 101, 99, 100, 102, 101, 100, 100, 110])["Revenues"]
    rows.append(fact("2024-03-31", 500, "2024-09-01", "RESTATED", "2024-01-01"))
    row = sp.resolve_signpost(companyfacts({"Revenues": rows}), signpost(), date(2024, 7, 19), date(2026, 12, 9))
    assert "above" not in row["history_zones"]


def test_change_and_level_bands_and_expressions():
    data = companyfacts({
        "Revenues": quarterly_revenue([100] * 8 + [130])["Revenues"],
        "InterestExpense": quarterly_revenue([10] * 8 + [35], concept="InterestExpense")["InterestExpense"],
    })
    combined = signpost(metric="revenue - interest_expense", band="change", lower=-1, upper=1)
    row = sp.resolve_signpost(data, combined, date(2024, 7, 19), date(2026, 12, 9))
    assert row["actual"]["value"] == 95 and row["deviation"] == 5 and row["zone"] == "above"
    level = signpost(band="level", lower=0, upper=120, baseline="latest_known")
    row = sp.resolve_signpost(data, level, date(2024, 7, 19), date(2026, 12, 9))
    assert row["zone"] == "above" and row["baseline"]["period_end"] == "2024-03-31"
    assert not row["true_before_event"]
    already = signpost(band="level", lower=50, upper=50, baseline="prior_period")
    row = sp.resolve_signpost(data, already, date(2024, 7, 19), date(2026, 12, 9))
    assert row["status_quo_zone"] == "above" and row["true_before_event"]


def test_summary_and_report_from_a_playbook_file(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / "CIK0000000042.json").write_text(json.dumps(companyfacts(quarterly_revenue(
        [100, 101, 99, 100, 102, 101, 100, 100, 110]))))
    playbooks = {"playbooks": [
        {"card": "c1", "event": "N01", "cik": "42", "as_of": "2024-07-19", "core_claim": "營收成長",
         "signposts": [json.loads(signpost().model_dump_json())]},
        {"card": "c2", "event": "N02", "cik": "43", "as_of": "2024-07-19", "core_claim": "治理事件",
         "abstain_reason": "沒有財報科目可以查核"},
    ]}
    path = tmp_path / "p.json"
    path.write_text(json.dumps(playbooks, ensure_ascii=False))
    results = sp.resolve_all(sp.load_playbooks(path), cache, date(2026, 12, 9))
    summary = sp.summarize(results)
    assert (summary["cards"], summary["translated"], summary["abstained"], summary["resolved"]) == (2, 1, 1, 1)
    assert summary["skill_vs_uniform"] == pytest.approx(1 - results[0]["signposts"][0]["rps"] / (5 / 18))
    text = sp.report(results, summary)
    assert "above → bull" in text and "棄權：沒有財報科目可以查核" in text


def test_replay_ignores_future_filing_in_cache():
    data = companyfacts(quarterly_revenue([100, 101, 99, 100, 102, 101, 100, 100, 110]))
    cutoff = date(2024, 7, 19)
    before = sp.resolve_signpost(data, signpost(), cutoff, date(2024, 11, 8))
    assert before["status"] == "pending"
    assert "actual" not in before and "rps" not in before
    on_day = sp.resolve_signpost(data, signpost(), cutoff, date(2024, 11, 9))
    assert on_day["status"] == "resolved"
    assert on_day["actual"]["value"] == 110


def test_late_filing_cannot_be_seen_before_publication():
    data = companyfacts(quarterly_revenue([100] * 9))
    cutoff = date(2024, 7, 19)
    s = signpost(deadline="2024-10-31")
    assert sp.resolve_signpost(data, s, cutoff, date(2024, 10, 31))["status"] == "pending"
    assert sp.resolve_signpost(data, s, cutoff, date(2024, 11, 1))["status"] == "not_reported"
    assert sp.resolve_signpost(data, s, cutoff, date(2024, 11, 9))["status"] == "late"


def test_derived_quarter_uses_latest_available_comparative_regardless_of_cache_order():
    rows = [
        fact("2024-06-30", 999, "2024-12-15", "future", "2024-01-01"),
        fact("2024-06-30", 30, "2024-08-05", "Q2", "2024-01-01"),
        fact("2024-06-30", 35, "2024-10-10", "Q2-A", "2024-01-01"),
        fact("2024-09-30", 75, "2024-11-05", "Q3", "2024-01-01"),
    ]
    for order in (rows, rows[::-1]):
        data = companyfacts({"NetCashProvidedByUsedInOperatingActivities": order})
        [obs] = sp.observations(data, "operating_cash_flow", date(2024, 9, 30), "quarter")
        assert (obs.value, obs.filed) == (40, date(2024, 11, 5))
