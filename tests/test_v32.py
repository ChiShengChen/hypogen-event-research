"""V32 dates, intervention values, decisions, product surfaces and frozen-study accounting."""

import asyncio
from collections import Counter
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal as D
from statistics import mean
from xml.etree import ElementTree

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.industry.forecast.v27.lock import checked, digest, fmt
from research.industry.forecast.v32 import cases, chart, data, examples, freeze, outcomes, score, training
from research_app import risk_budget as rb
from research_app import voi_calibration as voi
from research_app.adapters import Fixture
from research_app.api import create_app
from research_app.mcp_server import create_server
from research_app.schema import Event
from research_app.store import Store


@pytest.fixture(scope="module")
def books():
    return examples.examples() | {"WHR": data.old.read(data.HERE.parent / "v31/WHR.json")}


def request(book, **overrides):
    snap = rb.Snapshot.model_validate(book)
    args = dict(
        snapshots=[snap],
        pool=freeze.peers(),
        additional_budget=2,
        policy="think_or_ask",
        baseline_mode="seasonal",
        compare_reuse=True,
        acquisition_guard="calibrated",
    )
    return rb.Batch(**(args | overrides)), snap.quarters[-1].published


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("-1", "nonpositive"),
        ("0", "nonpositive"),
        ("0.001", "small"),
        ("0.01", "small"),
        ("0.01000001", "large"),
    ],
)
def test_boundaries(raw, expected):
    assert voi.band(D(raw), D(10)) == expected


def test_invalid_sales():
    with pytest.raises(ValueError):
        voi.band(D(1), D(0))


def test_issuer_balancing_time_cutoff_same_issuer_and_minimum():
    entries = [("2020-01-01", str(i), D(".02")) for i in range(11)]
    entries += [("2020-01-02", "0", D("-.02"))] * 3
    entries += [
        ("2020-02-01", "11", D(".01")),
        ("2020-02-02", "self", D(100)),
        ("2020-03-01", "12", D(100)),
        ("2025-01-01", "13", D(100)),
    ]
    unsupported = voi.estimate(entries, "self", "2020-02-01", D(8))
    assert unsupported["issuers"] == 11 and not unsupported["supported"] and unsupported["value_eps"] == "0"
    assert unsupported["paths"] == 14 and unsupported["latest_filed"] == "2020-01-02"
    supported = voi.estimate(entries, "self", "2020-03-01", D(8))
    # First firm averages -.01, last +.01. The remaining ten contribute .02 each.
    assert supported == dict(
        issuers=12,
        paths=15,
        supported=True,
        latest_filed="2020-02-01",
        empirical_eps="0.13333333",
        value_eps="0.05",
    )
    empty = voi.estimate(entries, "self", "2019-01-01", D(8))
    assert empty["latest_filed"] is None and empty["empirical_eps"] is None


@pytest.mark.parametrize("price,raw,gain", [("0", "-.2", "-2"), (".1", "-.1", "-1.9"), (".3", ".1", "0")])
def test_failure_loses_rethink_but_does_not_charge_read_twice(price, raw, gain):
    row = dict(unit="10", y="5", shifts={"seasonal": "1"})
    path = ["", "opex", ".1", False, ["2", "4", ".3"], ["2", "2", "0"]]
    cell, x, y = voi.observation(row, path, "seasonal", D(price))
    assert cell[:2] == (1, "opex") and x == D(raw) and y == D(gain)


def test_terminal_cost_and_common_shift():
    row = dict(unit="10", y="5", shifts={"seasonal": "1", "unchanged": "0"})
    path = ["", "opex", ".1", True, ["3", "3", "0"], ["4", "5", ".3"]]
    assert voi.observation(row, path, "seasonal", D(".1"))[2] == D("-.1")
    assert voi.observation(row, path, "unchanged", D(".1"))[2] == D("1.9")
    assert voi.observation(row, path, "seasonal", D(".3"))[2] == D(1)
    path[0] = "gross_margin"
    assert voi.observation(row, path, "seasonal", D(0))[0] == (2, "opex", "large")


