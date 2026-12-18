"""V33 planning, data timing, budget accounting and the independent order audit."""

import asyncio
from collections import Counter
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D
from statistics import mean

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v27.lock import checked, digest, fmt
from research.industry.forecast.v33 import data, diagnostics, examples, freeze, outcomes, score
from research_app import multistep_voi as plan
from research_app import order_audit as order
from research_app import risk_budget as rb
from research_app import voi_calibration as voi
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store

SWAP = "TSEOQ@2023-06-30"
START, DECLINE, FAIL = examples.EXAMPLES
PRICE = D(".01")


@pytest.fixture(scope="module")
def books():
    return {k: book["snapshot"] for p in data.BLOCKS for k, book in data.inputs(p).items()}


def request(books, *keys, cap=2, **overrides):
    snaps = [rb.Snapshot.model_validate(books[k]) for k in keys]
    args = dict(
        snapshots=snaps,
        pool=freeze.peers(),
        additional_budget=cap,
        policy="think_or_ask",
        baseline_mode="seasonal",
        compare_reuse=True,
        acquisition_guard="multistep",
    )
    return rb.Batch(**(args | overrides)), max(q.quarters[-1].published for q in snaps)


def run(books, *keys, **args):
    return rb.run(*request(books, *keys, **args))


def test_index_uses_historical_prefix_only():
    rows = deepcopy(voi.archive()[:30])
    expected = plan.transitions(rows, D(0))
    assert any(m for g in expected.values() for f, i, m in g)
    for r in rows:
        r["y"] = "forbidden"
        for path in r["paths"]:
            path[5] = None
            if path[0]:
                path[3] = not path[3]
    assert plan.transitions(rows, D(0)) == expected


def test_empty_prefix_and_failure_are_zero_opportunities():
    row = dict(
        filed="2023-01-01",
        cik="x",
        unit="10",
        paths=[
            ["", "opex", ".11", False, ["0", "1", ".1"], None],
            ["", "tax_rate", "0", True, ["0", "1", ".1"], None],
        ],
    )
    assert plan.transitions([row], D(0)) == {
        (field, band): (("2023-01-01", "x", ()),)
        for field, band in [("opex", "small"), ("tax_rate", "nonpositive")]
    }
    assert ("opex", "large") in plan.transitions([row], D(".1"))


def test_every_first_branch_is_counted_including_missing():
    groups = plan.menu_index(D(0))
    assert sum(len(g) for g in groups.values()) == 4200
    assert sum(len(m) for g in groups.values() for f, i, m in g) == 6514
    assert all(k[0] == 2 and k[1] != field for (field, band), g in groups.items() for f, i, m in g for k in m)
    assert all(list(g) == sorted(g) for g in groups.values())


def test_positive_part_inside_each_menu_with_cost_once_and_zero_for_no_options():
    # Each firm has a high option .05, a sub-price option and a missing menu.
    entries = sorted(("2023-01-01", str(i), m) for i in range(12) for m in (("hi", "low"), ("low",), ()))
    values = {"hi": D(".05"), "low": D(".009")}
    s = plan.option(entries, cik="X", cutoff="2024-01-01", cost=PRICE, estimate=values.__getitem__)
    assert s["issuers"] == 12 and s["paths"] == 36 and s["available"] == 24 and s["positive"] == 12
    assert s["value_eps"] == "0.005"


@pytest.mark.parametrize("n", [0, 1, 11, 12, 15])
def test_support_time_boundary_issuer_mean_and_same_company(n):
    base = [("2022-01-01", str(i), ("known",)) for i in range(n)]
    if n:
        base += [("2022-01-01", "0", ("known",))] * 20
    excluded = [
        ("2022-01-02", "X", ("never",)),
        ("2023-01-01", "Y", ("never",)),
        ("2024-01-01", "Y", ("never",)),
    ]
    s = plan.option(
        sorted(base + excluded),
        cik="X",
        cutoff="2023-01-01",
        cost=PRICE,
        estimate={"known": D(".03")}.__getitem__,
    )
    assert s["issuers"] == n and s["supported"] == (n >= 12)
    assert s["latest_filed"] == ("2022-01-01" if n else None)
    assert s["value_eps"] == (fmt(D(".02") * n / (n + 20)) if n >= 12 else "0")


