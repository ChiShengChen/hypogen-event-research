"""Deterministic tests with synthetic figures and deliberately invalid clocks."""

from math import exp, log

import pytest
from pydantic import ValidationError

from research.hypogen2.desk_v18 import events, fit
from research_app.desk import examples, reaction, repricing, workflow


def test_ridge_centered_within_origin_and_clipped_features():
    rows = [("a", (1, 0, 0, 3)), ("a", (-1, 0, 0, 1)), ("b", (1, 1, 1, 8))]
    assert fit.ridge(rows) == pytest.approx((2 / 12, 0, 0))
    assert repricing.features(1e6, 1, 0.1, 20) == pytest.approx(
        (log(2), -log(2), -log(2))
    )


def test_independent_price_arms_and_no_current_month():
    raw = examples.integrated_example()["submission"]

    def run(item):
        return workflow.generate(
            workflow.Submission(**item, request_id="reprice-case-18"), []
        )

    full = run(raw)
    plain = run({k: v for k, v in raw.items() if k != "pricing"})
    for key in ("v3", "v6_shadow", "acquisition_v12", "hypotheses"):
        assert full[key] == plain[key]
    a, b = full["repricing_v16"], full["multiple_v17"]
    assert a["status"] == b["status"] == "research"
    assert not a["published"] and not b["published"]
    assert b["price"] == pytest.approx(b["estimated_eps"] * b["dynamic_pe"])
    assert b["price"] == pytest.approx(
        raw["pricing"]["close"] * exp(b["log_growth"] + b["log_pe_change"])
    )
    raw["pricing"]["history_pe"][raw["pricing"]["as_of"][:7]] = 2000
    other = run(raw)
    assert a == other["repricing_v16"] and b == other["multiple_v17"]
    for k in ("repricing_v16", "multiple_v17"):
        assert plain[k]["status"] == "no_market"


@pytest.mark.parametrize("status", ["basis", "loss", "forecast_loss", "no_market"])
def test_blocked(status):
    assert all(
        a["status"] == status
        for a in repricing.predict({"totals": {}}, {"status": status}, {})
    )
    assert repricing.review({}, None)[0]["status"] == "no_shares"
    market = {"status": "available", "month": "2024-05"}
    assert repricing.predict({"totals": {}}, market, {})[0]["status"] == "before_fit"
    market["month"] = "2024-06"
    assert (
        repricing.predict({"totals": {}}, market, {"2024-06": 1})[0]["status"]
        == "short_prior"
    )


@pytest.mark.parametrize(
    "case",
    [
        "early",
        "ahead",
        "timezone",
        "after",
        "duplicate",
        "short",
        "future",
        "end",
        "basis",
        "quarter",
        "issuer",
        "bad_link",
        "date",
        "negative",
        "extra",
        "prior_release",
    ],
)
def test_reaction_boundaries(case):
    raw = examples.reaction_example()
    if case == "early":
        raw["published_at"] = "2025-10-22T13:30:00+08:00"
    if case == "ahead":
        raw["obtained_at"] = "2025-10-22T15:31:00+08:00"
    if case == "timezone":
        raw["published_at"] = "2025-10-22T07:30:00Z"
    if case == "after":
        raw["as_of"] = "2025-10-23T10:00:00+08:00"
    if case == "duplicate":
        raw["bars"][0] = raw["bars"][1]
    if case == "short":
        raw["bars"].pop(0)
    if case == "future":
        raw["bars"][-1]["date"] = "2025-10-23"
    if case == "end":
        raw["bars"][-1]["end"] = 101
    if case == "basis":
        raw["prior"]["eps_basis"] = "diluted"
    if case == "quarter":
        raw["prior"]["period"] = "2024Q2"
    if case == "issuer":
        raw["prior"]["code"] = "0002"
    if case == "bad_link":
        raw["market_source"] = "http://example.org/quotes"
    if case == "date":
        raw["precision"] = "date"
    if case == "negative":
        raw["bars"][0]["taiex"] = -1
    if case == "extra":
        raw["outcome"] = 1
    if case == "prior_release":
        raw["prior"]["published"] = "2025-10-22"
    with pytest.raises(ValidationError):
        reaction.ReactionRequest(**raw)


