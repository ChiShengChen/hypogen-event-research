"""Core 1.2 synthetic boundary checks. No vendor files or outcomes needed."""

import json
from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError

from research.hypogen2.desk_v15 import replay, stopping
from research_app import analyst_core
from research_app.desk import expectation, strategy, workflow
from research_app.desk.examples import integrated_example, strategy_example


def body():
    item = integrated_example()["submission"]
    return {
        **item["data"],
        **{k: item[k] for k in ("budget", "pricing", "query_cost", "research_options")},
    }


def run(payload):
    return analyst_core.analyze(
        analyst_core.AnalystRequest.model_validate(payload)
    ).model_dump(mode="json")


def test_core_and_desk_reconcile():
    item = integrated_example()["submission"]
    result = run(body())
    sub = workflow.Submission(**item, request_id="integrated-demo-15")
    report = workflow.generate(sub, [])
    assert report == {
        **result["singleQuarter"],
        **result["research"],
        "core_schema": result["schema_id"],
        "hypotheses": result["annual"]["hypotheses"],
    }
    assert {x["item"] for x in workflow.sources(sub)} >= {
        "event_shock",
        "link/0",
        "link/1",
        "link/2",
        "consensus",
    }
    assert report["core_version"] == "1.2"
    assert report["stopping_v13"]["status"] == "insufficient_gain"
    assert report["acquisition_v12"]["used"] == 1
    assert report["expectation_v15"]["rolling"]["direction"] == 1
    assert report["expectation_v15"]["fiscal"]["gap_eps"] < 0
    assert all(
        not report[k]["published"]
        for k in ("stopping_v13", "transmission_v14", "expectation_v15")
    )


def test_zero_and_high_budget_are_really_enforced():
    original = body()
    for cap in range(6):
        zero = run(original | {"budget": cap})["research"]
        assert zero["acquisition_v12"]["used"] <= min(2, cap)
    original.pop("research_options")
    assert run(original)["research"]["stopping_v13"]["policy"] == "v12"
    assert run(original)["research"]["transmission_v14"]["status"] == "no_event"


@pytest.mark.parametrize(
    ("n", "lower", "reads"), [(14, 0.1, 1), (25, 0.001, 1), (15, 0.05, 2)]
)
def test_gate_stops_before_reading_the_second_answer(n, lower, reads):
    row = {"eps": 0.2, "scale": 10, "base": [9, 6, -1], "lastyear": [12, 3, -4]}
    weights = {"0/0/2": {"gain": 0.1}, "1/1/5": {"gain": 0.2}}
    seen = []

    def read(i):
        seen.append(i)
        assert len(seen) <= reads
        return 10

    result = strategy.acquire(
        row, read, weights, 5, gate={"1/1": {"issuers": n, "lower": lower}}
    )
    assert len(seen) == result["used"] == reads
    assert result["status"] == ("two_checks" if reads == 2 else "insufficient_gain")


def test_two_signed_routes_have_no_combined_effect():
    data = body()
    report = run(data)
    base = run({**data, "research_options": None})
    assert (
        report["annual"] == base["annual"]
        and report["singleQuarter"] == base["singleQuarter"]
    )
    assert report["research"]["horizon_v9"] == base["research"]["horizon_v9"]
    sales = report["singleQuarter"]["v3"]["revenue_m"]
    chain = report["research"]["transmission_v14"]
    a, b = chain["paths"]
    assert "eps_delta" not in chain
    assert a["arrival"] == "2026-09-14" and a["revenue_delta_m"] == pytest.approx(
        -sales * 0.03
    )
    assert a["eps_delta"] == pytest.approx(-sales * 0.03 * 0.15 / 100)
    assert b["revenue_delta_m"] == pytest.approx(sales * 0.02)
    assert a["favors_shock"] == "below" and b["favors_shock"] == "above"


def test_unknown_exposure_lag_and_no_path():
    data = body()
    chain = data["research_options"]["chain"]
    chain["links"][1]["exposure"] = None
    chain["links"][2]["lag_days"] = 45
    a, b = run(data)["research"]["transmission_v14"]["paths"]
    assert a["status"] == "unknown_exposure" and b["status"] == "outside_quarter"
    assert a["revenue_delta_m"] is b["eps_delta"] is None
    chain["links"] = chain["links"][:1]
    assert run(data)["research"]["transmission_v14"]["status"] == "no_path"


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("origin", "MID"),
        ("exposure", 1.2),
        ("kind", "rumor"),
        ("lag_days", -1),
        ("published", "2026-11-01"),
        ("obtained", "2026-10-01"),
        ("source", "file:///etc/test"),
    ],
)
def test_invalid_links_even_when_disconnected(key, value):
    d = body()
    d["research_options"]["chain"]["links"][0][key] = value
    with pytest.raises(ValidationError):
        run(d)


def test_duplicate_link_rejected():
    data = body()
    links = data["research_options"]["chain"]["links"]
    links.append(links[0])
    with pytest.raises(ValidationError):
        run(data)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("fiscal_year", 2027),
        ("code", "2330"),
        ("analysts", 2),
        ("basis", "diluted"),
        ("obtained", "2026-09-30"),
        ("published", "2026-06-01"),
        ("actual", 1.2),
    ],
)
def test_invalid_quote(key, value):
    d = body()
    d["research_options"]["consensus"][key] = value
    with pytest.raises(ValidationError):
        run(d)


def test_fiscal_vs_rolling_and_no_quote():
    for q, expected in enumerate([100, 64, 37, 19], 1):
        fy = expectation.fiscal(
            [1, 2, 3, 4], {"paths": {"v6": [10, 20, 30, 40]}}, q, None
        )
        assert fy["model_eps"] == expected and fy["gap_eps"] is None
    plain = run(strategy_example()["submission"]["data"])["research"]["expectation_v15"]
    assert plain["rolling"]["direction"] is None
    assert plain["quote"] is None


@pytest.mark.parametrize(
    ("band", "direction"), [([1, 2], -1), ([3, 8], None), ([9, 10], 1), ([0, 2], None)]
)
def test_market_gap_needs_scenario_agreement(band, direction):
    val = {"status": "available", "close": 80, "history": 10, "peer": 20}
    model = {"band": band, "totals": {"v6": sum(band) / 2}}
    res = expectation.implied(model, val)
    assert (res["low"], res["high"]) == (4, 8)
    assert res["direction"] == direction


def test_regression_protocol_and_train_boundary():
    root = Path(replay.__file__).parent
    saved = json.loads((root / "summary.json").read_bytes())
    assert saved["protocol"] == sha256((root / "PROTOCOL.md").read_bytes()).hexdigest()
    assert saved["stopping"]["twice"]["second"]["all"]["n"] == 146
    assert saved["stopping"]["adaptive"]["asked"] == 465
    assert saved["expectations"]["pooled"]["calls"] == 200
    with pytest.raises(ValueError):
        stopping.fit([{"period": "2026Q2"}], [])
    bulletin = {
        "at": "2025-06-30T09:00:00+08:00",
        "n": 6,
        "code": "0001",
        "fy": 2025,
        "id": "2",
    }
    assert replay.match([bulletin], "0001", "2025-06-30") is None