def test_strict_equality_to_price_has_no_bonus():
    entries = [("2020-01-01", str(i), ("Q",)) for i in range(12)]
    s = plan.option(entries, cik="X", cutoff="2022-01-01", cost=PRICE, estimate=lambda _: PRICE)
    assert s["positive"] == 0 and s["value_eps"] == "0"


def test_forecast_ties_preserve_v32_and_common_subsidy_does_not_force_a_swap(monkeypatch):
    cells = {k: [("2022-01-01", str(i), D(v)) for i in range(12)] for k, v in (("A", ".08"), ("B", ".16"))}
    groups = {(f, "small"): [("2022-01-01", str(i), (f,)) for i in range(12)] for f in ("A", "B")}
    monkeypatch.setattr(voi, "index", lambda *a: cells)
    monkeypatch.setattr(plan, "menu_index", lambda *a: groups)

    def candidate(field, value):
        return dict(
            driver=field,
            calibration=dict(
                value_eps=value,
                band="small",
                stage=1,
                cutoff="2023-01-01",
                issuers=12,
                paths=12,
                supported=True,
                latest_filed="2022-01-01",
            ),
        )

    kwargs = dict(cik="X", cutoff="2023-01-01", scale=D(1), mode="seasonal", cost=PRICE, rethink_cost=D(0))
    menu = [candidate("A", ".02125"), candidate("B", ".01")]
    equal = plan.plan(menu, **kwargs)
    assert equal[0]["total_value_eps"] == equal[1]["total_value_eps"] and equal[0]["driver"] == "A"
    menu[0]["calibration"]["value_eps"] = ".02"
    ranked = plan.plan(menu, **kwargs)
    common = plan.plan(menu, **kwargs, common_bonus=True)
    assert ranked[0]["driver"] == "B" and common[0]["driver"] == "A"
    assert ranked[0]["credit_eps"] == "0.01875" and ranked[0]["surplus_eps"] == "0.01875"
    assert "continuation" not in menu[0]
    menu[0]["calibration"]["stage"] = 2
    with pytest.raises(ValueError, match="first-stage"):
        plan.plan(menu, **kwargs)


@pytest.mark.parametrize("policy", ["gain", "reserve", "risk", "random", "stop", "adaptive"])
def test_public_controls_require_joint_policy(books, policy):
    opts = dict(policy=policy, baseline_mode="unchanged", compare_reuse=False, cap=1)
    with pytest.raises(ValidationError):
        request(books, START, **opts)
    with pytest.raises(ValidationError):
        request(books, START, **opts, acquisition_guard="off", audit_order=True)


@pytest.mark.parametrize("key", [START, SWAP, FAIL])
@pytest.mark.parametrize("cap", [0, 1])
def test_one_remaining_slot_uses_v32_without_loading_transitions(books, key, cap, monkeypatch):
    monkeypatch.setattr(plan, "menu_index", lambda *a: pytest.fail("Lookahead with no second slot"))
    one = run(books, key, cap=cap)
    cal = run(books, key, cap=cap, acquisition_guard="calibrated")
    for field in ("steps", "cases", "allocated", "next_action", "stopped", "guard_fingerprint"):
        assert one[field] == cal[field]
    assert one["allocated"] <= cap and one["version"] == "33" and one["planned_first"] == 0


@pytest.mark.parametrize("mode", ["unchanged", "seasonal", "tagged", "adaptive", "statistical"])
def test_single_and_multistep_do_not_subtract_opportunity_or_cost_twice(books, mode):
    result = run(books, SWAP, baseline_mode=mode, compare_reuse=mode != "unchanged", rethink_cost_eps=".01")
    for row in result["cases"]["TSEOQ"]["candidates"]:
        assert D(row["credit_eps"]) >= 0
        assert D(row["surplus_eps"]) == D(row["calibration"]["value_eps"]) + D(row["credit_eps"]) - PRICE
        assert row["continuation"]["latest_filed"] < row["calibration"]["cutoff"]
    assert all("continuation" not in c for s in result["steps"] for c in s["next_candidates"])


