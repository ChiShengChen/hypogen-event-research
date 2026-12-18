"""Evidence windows, signed adjustments, old policy parity and V30 study integrity."""

import asyncio
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal as D
from statistics import mean

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v30 import data, freeze, outcomes, score
from research_app import base_filing as bf
from research_app import comparable_baseline as cb
from research_app import risk_budget as rb
from research_app import seasonal_baseline as sb
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.earnings import EarningsError
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

PANEL = "dev-history2q1"
BOOKS, RECORDS, AT = freeze.inputs(PANEL)
WSC = rb.Snapshot.model_validate(BOOKS["WSC"])
EVENT, _, BASE, HISTORY = rb.active.context(WSC.quarters, AT, None)
NAMES = list(dict.fromkeys(["WSC", *list(BOOKS)[:6]]))
ATTACHMENTS = {k: RECORDS[k] for k in NAMES}


def batch(**options):
    return rb.Batch(
        **(
            dict(
                snapshots=[BOOKS[k] for k in NAMES],
                pool=freeze.prev.peers(),
                policy="think_or_ask",
                additional_budget=len(NAMES),
                cost_eps="0.01",
                rethink_cost_eps="0",
                baseline_mode="seasonal",
                compare_reuse=True,
                base_filings=ATTACHMENTS,
            )
            | options
        )
    )


def quarter(fp, age, n, op, *, offset=0):
    end = date(2025, 6, 30) - timedelta(days=age * 365 + offset)
    return BASE.model_copy(
        update=dict(
            fp=fp,
            end=end,
            filed=end + timedelta(days=25),
            revenue=D(100),
            net=D(n),
            operating_income=D(op),
            gross=D(70),
            shares=D(10),
            eps=D(n) / 10,
        )
    )


@pytest.mark.parametrize("gap,include", [(-16, False), (-15, True), (0, True), (15, True), (16, False)])
def test_lags_match_both_dates_and_fiscal_period(gap, include):
    q = quarter("Q2", 0, 10, 15)
    candidate = quarter("Q2", 1, 10, 15, offset=gap)
    late = quarter("Q2", 2, 2, 2).model_copy(update=dict(filed=q.filed))
    book = WSC.model_copy(
        update={"quarters": [quarter("Q1", 3, 1, 2), late, q, candidate, quarter("Q2", 6, 7, 8)]}
    )
    assert sb.previous_years(book, q) == ([candidate] if include else [])


def test_ambiguous_lags_do_not_count_as_evidence():
    q = quarter("Q2", 0, 10, 15)
    values = [quarter("Q2", y, 8, 12) for y in [3, 1, 2]]
    book = WSC.model_copy(update={"quarters": values})
    info, ref = sb.profile(book, q)
    assert info["enough"] and ref == (D(".08"), D(".12"), D(".03"))
    extra = quarter("Q2", 2, 100, 30, offset=5)
    short, ref = sb.profile(book.model_copy(update={"quarters": values + [extra]}), q)
    assert not short["enough"] and ref is None and len(short["references"]) == 2


def simulated(side, repeat, continuation, *, tag=None, floor=0, years=4):
    base = quarter("Q2", 0, 13 * side, 40 * side)
    middle = quarter("Q3", 0, continuation * side, 30 * side, offset=-90)
    event = quarter("Q1", 0, 0, 0, offset=-270)
    past = [quarter("Q2", i, repeat * side, 30 * side) for i in range(1, years + 1)]
    past += [quarter("Q3", i, 0, 0, offset=-90) for i in range(1, years + 1)]
    book = WSC.model_copy(update={"quarters": past + [base, middle, event]})
    audit = dict(
        persistence=dict(status="partial", reason=""),
        selected=tag,
        items={tag: dict(effect_eps=str(side * floor))},
    )
    return sb.assess(
        book,
        event,
        base,
        [quarter("Q1", 1, 0, 0)],
        (D("-.03"), D(".03")),
        D(-side),
        D(".8"),
        -side * D(floor),
        audit,
    )


