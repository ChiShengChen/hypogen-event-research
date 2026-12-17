"""Pre-read downside, protected event fields, global allocation and paired evaluation."""

import asyncio
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v27.lock import digest
from research.industry.forecast.v31 import data, examples, freeze, score
from research_app import acquisition_guard as guard
from research_app import risk_budget as rb
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store


@pytest.fixture(scope="module")
def books():
    return data.inputs("dev1")


def request(item, **overrides):
    snapshot = rb.Snapshot.model_validate(item["snapshot"])
    args = dict(
        snapshots=[snapshot],
        pool=freeze.peers(),
        additional_budget=2,
        policy="think_or_ask",
        baseline_mode="seasonal",
        compare_reuse=True,
        acquisition_guard="downside",
    )
    return rb.Batch(**(args | overrides)), snapshot.quarters[-1].published


def test_weighted_tail_includes_part_of_boundary_and_zeros():
    # Harm per unit 1 and 1/2 have mass 0.1 and 0.3. Only 0.1 of the latter enters.
    samples = [(i, D(0), D("2"), D(w)) for i, w in enumerate([".1", ".3", ".6"])]
    result = guard.downside(samples, [D(0)] * 3, [D(0)] * 3, [D(4), D(2), D(0)], D(10))
    assert result == dict(tail_eps="7.5", penalty_eps="1.5", history=3, missing=0, worse=2, worse_mass="0.4")


@pytest.mark.parametrize("free, expected", [(0, "0"), (1, "2"), (2, "0")])
def test_missing_attempt_keeps_prefix_not_the_fallback(free, expected):
    stats = guard.downside([(0, D(1), D(1), D(1))], [D(0)], [D(free)], [None], D(10))
    assert stats["missing"] == 1 and stats["penalty_eps"] == expected


def test_wrong_free_prefix_is_rejected():
    with pytest.raises(ValueError, match="Fallback"):
        guard.downside([(0, D(1), D(1), D(1))], [D(0)], [None], [D(2)], D(10))


@pytest.mark.parametrize(
    "paid,weight,expected",
    [(False, "0.5", "3"), (False, "0.75", "3.5"), (True, "0.25", "5"), (True, "0.75", "7")],
)
def test_simulated_rethinking_respects_paid_prefix(paid, weight, expected):
    base = SimpleNamespace(net=D(8), shares=D(4))
    replay = SimpleNamespace(
        rows=[SimpleNamespace(season=SimpleNamespace(base=base))],
        predictions=lambda keys: [D(8 if len(keys) == 2 else 4)],
    )
    observed = ["revenue", "opex"] if paid else ["revenue"]
    before = [D(6 if paid else 4)]
    assert guard.fallback_points(replay, observed, before, dict(action="stop")) == before
    decision = dict(action="rethink", candidate=dict(weight=weight))
    assert guard.fallback_points(replay, observed, before, decision) == [D(expected)]


@pytest.mark.parametrize("policy", ["reserve", "stop", "adaptive", "risk", "gain", "random"])
def test_other_policies_reject_guard(books, policy):
    with pytest.raises(ValidationError, match="查證風險"):
        request(
            books[examples.EXAMPLES[0]],
            policy=policy,
            baseline_mode="unchanged",
            additional_budget=1,
            compare_reuse=False,
        )


@pytest.mark.parametrize("value", [True, None, "on", "risk", 0])
def test_guard_requires_a_named_mode(books, value):
    with pytest.raises(ValidationError):
        request(books[examples.EXAMPLES[0]], acquisition_guard=value)


@pytest.mark.parametrize("name", examples.EXAMPLES)
def test_off_is_identical_to_original_and_zero_budget_is_free(books, name):
    row = books[name]
    batch, at = request(row)
    options = batch.model_dump(exclude={"acquisition_guard"})
    legacy = rb.run(rb.Batch(**options), at)
    assert legacy == rb.run(rb.Batch(**options, acquisition_guard="off"), at)
    assert legacy["version"] == "30" and "acquisition_guard" not in legacy
    assert (
        freeze.pack(legacy) == data.old.read(data.HERE / "dev1/forecasts.json")["cases"][name]["arms"]["v30"]
    )
    zero = rb.run(batch.model_copy(update=dict(additional_budget=0)), at)
    ticker = name.split("@")[0]
    assert zero["queries"] == 1 and zero["steps"] == []
    assert zero["cases"][ticker]["eps"] == legacy["cases"][ticker]["no_extra"]["eps"]


@pytest.mark.parametrize("baseline", ["unchanged", "statistical", "adaptive", "tagged", "seasonal"])
def test_baseline_does_not_change_pre_read_policy(books, baseline):
    payload, at = request(
        books[examples.EXAMPLES[1]], baseline_mode=baseline, compare_reuse=baseline != "unchanged"
    )
    result = rb.run(payload, at)
    assert result["version"] == "31"
    assert [s["driver"] for s in result["steps"]] == ["gross_margin"]
    assert result["steps"][0]["surplus_eps"] == "0.0684073"
    assert result["substituted"] == 1 and result["blocked_bids"] == 1


