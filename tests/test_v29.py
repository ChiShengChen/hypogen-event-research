"""V29 uses only dated prior evidence, on an otherwise identical V27.9 path."""

import asyncio
from collections import Counter
from copy import deepcopy
from datetime import date, timedelta
from decimal import Decimal as D
from statistics import mean

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v29 import data, freeze, outcomes, score
from research_app import comparable_baseline as cb
from research_app import margin_persistence as mp
from research_app import risk_budget as rb
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

NAME = "y2023s2q2"
AT = data.archive.cutoff(NAME)
SOURCE = data.archive.load(NAME)
MHK = rb.Snapshot.model_validate(SOURCE["MHK"])
EVENT, _, BASE, HISTORY = rb.active.context(MHK.quarters, AT, None)
MIDDLE = next(q for q in HISTORY if BASE.end < q.end < EVENT.end)
BOOKS = [SOURCE[k] for k in dict.fromkeys(["MHK", "MKSI", *list(SOURCE)[:5]])]


def batch(**options):
    return rb.Batch(
        **(
            dict(
                snapshots=BOOKS,
                policy="think_or_ask",
                cost_eps="0",
                additional_budget=len(BOOKS),
                baseline_mode="adaptive",
                compare_reuse=True,
            )
            | options
        )
    )


@pytest.mark.parametrize("s", [1, -1])
@pytest.mark.parametrize(
    "net,early,later,status,w",
    [
        (0, 60, 60, "receded", "0"),
        (-2, 40, 40, "receded", "0"),
        (8, -10, 60, "unsupported", "0"),
        (5, 50, 0, "unsupported", "0"),
        (10, 5, 50, "partial", ".395"),
        (8, 50, 5, "partial", ".395"),
        (6, 50, 50, "partial", ".6"),
        (12, 60, 60, "persistent", "1"),
    ],
)
def test_each_support_is_necessary_and_bounded(s, net, early, later, status, w):
    def q(row, income, op):
        return row.model_copy(update={"revenue": D(100), "net": D(s * income), "operating_income": D(s * op)})

    base = q(BASE, 13, early)
    middle = q(MIDDLE, 3 + net, later)
    book = MHK.model_copy(update={"quarters": [base, middle, EVENT]})
    state, move = mp.assess(
        book, EVENT, base, [q(x, 0, 0) for x in HISTORY], (D("-.03"), D(".03")), D(-s * 10)
    )
    assert state["status"] == status and D(state["retained"]) == D(w)
    assert D(move) == -s * 10 * (1 - D(w))
    assert D(state["retained"]) == min(map(D, state["support"].values()))
    assert state["intervening"][0]["source"] == book.source(middle)["source"]
    assert ("高於" if s == 1 else "低於") in state["question"]


@pytest.mark.parametrize(
    "change",
    [
        {"filed": BASE.filed},
        {"filed": EVENT.filed},
        {"filed": EVENT.filed + timedelta(days=1)},
        {"end": BASE.end},
        {"end": EVENT.end},
    ],
)
def test_strictly_between_both_dates_or_midpoint(change):
    book = MHK.model_copy(update={"quarters": [MIDDLE.model_copy(update=change)]})
    state, move = mp.assess(book, EVENT, BASE, HISTORY, (D(0), D(".1")), D(7))
    assert state["status"] == "unknown" and not state["intervening"]
    assert D(move) == D("3.5") and "support" not in state


def test_no_trigger_or_short_history_preserves_forecast():
    small = MHK.model_copy(update={"quarters": [HISTORY[0], BASE, EVENT]})
    inside = BASE.model_copy(update={"net": BASE.revenue * D(".1")})
    for b, base, expected in [(small, BASE, "history"), (MHK, inside, "inside")]:
        result = cb.check(b, EVENT, base, None, adaptive=True)
        assert result["persistence"]["status"] == expected
        assert result["persistence"]["retained"] is None and result["adaptive_delta"] == "0"