@pytest.mark.parametrize("s", [-1, 1])
@pytest.mark.parametrize(
    "repeat,later,retained,reason",
    [
        (0, 2, "0", "seasonal_limit"),
        (0, 6, "0.3", "seasonal_limit"),
        (0, 30, "0.8", "unchanged"),
        (8, 4, "0.5", "recurring"),
        (18, 5, "1", "recurring"),
    ],
)
def test_seasonal_retention_is_bounded_on_either_side(s, repeat, later, retained, reason):
    state, season, tag_only, final = simulated(s, repeat, later)
    assert state["retained"] == retained and state["status"] == reason
    assert final == season and D(season) == -s * (1 - D(retained))
    assert D(tag_only) == -s * D(".2")


@pytest.mark.parametrize("y", [0, 1, 2])
def test_insufficient_window_keeps_v29_unless_source_matters(y):
    state, season, tag_only, final = simulated(1, 30, 30, years=y)
    assert season == tag_only == final == "-0.2"
    assert state["status"] == "limited" and state["recurring"] is None
    assert state["complete"] is False


@pytest.mark.parametrize(
    "tag,kind,s",
    [
        (bf.CHARGES[0], "impairment", -1),
        (bf.SALES[0], "disposal", 1),
        (bf.SALES[1], "disposal", -1),
        (bf.DISCONTINUED, "discontinued", 1),
    ],
)
def test_one_component_can_raise_but_never_double_the_adjustment(tag, kind, s):
    state, season, control, delta = simulated(s, 7, 9, tag=tag, floor=D(".7"))
    assert state["component"]["kind"] == kind and state["component_binds"]
    assert D(delta) == D(control) == -s * D(".7")
    assert D(season) == -s * D(".4") and state["retained"] == "0.3"
    assert sb.TITLES[kind] in state["question"]
    small, season, _, delta = simulated(s, 7, 9, tag=tag, floor=D(".1"))
    assert not small["component_binds"] and delta == season


@pytest.mark.parametrize(
    "tag,value,expect",
    [
        (bf.CHARGES[1], 3, "opposite"),
        (bf.DISCONTINUED, -1, "opposite"),
        (bf.SALES[0], 0, "small"),
        (bf.SALES[0], 3, "matched"),
    ],
)
def test_component_sign_materiality_and_conflicts(tag, value, expect):
    record = bf.BaseFiling.model_validate(RECORDS["WSC"]).model_copy(update={"facts": {tag: D(value)}})
    base = BASE.model_copy(update=dict(shares=D(10), revenue=D(100)))
    _, impacts = cb.components(record, base)
    assert cb.match(D("-.2"), record, impacts)[0] == expect
    assert cb.match(D("-.2"), record, {bf.CHARGES[0]: D(-1), bf.SALES[0]: D(1)}) == ("mixed", None, D(0))


def test_bridge_is_exact_and_expense_ratio_uses_the_opposite_sign():
    base = quarter("Q2", 0, 5, 15)
    prior = quarter("Q2", 1, 12, 22).model_copy(update={"gross": D(66)})
    b = sb.bridge(WSC.model_copy(update={"quarters": [prior, base]}), base)
    assert b["contributions"] == dict(gross="0.04", expense="-0.11", other="0")
    assert sum(map(D, b["contributions"].values())) == D(b["net_change"]) == D("-.07")
    assert b["largest"] == "expense" and b["reference"]["period_end"] == prior.end.isoformat()


def test_wsc_filing_changes_result_once_and_is_not_required():
    plain = rb.run(batch(base_filings={}), AT)["cases"]["WSC"]
    case = rb.run(batch(), AT)["cases"]["WSC"]
    a = case["baseline"]
    assert plain["eps"] == a["season_only_eps"] == a["adaptive_eps"] == "-0.27444736"
    assert a["seasonality"]["component_binds"]
    assert a["seasonality"]["component"]["kind"] == "impairment"
    assert a["seasonal_eps"] == case["eps"] == a["statistical_eps"] == "-0.15706837"
    assert a["base"]["eps"] == rb.fmt(BASE.eps)
    bad = deepcopy(ATTACHMENTS)
    bad["WSC"]["accession"] = EVENT.accession
    with pytest.raises(EarningsError):
        rb.run(batch(base_filings=bad), AT)