def test_reaction_signal_and_date_only():
    raw = examples.reaction_example()

    def forecast():
        return reaction.forecast(reaction.ReactionRequest(**raw))

    a = forecast()
    assert a["score"] == pytest.approx(0.012 - 0.25 * log(100 / 98 * 20000 / 20100))
    assert a["direction"] == 1 and a["status"] == "research"
    raw["eps"] = raw["prior"]["eps"]
    assert forecast()["direction"] == -1
    raw["bars"][0].update(issuer=100, taiex=20100)
    assert forecast()["direction"] is None
    raw["precision"] = "date"
    raw["published_at"] = raw["obtained_at"] = raw["as_of"] = (
        "2025-10-22T23:59:59+08:00"
    )
    assert forecast()["status"] == "sensitivity"


def test_settle_uses_next_session_open_and_fifth_close():
    market = {i: {"o": 100, "c": 100} for i in range(6)}
    stock = {i: {"o": 105, "c": 104} for i in range(6)}
    stock[0]["c"] = 50
    stock[5]["c"] = 108
    assert events.outcome(market, stock, 0, 1) == -1
    assert events.outcome(market, stock, 0, 5) == 1
    del stock[3]
    assert events.outcome(market, stock, 0, 5) is None


def test_training_embargo_and_ignores_revisions(tmp_path):
    import json

    def archive(year, rows):
        path = tmp_path / f"revisions32-{year}.json"
        path.write_text(
            json.dumps(
                {
                    "columns": [
                        "code",
                        "month",
                        "spot",
                        "spotPE",
                        "eps",
                        "threshold",
                        "actual",
                        "realized",
                        "revised",
                    ],
                    "rows": rows,
                }
            )
        )

    rows = [
        ["0001", "2022-12", 80, 20, 4, 4, 90, 5, 8],
        ["0002", "2022-12", 80, 10, 6, 4, 76, -1, 1],
    ]
    archive(2022, rows)
    archive(2023, [])
    before, meta = fit.train(tmp_path)
    assert meta["n"] == {"direct": 2, "growth": 1, "rerate": 1}
    rows[0][-1] = 50
    archive(2022, rows)
    archive(2023, [["0001", "2023-04", 80, 10, 9, 8, 10000, 12, 0]])
    assert fit.train(tmp_path) == (before, meta)


def test_archived_reaction_excludes_future_data(tmp_path, monkeypatch):
    import json

    def save(name, data):
        (tmp_path / (name + ".json")).write_text(json.dumps(data))

    x = examples.reaction_example()
    event = {
        "id": x["code"],
        "kind": "財報",
        "period": x["period"],
        "date": x["as_of"][:10],
        "time": "15:30",
        "at": x["as_of"],
        "eps": x["eps"],
        "url": x["source"],
        "summary": "合成 EPS",
    }
    save("events", {"events": [event]})
    save(
        "hypogen-analyst",
        {
            "cases": {
                "0001": {
                    "packet": {
                        "code": x["code"],
                        "eps_basis": x["eps_basis"],
                        "quarters": [
                            x["prior"],
                            {"period": "2026Q1", "published": "2026-04-01", "eps": 999},
                        ],
                    }
                }
            }
        },
    )
    save("hypogen-analyst-results", {"cases": {}})
    future = ["2025-10-23", "2025-10-24", "2025-10-27", "2025-10-28", "2025-10-29"]
    for key, field in [("TAIEX", "taiex"), ("0001", "issuer")]:
        rows = [{"date": b["date"], "c": b[field]} for b in x["bars"]]
        rows.extend({"date": d, "o": 100, "c": 100} for d in future)
        save("price-" + key, rows)
    requests = []
    forecast = reaction.forecast

    def capture(req):
        requests.append(req.model_dump(mode="json"))
        return forecast(req)

    monkeypatch.setattr(reaction, "forecast", capture)
    for end, hits in [(105, 1), (95, 0)]:
        rows[-1]["c"] = end
        save("price-0001", rows)
        assert events.replay(tmp_path)["time"]["d5"]["hits"]["v18"] == hits
    assert requests[0] == requests[1]
    assert requests[0]["bars"] == x["bars"]
    assert requests[0]["prior"] == x["prior"]