def test_veto_keeps_original_field_when_alternative_is_better(books):
    item = books[examples.EXAMPLES[1]]
    veto = freeze.product(item, "veto")
    new = freeze.product(item, "v31")
    assert [a["driver"] for a in veto["steps"]] == ["opex"]
    assert new["steps"][0]["driver"] == "gross_margin"
    assert len(new["cases"]["CRI"]["guard_checks"]) == 2
    assert new["cases"]["CRI"]["guard_checks"][1]["blocked"]


def test_declined_attempt_never_accesses_unpaid_values_or_later_filing(books, monkeypatch):
    item = books[examples.EXAMPLES[0]]
    batch, at = request(item)
    calls = []
    signal = rb.seq.signal
    accession = batch.snapshots[0].quarters[-1].accession

    def spy(event, previous, key):
        if event.accession == accession:
            calls.append(key)
        return signal(event, previous, key)

    monkeypatch.setattr(rb.seq, "signal", spy)

    def reject(*args):
        raise AssertionError("Rejected proposal touched a reader")

    monkeypatch.setattr(rb, "attempt", reject)
    result = rb.run(batch, at)
    assert calls == ["revenue"]
    assert result["allocated"] == 0 and result["blocked_bids"] == 1 and result["stopped"] == "alternative"
    row = result["cases"]["WHR"]
    assert row["decision"]["action"] == "rethink" and row["eps"] == "2.33578498"
    q = deepcopy(item["snapshot"])
    e = q["quarters"][-1]
    e.update(operating_income="-10", gross="1", net="0", eps="0", income_tax="1", pretax="1")
    day = (at.date() + timedelta(days=95)).isoformat()
    q["quarters"].append(e | dict(fp="Q3", end=day, filed=day, accession="0000000000-23-987654"))
    assert rb.run(request(item, snapshots=[q])[0], at) == result
    assert calls == ["revenue", "revenue"]


def test_second_read_is_paid_and_not_in_initial_decision(monkeypatch):
    item = data.inputs("block1")["FORR@2024-03-31"]
    log = []
    original = rb.seq.signal

    def spy(event, previous, key):
        if event.accession == item["snapshot"]["quarters"][-1]["accession"]:
            log.append(key)
        return original(event, previous, key)

    monkeypatch.setattr(rb.seq, "signal", spy)
    one = freeze.product(item, "v31", cap=1)
    assert log == ["revenue", "opex"]
    log.clear()
    two = freeze.product(item, "v31")
    assert log == ["revenue", "opex", "gross_margin"]
    assert one["cases"]["FORR"]["candidates"] == two["cases"]["FORR"]["candidates"]
    assert one["next_action"]["driver"] == "gross_margin"
    assert two["steps"][0]["next_candidates"] == one["steps"][0]["next_candidates"]
    assert two["steps"][1]["surplus_eps"] == one["next_action"]["surplus_eps"]
    assert two["cases"]["FORR"]["decision"]["reason"] == "limit"


def test_cross_issuer_ranking_uses_adjusted_surplus_then_cik():
    cards = {"A": dict(cik="02"), "B": dict(cik="01")}
    menus = {
        "A": [dict(gain_eps=".9", adjusted_gain_eps=".09")],
        "B": [dict(gain_eps=".2", adjusted_gain_eps=".08")],
    }
    fallback = {"A": dict(opportunity_eps=".05"), "B": dict(opportunity_eps="0")}
    assert rb.best_action(cards, menus, fallback)["issuer"] == "B"
    fallback["A"]["opportunity_eps"] = ".01"
    assert rb.best_action(cards, menus, fallback)["issuer"] == "B"
    assert rb.best_action(cards, menus)["issuer"] == "A"


def test_strict_tie_does_not_spend(books):
    payload, at = request(books[examples.EXAMPLES[1]], cost_eps="0.0784073")
    result = rb.run(payload, at)
    assert result["next_action"]["surplus_eps"] == "0"
    assert result["allocated"] == 0 and result["blocked_bids"] == 1


def test_guard_response_is_identical_in_rest_mcp_and_offline_run(books, tmp_path):
    payload, at = request(books[examples.EXAMPLES[1]])
    db = Store(tmp_path / "v31.sqlite")
    rid = db.create(Event(event_text="追加查證", research_target="CRI", as_of=at), Fixture())["report_id"]
    before = db.revision(rid, 1)
    body = payload.model_dump(mode="json")
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        response = api.post(path, json=body)
        assert response.status_code == 200
        assert api.post(path, json=body | dict(acquisition_guard="bad")).status_code == 422

    async def invoke():
        _, result = await create_server(db, Fixture()).call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=body)
        )
        return result

    assert asyncio.run(invoke()) == response.json() == rb.run(payload, at)
    assert before == db.revision(rid, 1)


def test_unmatched_charges_enter_cost_but_never_mae():
    rows = [
        dict(cik="1", key="A@1", asks=dict(v31=0, v30=0), loss=dict(v31=D(2), v30=D(1))),
        dict(cik="2", key="B@1", asks=dict(v31=0, v30=2)),
    ]
    results = score.compare(rows, "v30")
    assert results["mae"] == "1" and results["objective"] == "0.98"
    assert results["ci95"]["objective"] == [0.98, 1.0]
    assert 0 < results["ci95"]["draws"] < 10000
    assert results["influence"]["omit_objective"] is None


