"""Synthetic Core 1.1 boundary, falsifier and no-peeking checks."""

import json
from graphlib import TopologicalSorter
from hashlib import sha256
from pathlib import Path

import pytest
from pydantic import ValidationError

from research.hypogen2.desk_v12 import replay
from research_app import analyst_core as core
from research_app.desk import inquiry, strategy, workflow
from research_app.desk.examples import example, strategy_example
from research_app.desk.strategy_weights import WEIGHTS


def sample(**updates):
    sub = strategy_example()["submission"]
    return {**sub["data"], "budget": sub["budget"], **updates}


def run(body):
    return core.analyze(core.AnalystRequest(**body)).model_dump(mode="json")


@pytest.mark.parametrize(
    ("band", "point", "expected"),
    [
        ([105, 115], 110, 105),
        ([80, 90], 85, 90),
        ([99, 111], 107, None),
        ([100, 120], 110, None),
        (None, 110, None),
    ],
)
def test_guard_requires_unanimity(band, point, expected):
    market = {
        "close": 100,
        "status": "available",
        "band": band,
        "prices": {"both": point},
    }
    r = strategy.guard(market)
    assert r["target"] == expected
    assert 0 <= r["weight"] <= 1
    assert r["published"] is False
    if expected:
        assert expected == pytest.approx(100 + r["weight"] * (point - 100))
    else:
        assert r["weight"] == 0


def test_graph_is_acyclic_and_thresholds_reconcile():
    row = {"base": [18, 15, -1], "lastyear": [20, 16, -1], "scale": 10, "eps": 0.2}
    g = strategy.graph(row, "2026Q3")
    dag = TopologicalSorter()
    for a, b, _ in g["edges"]:
        dag.add(b, a)
    assert set(dag.static_order()) == set(g["nodes"])
    assert [c["swing"] for c in g["cases"]] == pytest.approx([0.2, -0.1, 0])
    for c in g["cases"]:
        mid = c["threshold_pct"]
        assert abs(c["base_pct"] - mid) == abs(c["prior_pct"] - mid)
        eps = (
            row["eps"]
            + inquiry.SIGNS[c["field"]] * (c["breakeven_pct"] - c["base_pct"]) / 10
        )
        assert eps == pytest.approx(0)
    assert g["cases"][-1]["favors_prior"] == "tie"


def test_answers_change_the_next_question_without_looking_ahead():
    row = {"eps": 0.2, "scale": 10, "base": [9, 6, -1], "lastyear": [12, 3, -4]}
    weights = {"0/0/2": {"gain": 0.1}, "1/1/5": {"gain": 0.2}, "1/0/8": {"gain": 0.2}}
    for first, fields in [(10, [0, 1]), (8, [0, 2]), (None, [0])]:
        reads = []

        def query(i, fields=fields, reads=reads, first=first):
            assert i == fields[len(reads)]
            reads.append(i)
            return first if i == 0 else 0

        session = strategy.acquire(row, query, weights, 2)
        assert reads == fields
        assert session["used"] == len(fields)
        assert session["status"] == ("missing" if first is None else "budget")

    def reject(i):
        pytest.fail("unexpected access")

    assert strategy.acquire(row, reject, weights, 0)["status"] == "budget"
    assert strategy.acquire(row, reject, weights, 3, 0.1)["status"] == "low_value"


@pytest.mark.parametrize("budget", range(6))
def test_single_budget_desk_core_and_v8(budget):
    body = sample(budget=budget)
    r = run(body)
    sub = workflow.Submission(
        **(strategy_example()["submission"] | {"budget": budget}),
        request_id="research-test-2026",
    )
    assert workflow.generate(sub, []) == {
        **r["singleQuarter"],
        **r["research"],
        "core_schema": core.VERSION,
        "hypotheses": r["annual"]["hypotheses"],
    }
    research = r["research"]
    session = research["acquisition_v12"]
    assert session["target"] == "2024Q3"
    assert session["used"] + len(research["rechecks"]) <= budget
    assert session["used"] == len({s["field"] for s in session["steps"]})
    if budget:
        assert session["published_at"] <= body["packet"]["as_of"]
        assert session["steps"][0]["field"] == 1
    else:
        assert research["inquiry_v8"]["status"] == "deferred"
        assert "source" not in session
    item = example()
    used = run({**item["data"], "catalog": item["catalog"], "budget": budget})[
        "research"
    ]
    assert used["acquisition_v12"]["budget"] + len(used["rechecks"]) == budget


def test_older_statement_cannot_change_the_graph_or_first_choice():
    body = sample(budget=1)
    first = run(body)["research"]
    q = body["packet"]["quarters"][0]
    # Alter only net income and EPS, an unselected ratio.
    q["net_m"] += 20
    q["eps"] = q["net_m"] / q["shares_m"]
    changed = run(body)["research"]
    assert first["graph_v11"] == changed["graph_v11"]
    assert first["acquisition_v12"] == changed["acquisition_v12"]
    body["packet"]["quarters"] = body["packet"]["quarters"][-4:]
    missing = run(body)["research"]["acquisition_v12"]
    assert missing["status"] == "missing" and missing["used"] == 1
    assert missing["eps"] == missing["initial_eps"]


@pytest.mark.parametrize("value", [True, "0", -1, 1001, float("nan")])
def test_query_cost_validation(value):
    with pytest.raises(ValidationError):
        core.AnalystRequest(**sample(query_cost=value))


def test_cold_start_and_no_training_after_cutoff():
    demo = example()
    assert (
        run(demo["data"])["research"]["acquisition_v12"]["reason"] == "before_holdout"
    )
    for g, period in [("D", "2026Q2"), ("C", "2024Q2")]:
        with pytest.raises(ValueError, match="training"):
            replay.fit([{"period": period, "g": g, "actual": 0}])
    assert all(w["n"] > 0 for w in WEIGHTS.values())


def test_no_automatic_promotion_and_replay_totals():
    root = Path(replay.__file__).parent
    results = json.loads((root / "summary.json").read_bytes())
    assert (
        sha256((root / "PROTOCOL.md").read_bytes()).hexdigest()
        == results["protocol_sha256"]
    )
    eps, price = results["eps"], results["price"]
    assert (results["training_rows"], eps["settled"], eps["n"]) == (808, 396, 526)
    assert (price["origins"], price["n"], price["accepted"]["n"]) == (915, 540, 143)
    assert eps["active_1"] == eps["static_1"]
    assert eps["active_2"]["asked"] <= 2 * eps["n"]
    assert price["all"]["flat"]["error_pct"] < price["all"]["v10"]["error_pct"]
    assert eps["active_1"]["mae"] < eps["active_2"]["mae"]
    a, b = run(sample(query_cost=1)), run(sample())
    assert a["singleQuarter"] == b["singleQuarter"]
    assert a["research"]["acquisition_v12"]["used"] == 0
    assert b["research"]["acquisition_v12"]["used"] == 2