@pytest.mark.parametrize("cap", [0, 1, len(BOOKS), 2 * len(BOOKS)])
def test_no_extra_matches_independent_run_and_no_hidden_costs(cap):
    control = rb.run(batch(additional_budget=0), AT)
    old = rb.run(batch(baseline_mode="statistical", additional_budget=cap), AT)
    current = rb.run(batch(additional_budget=cap), AT)
    assert current["version"] == "29" and old["version"] == "28"
    for field in ("steps", "selection", "queries", "failed", "stopped", "fingerprint", "next_action"):
        assert current[field] == old[field]
    if cap:
        assert current["allocated"] > 0
    for k, r in current["cases"].items():
        a = r["baseline"]
        assert r["decision"] == old["cases"][k]["decision"]
        assert a["statistical_eps"] == old["cases"][k]["eps"]
        assert r["no_extra"]["eps"] == control["cases"][k]["eps"]
        assert D(r["eps"]) - D(a["original_eps"]) == D(a["adaptive_delta"])
        assert abs(D(a["adaptive_delta"])) <= abs(D(a["statistical_delta"]))
    state = current["cases"]["MHK"]["baseline"]["persistence"]
    assert state["status"] == "partial" and D(state["retained"]) == D(".08508351")


def test_unread_event_values_and_future_filings_do_not_reach_the_selector():
    before = rb.run(batch(additional_budget=0), AT)
    modified = deepcopy(BOOKS)
    for raw in modified:
        q = raw["quarters"][-1]
        q.update(operating_income="-5000000", gross="0", net="0", eps="0", pretax="124", income_tax="57")
        future = (AT.date() + timedelta(days=100)).isoformat()
        raw["quarters"].append(q | dict(fp="Q3", end=future, filed=future, accession="0000000000-23-987654"))
    assert rb.run(batch(snapshots=modified[::-1], additional_budget=0), AT) == before


def test_mcp_and_rest_share_an_immutable_revision(tmp_path):
    db = Store(tmp_path / "v29.sqlite")
    rid = db.create(Event(event_text="檢查延續幅度", research_target="MHK", as_of=AT), Fixture())["report_id"]
    before = db.revision(rid, 1)
    payload = batch().model_dump(mode="json")
    endpoint = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        resp = api.post(endpoint, json=payload)
        assert resp.status_code == 200
        assert api.post(endpoint, json=payload | dict(policy="adaptive")).status_code == 422
    server = create_server(db, Fixture())

    async def invoke():
        _, result = await server.call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=payload)
        )
        return result

    assert asyncio.run(invoke()) == resp.json() == rb.run(batch(), AT)
    assert db.revision(rid, 1) == before


@pytest.mark.parametrize("policy", ["adaptive", "stop", "gain", "reserve", "random", "risk"])
def test_requires_think_or_ask(policy):
    with pytest.raises(ValidationError):
        batch(policy=policy, cost_eps=None)


@pytest.mark.parametrize(
    "fp,mo,day,expect",
    [
        ("Q1", 3, 14, True),
        ("Q1", 3, 15, False),
        ("Q1", 4, 15, False),
        ("Q1", 4, 16, True),
        ("Q2", 6, 14, True),
        ("Q2", 6, 15, False),
        ("Q2", 7, 15, False),
        ("Q2", 7, 16, True),
        ("Q3", 1, 1, False),
    ],
)
def test_date_windows(fp, mo, day, expect):
    assert data.off_calendar(date(2022, mo, day), fp) == expect
    assert not data.off_calendar(date(2021, mo, day), fp)
    assert not data.off_calendar(date(2027, mo, day), fp)


def test_candidate_selection_reads_metadata_only_and_keeps_first_filing():
    import json

    q = dict(form="10-Q", fp="Q2", start="2024-02-01", end="2024-04-30", filed="2024-05-17", accn="a")
    later = q | dict(filed="2024-05-18", accn="b", val=-10000)
    records = [later, q, q | dict(start="2023-11-01", filed="2024-05-01"), q | dict(form="10-Q/A")]
    blob = {"facts": {"us-gaap": {data.EPS: {"units": {"USD/shares": records}}}}}
    assert data.candidates(json.dumps(blob).encode()) == [(date(2024, 4, 30), date(2024, 5, 17), "a", "Q2")]


