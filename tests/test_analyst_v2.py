"""Operating identity, time isolation, source coverage and paired regression checks."""

import json
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.hypogen2.analyst_numbers import replay as original
from research.hypogen2.analyst_v2 import panel, replay
from research_app import analyst_numbers as v1
from research_app import analyst_v2 as v2
from research_app.api import create_app
from research_app.store import Store


@pytest.fixture(scope="module")
def evaluated():
    return replay.evaluate()


@pytest.mark.parametrize(
    "prior,current,expected",
    [
        (-2, -0.2, "no_cross"),
        (-2, 0.004, "break_even"),
        (-0.5, 0.01, "to_profit"),
        (1, -0.01, "to_loss"),
        (0, 0.2, "no_cross"),
        (1, None, None),
    ],
)
def test_true_transitions(prior, current, expected):
    assert v2.transition(prior, current) == expected


def test_every_forecast_balances(evaluated):
    forecasts, scores, _ = evaluated
    assert len(forecasts) == len(scores) == 3 * 61
    assert len({(s["period"], s["code"], s["budget"]) for s in scores}) == len(scores)
    assert len({f["packet_sha256"] for f in forecasts}) == len(scores)
    for f, s in zip(forecasts, scores, strict=True):
        a, b, t, old = f["v1"], f["v2"], f["turn"], f["previous"]
        assert old["period"] < a["period"] == b["period"]
        assert old["published"] <= f["as_of"] < s["actual"]["published"]
        assert a["revenue_m"] == b["revenue_m"]
        assert f["identification"] == "unresolved"
        d = f["drivers"]
        assert d["lead"] == d["paths"][0]
        assert d["paths"] == sorted(d["paths"], key=lambda p: p["penalty"])
        for p in d["paths"]:
            assert p["volume_ratio"] * p["price_ratio"] == pytest.approx(
                b["revenue_m"] / old["revenue_m"]
            )
            assert p["volume_ratio"] * p["cost_ratio"] == pytest.approx(
                (b["revenue_m"] - b["gross_m"]) / (old["revenue_m"] - old["gross_m"])
            )
        assert sum(f["eps_bridge"].values()) + old["eps"] == pytest.approx(b["eps"])
        assert b["eps"] == pytest.approx(
            t["headroom_pp"] * b["revenue_m"] / 100 / f["shares_m"]
        )
        assert t["stress"][0]["eps"] <= b["eps"] <= t["stress"][1]["eps"]
        for k in ("v1", "v2"):
            assert sum(s["eps_errors"][k].values()) == pytest.approx(s[k]["eps_error"])


@pytest.mark.parametrize("code", original.CODES)
def test_reproduce_previous_generator_and_updates(code):
    packet = original.packet(code)
    host = panel.Panel()
    assert packet == host.packet(code, "2025Q3", 0)
    comparisons = [v1.forecast(packet)["scenarios"]["base"]["quarters"][0]]
    comparisons.extend(step["first"] for step in original.revision(packet)["steps"])
    for n, expected in enumerate(comparisons):
        new = v2.forecast(host.packet(code, "2025Q3", n))
        assert new["v1"] == expected
        if packet.guide:
            assert new["v2"]["gross_pct"] == expected["gross_pct"]


@pytest.mark.parametrize("budget", [0, 1, 2])
def test_invisible_months_and_later_statements_cannot_affect_prediction(budget):
    host = panel.Panel()
    code, target = "2409", "2025Q3"
    packet = host.packet(code, target, budget)
    frozen = v2.forecast(packet)
    for i in range(packet.sales.brief.first + budget, 2026 * 12 + 9):
        host.months[code, i] = (1, "https://example.org/hidden")
    for (c, q), row in host.statements.items():
        if c == code and q >= target:
            row.update(eps=9999, gross_m=1e8, source="broken future URL")
    assert host.packet(code, target, budget) == packet
    assert v2.forecast(host.packet(code, target, budget)) == frozen
    assert "review" not in frozen


def test_reject_future_statement_and_unpaid_observation():
    host = panel.Panel()
    p = host.packet("2330", "2025Q1", 0).model_dump()
    p["quarters"][-1]["published"] = "2025-03-21"
    with pytest.raises(ValidationError):
        v1.Packet.model_validate(p)
    p = host.packet("2330", "2025Q1", 2).model_dump()
    p["sales"]["observations"][-1]["month"] = "2025-03"
    with pytest.raises(ValidationError):
        v1.Packet.model_validate(p)


def test_no_shares_and_zero_cost_abstain_without_fake_labels():
    packet = panel.Panel().packet("2409", "2026Q2", 0).model_dump()
    for q in packet["quarters"]:
        q.update(eps=0, shares_m=None, gross_m=q["revenue_m"])
    f = v2.forecast(v1.Packet.model_validate(packet))
    assert f["turn"]["crossing"] is None and f["eps_bridge"] is None
    assert f["v2"]["eps"] is None and f["drivers"]["lead"] is None
    assert f["cost_model"]["method"] == "median_fallback"
    assert replay._factor_counts([{"v2": None, "actual": [1, 1]}], "v2")["n"] == 0
    json.dumps(f, allow_nan=False)