def test_only_training_observations_are_clipped(monkeypatch):
    rows = [
        dict(
            unit="2",
            y=target,
            cik="X",
            filed="2024-01-01",
            shifts={"seasonal": "0"},
            paths=[["", "opex", "0", True, ["0", "0", "0"], ["2", "2", "0"]]],
        )
        for target in ("0", "2")
    ]
    monkeypatch.setattr(voi, "archive", lambda: rows)
    group = voi.index.__wrapped__("seasonal", D(0))[1, "opex", "nonpositive"]
    assert [r[-1] for r in group] == [D("-.05"), D(".05")]
    assert voi.observation(rows[1], rows[1]["paths"][0], "seasonal", D(0))[2] == 2


def test_corrupt_archive_fails_closed(tmp_path):
    for name in voi.PANELS:
        (tmp_path / (name + ".json")).write_text('{"cases":{}}')
    with pytest.raises(rb.EarningsError, match="封存"):
        voi.read_archive(tmp_path)


def test_development_archive_matches_published_blocks():
    rows = voi.archive()
    assert len(rows) == 1400 and len({x["cik"] for x in rows}) == 266
    assert all(x["event"] < x["filed"] and D(x["unit"]) > 0 for x in rows)
    actions = [p for row in rows for p in row["paths"]]
    assert Counter(bool(p[0]) for p in actions) == {False: 4200, True: 6514}
    assert sum(not p[3] for p in actions) == 2821
    assert {x["cik"] for x in rows}.isdisjoint(set().union(*data.roster().values()))
    for panel in voi.PANELS:
        checked(data.old.read(voi.ROOT / (panel + ".json")))


def test_ranking_preserves_ties_and_does_not_charge_opportunity_twice(monkeypatch):
    entries = [("2023-03-01", str(i), D(".01")) for i in range(12)]
    monkeypatch.setattr(voi, "index", lambda mode, price: {(1, "opex", "nonpositive"): entries})
    menu = [dict(driver=k, gain_eps=".01") for k in ("tax_rate", "gross_margin", "opex")]
    result = voi.rank(
        menu,
        dict(opportunity_eps=".9"),
        cik="self",
        cutoff="2023-04-01",
        stage=1,
        scale=D(8),
        mode="seasonal",
        cost=D(".01"),
        rethink_cost=D(0),
    )
    assert [r["original_rank"] for r in result] == [3, 1, 2]
    assert result[0]["calibration"]["raw_eps"] == "-0.89"
    assert result[0]["surplus_eps"] == "0.02" and result[0]["raw_surplus_eps"] == "-0.9"
    assert result[1]["calibration"]["supported"] is False
    assert all("calibration" not in r for r in menu)


def test_global_priority_uses_incremental_value_and_stable_ties():
    cards = {"A": dict(cik="02"), "B": dict(cik="01")}
    bids = {k: [dict(calibration=dict(value_eps=v))] for k, v in (("A", ".03"), ("B", ".02"))}
    fallbacks = {"A": dict(opportunity_eps="1"), "B": dict(opportunity_eps="0")}
    assert rb.best_action(cards, bids, fallbacks)["issuer"] == "A"
    bids["A"][0]["calibration"]["value_eps"] = ".02"
    assert rb.best_action(cards, bids, fallbacks)["issuer"] == "B"


@pytest.mark.parametrize("policy", ["reserve", "risk", "random", "adaptive", "stop", "gain"])
def test_requires_joint_policy(books, policy):
    with pytest.raises(ValidationError, match="查證風險"):
        request(
            books["MED"], policy=policy, baseline_mode="unchanged", compare_reuse=False, additional_budget=1
        )