@pytest.mark.parametrize("budget", [0, 1, len(NAMES), 2 * len(NAMES)])
def test_same_actions_zero_budget_replay_and_no_extra_reads(budget, monkeypatch):
    plain = rb.run(batch(baseline_mode="adaptive", additional_budget=budget), AT)
    zero = rb.run(batch(additional_budget=0), AT)
    calls = []
    current = {BOOKS[t]["quarters"][-1]["accession"] for t in NAMES}
    original = rb.seq.signal

    def signal(event, previous, driver):
        if event.accession in current:
            calls.append((event.accession, driver))
        return original(event, previous, driver)

    monkeypatch.setattr(rb.seq, "signal", signal)
    result = rb.run(batch(additional_budget=budget), AT)
    assert len(calls) == len(set(calls)) == result["queries"] == plain["queries"]
    assert result["version"] == "30" and plain["version"] == "29"
    for key in ("steps", "selection", "queries", "failed", "stopped", "fingerprint", "next_action"):
        assert result[key] == plain[key]
    for name, r in result["cases"].items():
        a = r["baseline"]
        assert r["decision"] == plain["cases"][name]["decision"]
        assert a["adaptive_eps"] == plain["cases"][name]["eps"]
        assert r["no_extra"]["eps"] == zero["cases"][name]["eps"]
        assert D(r["eps"]) - D(a["original_eps"]) == D(a["seasonal_delta"])
        assert abs(D(a["seasonal_delta"])) <= abs(D(a["statistical_delta"]))


def test_future_and_unread_values_cannot_affect_audit():
    before = rb.run(batch(additional_budget=0), AT)
    inputs = [deepcopy(BOOKS[k]) for k in NAMES]
    for info in inputs:
        q = info["quarters"][-1]
        q.update(operating_income="-41000", gross="1", net="0", eps="0", income_tax="1", pretax="1")
        day = (AT.date() + timedelta(days=100)).isoformat()
        info["quarters"].append(q | dict(fp="Q2", end=day, filed=day, accession="0000000000-25-987654"))
    assert rb.run(batch(additional_budget=0, snapshots=inputs[::-1]), AT) == before


@pytest.mark.parametrize("policy", ["adaptive", "gain", "stop", "random", "risk", "reserve"])
def test_cannot_mix_with_old_allocation_modes(policy):
    with pytest.raises(ValidationError, match="基準檢查"):
        batch(policy=policy, cost_eps=None, rethink_cost_eps=None)


def test_api_mcp_and_source_checks_are_read_only(tmp_path):
    db = Store(tmp_path / "v30.sqlite")
    rid = db.create(Event(event_text="季節性", research_target="WSC", as_of=AT), Fixture())["report_id"]
    before = db.revision(rid, 1)
    payload = batch().model_dump(mode="json")
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        answer = api.post(path, json=payload)
        assert answer.status_code == 200
        bad = deepcopy(payload)
        bad["base_filings"]["WSC"]["snapshot_sha256"] = "0" * 64
        assert api.post(path, json=bad).status_code == 422
    server = create_server(db, Fixture())

    async def invoke():
        _, result = await server.call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=payload)
        )
        return result

    assert asyncio.run(invoke()) == answer.json() == rb.run(batch(), AT)
    assert db.revision(rid, 1) == before


def test_cpri_exact_supplement_and_filing_date():
    panel = "block1"
    k = "CPRI@2024-06-29"
    books, records, _ = freeze.inputs(panel)
    lock = freeze.frozen(panel)
    _, row, steps, _ = freeze.single((k, books[k], records[k]))
    assert row == lock["cases"][k] and steps == lock["path"][k]
    assert row["binds"] and row["component"] == "ImpairmentOfLongLivedAssetsHeldForUse"
    assert records[k]["facts"][row["component"]] == "20000000"
    _, without, path, _ = freeze.single((k, books[k], None))
    assert path == steps and without["eps"]["seasonal"] == row["eps"]["season_only"]
    assert row["eps"]["seasonal"] != without["eps"]["seasonal"]