def test_requested_order_audit_never_reads_event_twice(books, monkeypatch):
    plain = run(books, SWAP)
    calls = []
    signal = rb.seq.signal

    def spy(event, prev, key):
        if event.accession == books[SWAP]["quarters"][-1]["accession"]:
            calls.append(key)
        return signal(event, prev, key)

    monkeypatch.setattr(rb.seq, "signal", spy)
    audit = run(books, SWAP, audit_order=True)
    assert calls == ["revenue", "gross_margin", "opex"]
    check = audit["cases"]["TSEOQ"].pop("order_audit")
    assert plain == audit and "order_checks" not in plain
    assert check == dict(
        status="ok",
        pair=["gross_margin", "opex"],
        forward="-5.92719638",
        reverse="-6.97819785",
        symmetric="-6.45269711",
        difference="-1.05100147",
    )
    old = run(books, SWAP, audit_order=True, acquisition_guard="calibrated")
    back = old["cases"]["TSEOQ"]["order_audit"]
    assert back["forward"] == check["reverse"] and back["symmetric"] == check["symmetric"]
    assert plain["switched_first"] == 1 and plain["steps"][0]["v32_rank"] == 2


def test_future_and_unpaid_fields_do_not_enter_first_decision(books, monkeypatch):
    orig = run(books, START)
    event = deepcopy(books[START])
    last = event["quarters"][-1]
    last.update(gross="1", operating_income="-10", net="1", eps="0", income_tax="1", pretax="1")
    batch, at = request(books, START)
    day = (at.date() + timedelta(days=90)).isoformat()
    event["quarters"].append(last | dict(fp="Q2", end=day, filed=day, accession="0000000000-26-987654"))
    changed = rb.run(request({START: event}, START)[0], at)
    assert changed["cases"]["ACCH"]["candidates"] == orig["cases"]["ACCH"]["candidates"]
    assert changed["steps"][0]["driver"] == orig["steps"][0]["driver"]
    monkeypatch.setattr(rb, "attempt", lambda *a: pytest.fail("Declined bid touched the reader"))
    stopped = run(books, START, cost_eps="99", audit_order=True)
    assert stopped["queries"] == 1 and stopped["allocated"] == 0
    assert stopped["cases"]["ACCH"]["order_audit"]["status"] == "needs_two"


WMK = "WMK@2026-06-27"
JUNE = "TSEOQ@2026-06-30"


@pytest.fixture
def first_field_unavailable(books, monkeypatch):
    signal = rb.seq.signal
    accession = books[WMK]["quarters"][-1]["accession"]

    def missing(event, previous, key):
        if event.accession == accession and key == "gross_margin":
            return None, {}
        return signal(event, previous, key)

    monkeypatch.setattr(rb.seq, "signal", missing)


def test_releases_unused_slot_and_no_overdraft_after_failed_first(books, first_field_unavailable):
    # Same-season batch. A failure consumes one slot, leaving no room for a second-only opportunity.
    r = run(books, WMK, DECLINE, audit_order=True)
    assert r["allocated"] == r["failed"] == r["unused"] == 1
    assert r["steps"][0]["issuer"] == "WMK" and not r["steps"][0]["next_candidates"]
    assert r["cases"]["WMK"]["order_audit"]["status"] == "needs_two"
    assert "credit_eps" not in r["cases"]["ACCH"]["candidates"][0]
    assert r["next_action"]["issuer"] == "ACCH" and D(r["next_action"]["surplus_eps"]) <= 0


def test_released_slot_can_be_spent_by_another_issuer(books, first_field_unavailable):
    r = run(books, WMK, JUNE)
    assert [s["issuer"] for s in r["steps"]] == ["WMK", "TSEOQ"]
    assert r["failed"] == 1 and r["unused"] == 0
    assert "credit_eps" not in r["steps"][1]


def test_realized_second_bid_can_decline_after_positive_credit(books):
    r = run(books, DECLINE)
    assert r["unused"] == 1 and D(r["steps"][0]["credit_eps"]) > 0
    assert D(r["steps"][0]["next_candidates"][0]["surplus_eps"]) <= 0
    assert r["cases"]["ACCH"]["decision"]["action"] == "rethink"


def test_batch_cannot_use_a_stale_snapshot(books):
    with pytest.raises(rb.EarningsError, match="快照可能過期"):
        run(books, FAIL, START)


def test_paired_slots_are_reserved_only_for_a_positive_actual_second_bid(books):
    r = run(books, JUNE, WMK, cap=3)
    assert [x["issuer"] for x in r["steps"]] == ["WMK", "WMK", "TSEOQ"]
    assert r["steps"][-1]["driver"] == "opex" and "credit_eps" not in r["steps"][-1]
    assert r["allocated"] == 3 and r["planned_first"] == 1