@pytest.mark.parametrize("mode", ["seasonal", "unchanged", "adaptive", "tagged", "statistical"])
def test_product_prices_baseline_and_archive_cutoff(books, mode):
    result = rb.run(
        *request(books["MED"], baseline_mode=mode, compare_reuse=mode != "unchanged", rethink_cost_eps="0.02")
    )
    assert result["version"] == "32" and result["calibration_archive"] == voi.ARCHIVE
    assert result["rethink_cost_eps"] == "0.02"
    for r in result["cases"]["MED"]["candidates"]:
        c = r["calibration"]
        assert c["latest_filed"] < c["cutoff"] == "2023-08-07"
        assert "downside" not in r
        assert D(r["surplus_eps"]) == D(c["value_eps"]) - D(".01")


def test_disabled_does_not_load_archive(books, monkeypatch):
    monkeypatch.setattr(voi, "index", lambda *a: pytest.fail("Unrequested calibration"))
    batch, at = request(books["WHR"], acquisition_guard="off")
    legacy = rb.Batch(**batch.model_dump(exclude={"acquisition_guard"}))
    result = rb.run(legacy, at)
    assert rb.run(batch, at) == result and result["version"] == "30"
    assert result["cases"]["WHR"]["eps"] == "6.20370614"
    assert rb.run(*request(books["WHR"], acquisition_guard="downside"))["version"] == "31"


def test_declined_bid_never_touches_event_fields_or_future(books, monkeypatch):
    book = deepcopy(books["WHR"])
    batch, at = request(book)
    event = book["quarters"][-1]
    calls = []
    original = rb.seq.signal

    def spy(current, previous, key):
        if current.accession == event["accession"]:
            calls.append(key)
        return original(current, previous, key)

    monkeypatch.setattr(rb.seq, "signal", spy)
    monkeypatch.setattr(rb, "attempt", lambda *a: pytest.fail("Unpaid event read"))
    result = rb.run(batch, at)
    assert result["blocked_bids"] == 1 and result["allocated"] == 0
    assert result["cases"]["WHR"]["eps"] == "2.33578498"
    event.update(operating_income="-10", gross="1", net="0", eps="0", income_tax="1", pretax="1")
    day = (at.date() + timedelta(days=95)).isoformat()
    book["quarters"].append(event | dict(fp="Q3", end=day, filed=day, accession="0000000000-23-987654"))
    assert rb.run(request(book)[0], at) == result
    assert calls == ["revenue", "revenue"]


def test_two_stage_reads_are_paid_and_replay_the_same_prefix(books, monkeypatch):
    book = books["VNCE"]
    calls = []
    original = rb.seq.signal

    def spy(current, previous, key):
        if current.accession == book["quarters"][-1]["accession"]:
            calls.append(key)
        return original(current, previous, key)

    monkeypatch.setattr(rb.seq, "signal", spy)
    runs = []
    for cap in range(3):
        calls.clear()
        r = rb.run(*request(book, additional_budget=cap))
        assert calls == ["revenue", "opex", "gross_margin"][: 1 + cap]
        assert r["queries"] == 1 + cap and r["allocated"] == cap
        runs.append(r)
    zero, one, two = runs
    assert zero["next_action"]["driver"] == "opex"
    assert one["next_action"]["driver"] == "gross_margin"
    assert one["steps"][0] == two["steps"][0]
    assert one["next_action"]["calibration"] == two["steps"][1]["calibration"]
    assert two["promoted_bids"] == 2 and two["substituted"] == 1
    assert two["cases"]["VNCE"]["eps"] == "0.7738534"
    assert two["cases"]["VNCE"]["no_extra"]["eps"] == zero["cases"]["VNCE"]["eps"]


def test_paying_exact_incremental_gain_stops(books):
    result = rb.run(*request(books["VNCE"], cost_eps="0.01019955"))
    assert result["next_action"]["surplus_eps"] == "0"
    assert result["allocated"] == 0 and result["stopped"] == "alternative"