def test_missing_targets_and_tampered_records():
    panel = "temporal"
    lock = freeze.frozen(panel)
    raw = data.old.read(outcomes.reference(panel)[0] / "outcomes.json")
    assert len(outcomes.validate(panel, lock, raw)) == 76
    for field in ("source", "cik", "raw_sha256"):
        bad = deepcopy(raw)
        next(v for v in bad["cases"].values() if v["status"] == "matched")[field] = ""
        bad["fingerprint"] = data.digest(bad["cases"])
        with pytest.raises(ValueError):
            outcomes.validate(panel, lock, bad)
    with pytest.raises(ValueError):
        outcomes.validate(panel, lock, raw | dict(forecast="x"))
    cases = lock["cases"]
    key = next(iter(cases))
    with pytest.raises(ValueError):
        score.paths("calendar", {key: cases[key]}, {})


@pytest.mark.parametrize("panel", freeze.EVAL)
def test_recompute_eligible_and_matched_arms(panel):
    rows, provenance = score.score(panel)
    stored = data.old.read(data.HERE / "summary.json")
    summary = data.checked(stored)[panel]
    assert stored["artifacts"][panel] == provenance
    valid = [r for r in rows.values() if "actual" in r]
    assert len(rows) == summary["eligible"] and len(valid) == summary["matched"]
    assert sum(r["extra"] for r in rows.values() if "actual" not in r) == summary["unmatched_reads"]
    for name in freeze.ARMS:
        assert rb.fmt(mean(abs(D(r["eps"][name]) - D(r["actual"])) for r in valid)) == summary["mae"][name]
    pair = summary["adaptive_minus"]["statistical"]
    assert pair["better"] + pair["worse"] + pair["same"] == len(valid)
    assert summary["margin"]["n"] == sum(r["retained"] is not None for r in valid)
    with pytest.raises(ValueError, match="Duplicate"):
        score.summarize(valid + valid[:1])


def test_replay_smg_on_its_filing_date_and_change_no_decisions():
    key = "SMG@2023-04-01"
    lock = freeze.frozen("calendar")
    _, packed, path, _ = freeze.single((key, data.calendar()[key]))
    assert lock["path"][key] == path
    assert lock["cases"][key] == packed
    assert packed["status"] == "partial" and packed["retained"] == "0.26924394"


def test_changed_cases_cover_all_arms_and_explain_concentration():
    summary = data.checked(data.old.read(data.HERE / "summary.json"))
    changed = data.checked(data.old.read(data.HERE / "changed.json"))
    totals = Counter()
    for k, r in changed.items():
        panel = k.split("/")[0]
        group = "calendar" if panel == "calendar" else "transfer" if panel in data.TRANSFER else "development"
        assert r["eps"]["adaptive"] != r["eps"]["statistical"]
        if "loss" in r:
            totals[group] += 1
            assert 0 <= D(r["margin"]["fraction"]) <= 1
    for k, n in totals.items():
        pair = summary[k]["adaptive_minus"]["statistical"]
        assert pair["changed"] == n
        assert pair["ci95"][0] < 0 < pair["ci95"][1]
        assert D(pair["influence"]["omit_delta"]) * D(pair["delta"]) < 0
    assert totals == {"calendar": 18, "transfer": 5, "development": 26}


def test_diagnostics_and_figure_reproduce_all_issuer_deletions():
    from research.industry.forecast.v29 import chart, diagnostics

    report = diagnostics.report()
    assert report == data.old.read(data.HERE / "diagnostics.json")
    for panel, counterexample in [("calendar", "0000825542"), ("transfer", "0001370946")]:
        result = report["cases"][panel]
        assert sum(result["joint"].values()) == result["changes"]
        assert result["sign_flips"] == [counterexample]
        assert result["v28_minus_original"]["ci95"][1] < 0
    assert chart.render() == (data.HERE / "comparison.svg").read_text(encoding="utf-8")