def test_analytic_order_identity_and_infeasible_reverse():
    def project(d):
        return sum(d.values())

    x = order.reverse_pair(D(1), dict(A=D(2), B=D(10)), project)
    assert D(x["reverse"]) - D(x["forward"]) == D(2)
    assert order.adjusted(x, D(".5"))["symmetric"] == "8.25"
    assert order.reverse_pair(D(1), dict(A=2, B=10), lambda d: None if list(d) == ["B"] else D(0)) is None
    with pytest.raises(ValueError):
        order.reverse_pair(D(0), {"A": D(0)}, project)


def test_mcp_rest_and_local_are_identical(books, tmp_path):
    batch, at = request(books, SWAP, audit_order=True)
    db = Store(tmp_path / "v33.db")
    rid = db.create(Event(event_text="測試追問的效益", research_target="TSEOQ", as_of=at), Fixture())[
        "report_id"
    ]
    before = db.revision(rid, 1)
    body = batch.model_dump(mode="json")
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        rest = api.post(path, json=body)
        assert rest.status_code == 200
        for invalid in (dict(audit_order=1), dict(acquisition_guard="common")):
            assert api.post(path, json=body | invalid).status_code == 422

    async def invoke():
        _, result = await create_server(db, Fixture()).call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=body)
        )
        return result

    assert asyncio.run(invoke()) == rest.json() == rb.run(batch, at)
    assert before == db.revision(rid, 1)


@pytest.fixture(scope="module")
def panels():
    items = {}
    for p in data.BLOCKS:
        lock = freeze.frozen(p)
        targets, source = outcomes.actual(p, lock)
        items[p] = (lock, targets, source)
    return items


def test_roster_sources_and_overlap(panels):
    roster = data.roster()
    assert [len(rows) for rows in roster.values()] == [600, 600]
    assert set(roster["block1"]).isdisjoint(roster["block2"])
    assert set().union(*roster.values()).isdisjoint(r["cik"] for r in voi.archive())
    summary = data.old.read(data.HERE / "summary.json")
    for p, (lock, targets, source) in panels.items():
        assert summary["sources"][p] == dict(forecasts=digest(lock), outcomes=source)
        assert all(lock["cases"][k]["filed"] < y.filed.isoformat() for k, y in targets.items())


@pytest.mark.parametrize("change", ["cutoff", "credit", "rank", "second", "last", "issuer"])
def test_invalid_seal_is_rejected(panels, books, change):
    row = deepcopy(panels["block2"][0]["cases"][SWAP])
    top = row["menu"][0]
    if change == "cutoff":
        top["latest_filed"] = row["filed"]
    if change == "credit":
        top["credit"] = "-0.1"
    if change == "rank":
        top["rank"] = 0
    if change == "second":
        row["second"][0][1] = "0.01"
    if change == "last":
        row["last"]["v30"]["asks"] = [["opex", True], ["opex", True]]
    if change == "issuer":
        row["cik"] = "0000000000"
    with pytest.raises(ValueError):
        freeze.validate(dict(snapshot=books[SWAP]), row)


@pytest.mark.parametrize("arm", freeze.ARMS)
def test_recompute_both_cost_measures_from_sealed_forecasts(arm, panels):
    primary = checked(data.old.read(data.HERE / "summary.json"))["primary"]
    trace = checked(data.old.read(data.HERE / "queue.json"))
    for capped in (True, False):
        errors = []
        reads = unmatched = failures = 0
        for p, (lock, targets, source) in panels.items():
            left = len(lock["cases"]) // 5 if capped else 2 * len(lock["cases"])
            for key, row in sorted(
                lock["cases"].items(), key=lambda pair: (pair[1]["filed"], pair[1]["cik"], pair[0])
            ):
                if not left or arm == "free":
                    chosen = dict(eps=row["free"], asks=[])
                elif left == 1:
                    chosen = row["last"][arm] if arm in ("v30", "v31") else row["arms"]["one"]
                else:
                    chosen = row["arms"][arm]
                attempts = len(chosen["asks"])
                if capped and arm != "free":
                    assert trace[p + "/" + key]["slots"][arm] == attempts
                reads += attempts
                left -= attempts
                assert left >= 0
                failures += sum(not ok for _, ok in chosen["asks"])
                if key in targets:
                    errors.append(abs(D(chosen["eps"]) - targets[key].eps))
                else:
                    unmatched += attempts
        stats = (primary["queue"] if capped else primary)["arms"][arm]
        assert len(errors) == 112
        assert (reads, unmatched, failures) == (
            stats["attempts"],
            stats["unmatched_attempts"],
            stats["failed"],
        )
        assert fmt(mean(errors)) == stats["mae"]
        assert fmt((sum(errors) + PRICE * reads) / len(errors)) == stats["objective"]