def test_rest_mcp_and_local_match_without_mutation(tmp_path, books):
    batch, at = request(books["MED"])
    db = Store(tmp_path / "v32.db")
    rid = db.create(Event(event_text="每股盈餘", research_target="MED", as_of=at), Fixture())["report_id"]
    before = db.revision(rid, 1)
    body = batch.model_dump(mode="json")
    path = f"/reports/{rid}/revisions/1/forecast-translation/active/allocate"
    with TestClient(create_app(db, Fixture())) as api:
        rest = api.post(path, json=body)
        assert rest.status_code == 200

    async def invoke():
        _, result = await create_server(db, Fixture()).call_tool(
            "forecast_active_allocate", dict(report_id=rid, revision=1, inputs=body)
        )
        return result

    assert asyncio.run(invoke()) == rest.json() == rb.run(batch, at)
    assert before == db.revision(rid, 1)


@pytest.fixture(scope="module")
def panels():
    results = {}
    for p in data.BLOCKS:
        lock = freeze.frozen(p)
        targets, source = outcomes.actual(p, lock)
        results[p] = (lock, targets, source)
    return results


@pytest.mark.parametrize("field", ["latest_filed", "stage", "issuers", "rank", "bid", "cik"])
def test_invalid_frozen_menu_fails(books, panels, field):
    row = deepcopy(panels["block1"][0]["cases"][examples.EXAMPLES["block1"]])
    top = row["menus"][0][0]
    if field == "bid":
        top["value_eps"] = "0.01"
    elif field == "cik":
        row["cik"] = "0000000001"
    else:
        top[field] = dict(latest_filed=top["cutoff"], stage=2, issuers=0, rank=0)[field]
    with pytest.raises(ValueError):
        freeze.validate(dict(snapshot=books["VNCE"]), row)


@pytest.mark.parametrize("field", ["cik", "raw_sha256", "source", "forecast"])
def test_labels_are_joined_to_the_same_source_and_prediction(panels, field):
    p = "block1"
    obj = data.old.read(data.HERE / p / "outcomes.json")
    if field == "forecast":
        obj[field] = "changed"
    else:
        obj["cases"][examples.EXAMPLES[p]][field] = "changed"
        obj["fingerprint"] = digest(obj["cases"])
    with pytest.raises(ValueError):
        outcomes.validate_rows(data.inputs(p), panels[p][0], obj)


def test_replay_matches_the_terminal_one_read_counterfactual(panels):
    panel = "block2"
    key = examples.EXAMPLES[panel]
    item = data.inputs(panel)[key]
    lock, targets, _ = panels[panel]
    row = lock["cases"][key]
    _, observations = training.enumerate_paths(key, item, targets[key])
    assert len(observations["paths"]) >= 3
    _, options = score.audit_one((key, item, targets[key], row))
    one = freeze.prior.pack(freeze.prior.product(item, "v32", cap=1, settings=freeze.SETTINGS))
    first = next(c for c in options if c["driver"] == one["asks"][0][0])
    y = targets[key].eps
    assert D(first["realized"]) == abs(D(row["free"]) - y) - abs(D(one["eps"]) - y)
    assert D(first["realized"]) < 0 and abs(D(row["arms"]["v32"]["eps"]) - y) < abs(D(row["free"]) - y)


def test_uneven_menus_are_weighted_per_event_and_include_failures():
    def candidate(realized):
        return dict(band="small", raw="1", calibrated="0", realized=realized, applied=False, supported=True)

    study = score.calibration(
        [dict(cik="A", options=[candidate("2")]), dict(cik="B", options=[candidate("0")] * 3)]
    )
    assert study["options"] == 4 and study["bands"]["small"]["failed"] == 4
    assert study["mse"]["zero"] == "2" and study["mse"]["raw"] == "1"
    assert study["calibrated_minus"]["raw"]["delta"] == "1"