def test_disallow_different_filing_and_unsealed_event():
    k = "CPRI@2024-06-29"
    book = data.load("block1")[k]
    cik = book["snapshot"]["cik"]
    info = data.screen_log("block1")[cik]
    spec = next(e for e in info["events"] if e["key"] == k)
    bad = deepcopy(book)
    bad["filing"]["raw_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="digest"):
        data.validate_input(k, bad, info, cik, spec)
    with pytest.raises(ValueError, match="mask"):
        data.validate_input(k, book, info, cik, spec | dict(filed="2024-08-09"))


def test_forbid_invalid_cost_or_unsupported_offset():
    row = data.checked(data.old.read(data.HERE / PANEL / "forecasts.json"))["WSC"]
    with pytest.raises(ValueError):
        score.item("WSC", row, "2025-03-31", [("opex", True)], None)
    with pytest.raises(ValueError):
        score.item("WSC", row | dict(component=None), "2025-03-31", [], None)


@pytest.mark.parametrize(
    "year,fp,allowed",
    [(2019, "Q1", False), (2020, "Q1", True), (2026, "Q2", True), (2027, "Q1", False), (2024, "Q3", False)],
)
def test_prespecified_screen_includes_any_month(year, fp, allowed):
    assert all(data.eligible(date(year, m, 7), fp) == allowed for m in range(1, 13))


@pytest.mark.parametrize("panel", data.BLOCKS)
def test_scores_and_arms_reconcile_for_each_complete_block(panel):
    rows, provenance = score.score(panel)
    report = data.old.read(data.HERE / "summary.json")
    assert report["artifacts"][panel] == provenance
    summary = data.checked(report)[panel]
    assert len(rows) == summary["eligible"]
    valid = [r for r in rows.values() if "actual" in r]
    assert len(valid) == summary["matched"]
    assert len(valid) + summary["missing"] == len(rows)
    assert len({r["cik"] for r in valid}) == summary["issuers"]
    assert sum(r["asks"] for r in rows.values() if "loss" not in r) == summary["unmatched_reads"]
    assert sum(r["failed"] for r in rows.values()) == summary["failed"]
    assert D(summary["total_cost_eps"]) == sum(r["asks"] for r in rows.values()) * D(".01")
    for arm in freeze.ARMS:
        errors = [abs(D(r["eps"][arm]) - D(r["actual"])) for r in valid]
        assert rb.fmt(mean(errors)) == summary["mae"][arm]
    for control in ["statistical", "adaptive"]:
        pair = summary["seasonal_minus"][control]
        assert pair["better"] + pair["worse"] + pair["same"] == len(valid)
        assert pair["changed"] == sum(r["eps"][control] != r["eps"]["seasonal"] for r in valid)
    with pytest.raises(ValueError, match="Repeated"):
        score.summarize(valid + valid[:1])


def test_study_source_and_target_guards():
    panel = "block1"
    lock = freeze.frozen(panel)
    labels = data.old.read(data.HERE / panel / "outcomes.json")
    with pytest.raises(ValueError, match="predictions"):
        outcomes.validate(panel, lock, labels | dict(forecast="x"))
    for field in ["raw_sha256", "source", "cik"]:
        modified = deepcopy(labels)
        next(v for v in modified["cases"].values() if v["status"] == "matched")[field] = ""
        modified["fingerprint"] = data.digest(modified["cases"])
        with pytest.raises(ValueError):
            outcomes.validate(panel, lock, modified)
    modified = deepcopy(labels)
    target = next(v for v in modified["cases"].values() if v["status"] == "matched")["quarter"]
    target["fp"] = "Q1"
    modified["fingerprint"] = data.digest(modified["cases"])
    with pytest.raises(ValueError, match="subsequent"):
        outcomes.validate(panel, lock, modified)


def test_union_has_no_duplicate_companies_and_cluster_deletion_is_exact():
    blocks = [data.screen_log(p) for p in data.BLOCKS]
    assert len(set(blocks[0]) | set(blocks[1])) == 960
    summary = data.checked(data.old.read(data.HERE / "summary.json"))
    primary = summary["primary"]
    for name in ("eligible", "issuers", "matched", "extra", "matched_tags", "binding"):
        assert primary[name] == sum(summary[p][name] for p in data.BLOCKS)
    rows = [r for p in data.BLOCKS for r in score.score(p)[0].values() if "loss" in r]
    for arm in ["statistical", "adaptive"]:
        pair = primary["seasonal_minus"][arm]
        if pair["influence"]:
            dropped = pair["influence"]
            kept = [D(r["loss"]["seasonal"]) - D(r["loss"][arm]) for r in rows if r["cik"] != dropped["cik"]]
            assert dropped["omit_delta"] == rb.fmt(mean(kept))


def test_reproducible_ledger_chart_and_example():
    from research.industry.forecast.v30 import cases, chart

    assert chart.render() == (data.HERE / "comparison.svg").read_text()
    assert cases.render() == (data.HERE / "changes.md").read_text()
    for name, row in cases.example().items():
        assert data.old.read(data.HERE / name) == row


@pytest.mark.parametrize(
    "body",
    [
        b'{"entityName":"Example","facts":{}}',
        b'{"cik":123,"facts":{}}',
        b'{"cik":456,"facts":[]}',
        b'{"cik":456}',
        b"Temporarily unavailable",
        b"[]",
    ],
)
def test_missing_or_inconsistent_source_never_enters_screen(tmp_path, body):
    cik = "0000000456"
    (tmp_path / (cik + ".json")).write_bytes(body)
    _, row, inputs = data.screen_one((tmp_path, cik, "EXAMPLE", None))
    assert row["status"] == "unavailable" and row["events"] == [] and inputs == {}


def test_acquisition_reproduces_same_cohort_without_reassigning_attempts():
    from research.industry.forecast.v30 import acquisition

    saved = data.old.read(data.HERE / "acquisition.json")
    assert saved == acquisition.report()
    main = data.checked(data.old.read(data.HERE / "summary.json"))
    for key, subset in data.checked(saved).items():
        original = main[key]
        assert subset["attempts"] == original["extra"]
        assert subset["unmatched_attempts"] == original["unmatched_reads"]
        assert subset["matched"] == original["matched"]
        for arm in ("statistical", "adaptive", "seasonal"):
            assert subset[arm]["mae"]["paid"] == original["mae"][arm]
            if key == "primary":
                assert subset[arm]["mae"]["free"] == original["no_extra"]["mae"][arm]
            pair = subset[arm]["paid_minus_free"]
            assert pair["better"] + pair["same"] + pair["worse"] == original["matched"]
            assert pair["changed"] <= subset["matched_with_attempts"]


def test_acquisition_counts_unmatched_reads_and_rejects_paid_effects_without_reads():
    from research.industry.forecast.v30 import acquisition

    eps = dict(original="1", statistical="0.75", adaptive="1", seasonal="0.85")
    paid = dict(statistical="0.25", adaptive="0", seasonal="0.15")
    free = dict(statistical="0.75", adaptive="0.5", seasonal="0.65")
    row = dict(cik="1", issuer="X", eps=eps, no_extra="0.5", asks=1, loss=paid, actual="1", fallback=free)
    result = acquisition.contrast([row, dict(asks=2)])
    assert result["seasonal"]["paid_minus_free"]["delta"] == "-0.5"
    assert (result["matched"], result["attempts"], result["unmatched_attempts"]) == (1, 3, 2)
    with pytest.raises(ValueError, match="without additional"):
        acquisition.contrast([dict(row, asks=0)])
    with pytest.raises(ValueError, match="Inconsistent free"):
        acquisition.contrast([dict(row, fallback=paid)])
    with pytest.raises(ValueError, match="No matched"):
        acquisition.contrast([dict(asks=2)])