@pytest.mark.parametrize("cap", [0, 1, 2, 7, 22])
def test_queue_is_insertion_invariant_and_uses_actual_remaining_slots(cap, panels):
    rows = panels["block2"][0]["cases"]
    q = score.queue(rows, cap)
    assert list(q.items()) == list(score.queue(dict(reversed(list(rows.items()))), cap).items())
    for a in freeze.ARMS[:-1]:
        assert sum(len(x["arms"][a]["asks"]) for x in q.values()) <= cap
    with pytest.raises(ValueError):
        score.queue(rows, -1)


def test_order_replay_resolves_only_three_swaps(panels):
    audit = data.old.read(data.HERE / "order.json")
    assert audit["study"] == digest(data.old.read(data.HERE / "summary.json"))
    pairs = checked(audit)
    assert not audit["unavailable"]
    changes = Counter()
    for p, (lock, targets, _) in panels.items():
        for key, r in lock["cases"].items():
            a, b = r["arms"]["v32"], r["arms"]["v33"]
            if a == b:
                continue
            if not a["asks"]:
                changes["start"] += 1
                continue
            changes["order"] += 1
            assert a["asks"] == list(reversed(b["asks"]))
            pair = pairs[p + "/" + key]
            assert pair["v33"]["forward"] == pair["v32"]["reverse"] == b["eps"]
            assert pair["v32"]["forward"] == pair["v33"]["reverse"] == a["eps"]
            assert pair["v33"]["symmetric"] == pair["v32"]["symmetric"]
    assert changes == dict(start=10, order=3)
    assert D(audit["v33_minus_v32"]["objective"]) > 0


def test_reconstruct_all_continuation_errors_and_selected_paths(panels):
    report = data.old.read(data.HERE / "options.json")
    options = checked(report)
    evidence = report["summary"]["primary"]
    predicted, zero = [], []
    for p, (lock, targets, _) in panels.items():
        for key, y in targets.items():
            sealed = lock["cases"][key]
            cs = options[p + "/" + key]["options"]
            assert len(cs) == 3
            assert [x["predicted"] for x in cs] == [x["credit"] for x in sealed["menu"]]
            predicted.append(mean((D(x["predicted"]) - D(x["realized"])) ** 2 for x in cs))
            zero.append(mean(D(x["realized"]) ** 2 for x in cs))
            for x in cs:
                if x["second"] is None:
                    assert D(x["realized"]) == 0
                for arm in x["selected"]:
                    path = sealed["arms"][arm]
                    net = (
                        abs(D(sealed["free"]) - y.eps)
                        - abs(D(path["eps"]) - y.eps)
                        - PRICE * len(path["asks"])
                    )
                    assert net == D(x["first_gain"]) + D(x["realized"]) - PRICE
    assert len(predicted) == 112 and evidence["all"]["n"] == 336
    assert fmt(mean(predicted)) == evidence["credit_mse"] and fmt(mean(zero)) == evidence["zero_mse"]


def test_forced_second_menu_uses_no_unpaid_outcome():
    row = dict(cik="X", event="2025-10-01", unit="100")
    paths = [
        ["opex", driver, gain, True, ["0", "1", ".01"], None]
        for driver, gain in (("gross_margin", ".2"), ("tax_rate", "0"))
    ]
    selected = diagnostics.choose_second(paths, row)
    for p in paths:
        p[3] = False
        p[5] = ["-200", "10", "30"]
    assert diagnostics.choose_second(paths, row) == selected


def test_documented_examples_figure_and_case_ledger():
    from xml.etree import ElementTree

    from research.industry.forecast.v33 import cases, chart

    for name, book in examples.examples().items():
        assert data.old.read(data.HERE / (name.replace("@", "-") + ".json")) == book
    svg = chart.render()
    assert ElementTree.fromstring(svg).tag.endswith("svg")
    assert svg == (data.HERE / "comparison.svg").read_text(encoding="utf-8")
    assert "98.5%" in svg and "0.66682" in svg
    ledger = cases.render()
    assert ledger == (data.HERE / "changes.md").read_text(encoding="utf-8")
    assert ledger.count("https://www.sec.gov/Archives/") == 26