def test_matching_spend_averages_losses_instead_of_forecasts():
    rows = [
        dict(asks=dict(v30=2, v31=1), loss=dict(v30=D(2), free=D(4), v31=D(1))),
        dict(asks=dict(v30=2, v31=0)),
    ]
    result = score.equal_cost(rows, "v30")
    assert result == dict(
        mixed="v30", probability="0.25", attempts=1, mixed_mae="3.5", other_mae="1", v31_minus_control="-2.5"
    )


@pytest.mark.parametrize("item", ["count", "same", "failed", "illegal", "net", "penalty", "missing", "free"])
def test_forecast_path_tampering(item):
    data_set = data.old.read(data.HERE / "block1/forecasts.json")["cases"]
    row = data_set["FORR@2024-03-31"]
    arm = row["arms"]["v31"]
    if item == "count":
        arm["asks"].append(["tax_rate", True])
    if item == "same":
        arm["asks"][1] = arm["asks"][0]
    if item == "failed":
        arm["asks"][0][1] = False
    if item == "illegal":
        arm["asks"][1][0] = "revenue"
    if item == "net":
        row["checks"][0]["surplus_eps"] = "0"
    if item == "penalty":
        row["checks"][0]["penalty_eps"] = "-1"
    if item == "missing":
        row["checks"].pop()
    if item == "free":
        row["arms"]["veto"]["asks"] = []
    with pytest.raises(ValueError):
        freeze.validate(row)


def test_slates_are_disjoint_and_source_digest_checked():
    panels = data.roster()
    new = {cik for p in panels.values() for cik in p}
    dev = {cik for p in data.prior.BLOCKS for cik in data.prior.screen_log(p)}
    assert len(new) == 1200 and not dev & new
    with pytest.raises(ValueError, match="frozen"):
        data.slates(b"{}")


@pytest.mark.parametrize("panel", data.BLOCKS)
def test_recovered_labels_bound_to_one_masked_forecast(panel):
    from research.industry.forecast.v31 import outcomes

    lock = freeze.frozen(panel)
    labels = data.old.read(data.HERE / panel / "outcomes.json")
    books = data.inputs(panel)
    with pytest.raises(ValueError, match="Changed predictions"):
        outcomes.previous.validate_rows(books, lock, labels | dict(forecast="changed"))
    for key in ["source", "cik", "raw_sha256", "quarter"]:
        altered = deepcopy(labels)
        target = next(x for x in altered["cases"].values() if x["status"] == "matched")
        if key == "quarter":
            target["quarter"]["fp"] = "Q1"
        else:
            target[key] = "changed"
        altered["fingerprint"] = digest(altered["cases"])
        with pytest.raises(ValueError):
            outcomes.previous.validate_rows(books, lock, altered)


def test_frozen_numbers_reconcile_with_attribution():
    from research.industry.forecast.v31 import diagnostics

    summary = data.old.read(data.HERE / "summary.json")
    diagnostic = data.old.read(data.HERE / "diagnostics.json")
    assert diagnostic["study"] == digest(summary)
    for name, blocks in (("primary", data.BLOCKS), ("development", data.DEV)):
        totals = data.checked(summary)[name]
        parts = data.checked(diagnostic)[name]
        for k in ("eligible", "matched", "firms", "issuers", "blocked", "substituted"):
            assert totals[k] == sum(summary["cases"][p][k] for p in blocks)
        actions = parts["by_path"].values()
        assert sum(v["matched"] for v in actions) == totals["matched"]
        pair = totals["v31_minus"]["v30"]
        assert sum(v["better"] for v in actions) == pair["better"]
        assert sum(v["worse"] for v in actions) == pair["worse"]
        n = totals["matched"]
        delta = sum(D(v["missed"]) - D(v["avoided"]) for v in actions)
        assert rb.fmt(delta / n) == pair["mae"]
        assert rb.fmt((delta + score.PRICE * pair["reads"]) / n) == pair["objective"]
        for arm, s in totals["arms"].items():
            assert s["attempts"] == s["paid_cases"] + s["second"] == sum(s["fields"].values())
            assert s["attempts"] == sum(summary["cases"][p]["arms"][arm]["attempts"] for p in blocks)
            if arm != "free":
                t = parts["vs_free"][arm]
                added = D(t["added"]) - D(t["saved"])
                assert abs(added / n - (D(s["mae"]) - D(totals["arms"]["free"]["mae"]))) < D(".000000011")
    assert diagnostics.report() == diagnostic


def test_artifacts_rebuild_offline():
    from research.industry.forecast.v31 import cases, chart

    for name, row in examples.examples().items():
        assert row == data.old.read(data.HERE / (name + ".json"))
    assert cases.render() == (data.HERE / "changes.md").read_text()
    assert chart.render() == (data.HERE / "comparison.svg").read_text()