@pytest.mark.parametrize("arm", freeze.ARMS)
def test_recount_from_sealed_records_including_all_unmatched_reads(panels, arm):
    report = data.old.read(data.HERE / "summary.json")
    primary = checked(report)["primary"]
    losses = []
    attempts = failed = unmatched = 0
    for p, (lock, targets, source) in panels.items():
        assert report["sources"][p] == dict(forecasts=digest(lock), outcomes=source)
        for key, row in checked(lock).items():
            policy = row["arms"].get(arm, dict(eps=row["free"], asks=[]))
            attempts += len(policy["asks"])
            failed += sum(not success for field, success in policy["asks"])
            if key in targets:
                losses.append(abs(targets[key].eps - D(policy["eps"])))
            else:
                unmatched += len(policy["asks"])
    stats = primary["arms"][arm]
    assert len(losses) == primary["matched"] == 345
    assert stats["mae"] == fmt(mean(losses))
    assert stats["objective"] == fmt((sum(losses) + D(".01") * attempts) / len(losses))
    assert (attempts, failed, unmatched) == (stats["attempts"], stats["failed"], stats["unmatched_attempts"])


def test_every_initial_action_matches_the_seal_and_scores_once(panels):
    report = data.old.read(data.HERE / "summary.json")
    ledger = data.old.read(data.HERE / "options.json")
    assert report["sources"] == ledger["sources"]
    opts = checked(ledger)
    cal = checked(report)["primary"]["calibration"]
    for p, (lock, targets, _) in panels.items():
        for key in targets:
            entries = opts[p + "/" + key]
            menu = lock["cases"][key]["menus"][0]
            assert [(c["driver"], c["calibrated"], c["raw"]) for c in entries] == [
                (c["driver"], c["value_eps"], c["raw_eps"]) for c in menu
            ]
    assert len(opts) == 345 and sum(map(len, opts.values())) == 1035
    for method in score.PREDICTORS:

        def error(x):
            raw = D(x["raw"])
            pred = {"raw": raw, "zero": D(0), "quarter": raw / 4, "calibrated": D(x["calibrated"])}[method]
            return (D(x["realized"]) - pred) ** 2

        mse = mean(mean(error(x) for x in candidates) for candidates in opts.values())
        assert fmt(mse) == cal["mse"][method]


def test_paid_actions_telescope_to_final_error_and_include_unmatched_cost(panels):
    diag = data.old.read(data.HERE / "diagnostics.json")
    steps = checked(diag)
    assert len(steps) == 121
    for p, (lock, targets, _) in panels.items():
        for k, row in checked(lock).items():
            arm = row["arms"]["v32"]
            points = [steps[f"{p}/{k}/{n}"] for n in range(1, len(arm["asks"]) + 1)]
            if not points:
                assert arm["eps"] == row["free"]
                continue
            assert points[0]["before"] == row["free"] and points[-1]["after"] == arm["eps"]
            if len(points) == 2:
                assert points[0]["after"] == points[1]["before"]
            if k in targets:
                y = targets[k].eps
                assert sum(D(x["realized"]) for x in points) == abs(D(row["free"]) - y) - abs(
                    D(arm["eps"]) - y
                )
            else:
                assert all(x["realized"] is None for x in points)
    assert diag["omitted"] == "MED" and D(diag["summary"]["remaining_2"]["net"]) < 0


def test_ledger_includes_every_change_and_auditable_sources(panels):
    log = cases.render()
    assert log == (data.HERE / "changes.md").read_text(encoding="utf-8")
    changes = [
        k
        for lock, _, _ in panels.values()
        for k, row in checked(lock).items()
        if row["arms"]["v31"] != row["arms"]["v32"]
    ]
    assert len(changes) == 90
    assert all(log.count(f"[{k}](https://www.sec.gov/") == 1 for k in changes)


def test_comparison_figure_matches_result_files():
    svg = chart.render()
    assert ElementTree.fromstring(svg).tag.endswith("svg")
    assert (data.HERE / "comparison.svg").read_text(encoding="utf-8") == svg
    assert "0.266496" in svg and "0.270046" in svg and "+0.00287" in svg


def test_later_report_does_not_override_the_event_filing_cutoff(books):
    book = books["VNCE"]
    original, at = request(book)
    late = at + timedelta(days=30)
    result = rb.run(original, late)
    assert result["cases"]["VNCE"]["candidates"][0]["calibration"]["cutoff"] == at.date().isoformat()