def test_replay_reproducible_and_no_false_coverage(evaluated):
    forecasts, scores, stats = evaluated
    assert replay.audit_csv(forecasts, scores) == (panel.ROOT / "audit.csv").read_text(
        encoding="utf-8"
    )
    assert stats == panel.read("results.json")
    assert {r["group"] for r in scores} == {
        "development",
        "earlier",
        "later",
        "new_issuer",
        "earlier_cycle",
    }
    for n, row in enumerate(stats["additional"]):
        assert row["n"] == row["n_eps"] == 57
        assert stats["development"][n]["n"] == 4
        assert stats["later_original"][n]["n"] == 16
        assert stats["new_issuer"][n]["n"] == 18
        assert row["turns_by_type"] == {"to_profit": 4, "to_loss": 4}
        assert {k: v["observed"] for k, v in row["factors"].items()} == {
            "bits_asp": 15,
            "wafer_proxy": 8,
            "shipment_proxy": 5,
        }
        assert all(
            r["drivers"] is None
            for r in scores
            if r["code"] in ("2337", "2454", "2409")
        )
    main = stats["additional"][2]
    assert main["v1"]["turn"]["tp"] == 2
    assert main["v2"]["turn"]["tp"] == 3
    assert main["turns_flagged"] == 8 and main["review_flags"] == 15
    assert main["factors"]["bits_asp"]["v2"]["joint"] == 6
    assert main["v2"]["turn"]["fp"] == 3
    assert main["v2"]["turn"]["fn"] == 5


def test_no_peek_at_drivers_and_explicit_reassessment(monkeypatch):
    host = panel.Panel()

    def forbid(*args):
        pytest.fail("outcome lookup in prediction path")

    monkeypatch.setattr(host, "actual", forbid)
    monkeypatch.setattr(replay, "read", forbid)
    predictions = replay.freeze(host)
    assert len(predictions) == 183
    nanya = [
        p for p in predictions if p["code"] == "2408" and p["v2"]["period"] == "2025Q3"
    ]
    assert [r["turn"]["crossing"] for r in nanya] == [
        "no_cross",
        "no_cross",
        "to_profit",
    ]
    assert round(nanya[-1]["v2"]["eps"], 2) == 0.41


def test_unchanged_signal_and_repeatability():
    original_packet = panel.Panel().packet("2408", "2025Q3", 2)
    payload = deepcopy(original_packet.model_dump())
    f = v2.forecast(original_packet)
    payload["sales"]["observations"].reverse()
    # Only the display order of the source list may change.
    other = v2.forecast(v1.Packet.model_validate(payload))
    assert other["v2"] == f["v2"] and other["drivers"] == f["drivers"]
    assert v2.forecast(original_packet) == f


def test_ui_api_and_custom_data_no_review(tmp_path, monkeypatch):
    with TestClient(create_app(Store(tmp_path / "db"))) as app:
        assert "/workbench/analyst-v2" in app.get("/").text
        assert "量價與獲利轉折" in app.get("/workbench/analyst-v2").text
        root = "/earnings/tw/analyst-v2"
        assert app.get(root + "/backtest").json() == panel.read("results.json")
        assert app.get(root + "/stability").json() == panel.read("stability.json")
        assert app.get(root + "/0000").status_code == 404
        assert app.get(root + "/2330?period=2026Q4").status_code == 404
        assert app.get(root + "/2408?budget=3").status_code == 422
        path = root + "/2408?period=2022Q4&budget=2"
        payload = app.get(path + "&stage=input").json()
        data = app.get(path).json()
        assert "review" not in data and data["turn"]["crossing"] == "to_loss"
        full = app.get(path + "&stage=review").json()
        assert full.pop("review")["actual"]["eps"] == -0.37
        assert full == data
        data.pop("packet_sha256")
        monkeypatch.setattr(
            panel, "read", lambda _: pytest.fail("lookup on custom packet")
        )
        assert app.post(root, json=payload).json() == data
        payload["review"] = {}
        assert app.post(root, json=payload).status_code == 422


def test_stability_is_secondary_and_does_not_rewrite_development(evaluated):
    from research.hypogen2.analyst_v2 import stability

    forecasts, scores, _ = evaluated
    stats = stability.evaluate(forecasts, scores)
    assert stats == panel.read("stability.json")
    assert all(x["n"] == 57 for b in stats for x in b["online"].values())
    two = stats[-1]
    assert all(
        x["eps_mae"]["v2"] < x["eps_mae"]["v1"] for x in two["leave_one_out"].values()
    )
    eps = two["online"]["eps"]
    assert eps["hedge_mae"] < eps["v2_mae"] and eps["hits"] == 0
    assert eps["regret_per_quarter"] <= eps["bound_per_quarter"]
    altered = deepcopy(scores)
    for s in altered:
        if s["group"] == "development":
            s["actual"]["eps"] = 1000
    assert stability.evaluate(forecasts, altered) == stats


def test_exponential_weights_bound_and_zero_spread():
    from research.hypogen2.analyst_v2.stability import Hedge

    state = Hedge()
    for t in range(1, 91):
        values = (2, 2, 2) if t % 5 == 1 else (-t / 10, t % 7, t / 10)
        point, weights, _ = state.predict(values)
        assert sum(weights) == pytest.approx(1.0)
        assert min(values) - 1e-12 <= point <= max(values) + 1e-12
        # The adversary chooses an outcome only after the decision.
        state = state.observe(values, -100 if point > 0 else 100)
        assert state.absolute_error - min(state.cumulative) <= state.bound + 1e-9


def test_hedge_blocks_delayed_feedback(evaluated):
    from research.hypogen2.analyst_v2 import stability

    f, s, _ = evaluated
    delayed = deepcopy(s[0])
    delayed["actual"]["published"] = "2028-01-01"
    with pytest.raises(ValueError, match="previous outcome"):
        stability._stream([(f[0], delayed), (f[3], s[3])], "eps")
