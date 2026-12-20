"""Real issuer replays, algebraic identities, counterexamples and information isolation."""

import json
from copy import deepcopy
from statistics import median

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from research.hypogen2.analyst_numbers import replay
from research_app import analyst_numbers as model
from research_app.api import create_app
from research_app.store import Store


@pytest.fixture
def packet():
    return replay.packet("2330").model_dump(mode="json")


def generate(payload):
    return model.forecast(model.Packet.model_validate(payload))


@pytest.mark.parametrize("code", replay.CODES)
def test_balanced_paths_and_identification(code):
    packet = replay.packet(code)
    report = model.forecast(packet)
    old = packet.quarters[-1]
    base = report["scenarios"]["base"]
    first = base["quarters"][0]
    assert first["revenue_m"] == report["sales"]["lead"]["total_m"]
    assert report["identification"] == "unresolved"
    assert [s["case"] for s in report["hypotheses"]] == [
        "lower",
        "base",
        "upper",
        "same_sales",
    ]
    sales = []
    for s in report["scenarios"].values():
        assert [q["period"] for q in s["quarters"]] == [
            "2025Q3",
            "2025Q4",
            "2026Q1",
            "2026Q2",
        ]
        for q in s["quarters"]:
            scale = q["revenue_m"] / 100
            assert q["gross_m"] == pytest.approx(scale * q["gross_pct"])
            assert q["operating_m"] == pytest.approx(
                scale * (q["gross_pct"] - q["cost_pct"])
            )
            assert q["net_m"] == pytest.approx(
                q["operating_m"] + scale * q["below_pct"]
            )
            assert q["eps"] == pytest.approx(q["net_m"] / report["shares_m"])
        assert s["eps"] == pytest.approx(sum(q["eps"] for q in s["quarters"]))
        if s["price"] is not None:
            assert s["price"] == pytest.approx(s["eps"] * s["pe"])
        sales.append(s["totals"]["revenue_m"])
    assert sales == sorted(sales)
    checks = report["checks"]
    assert sum(checks["bridge"].values()) + old.eps == pytest.approx(first["eps"])
    assert first["eps"] + (checks["gross_parity_pct"] - first["gross_pct"]) * checks[
        "eps_per_pp"
    ] == pytest.approx(old.eps)
    assert first["eps"] + (checks["gross_breakeven_pct"] - first["gross_pct"]) * checks[
        "eps_per_pp"
    ] == pytest.approx(0)
    rival = checks["counterexample"]
    assert rival["revenue_m"] == first["revenue_m"]
    assert (rival["eps"] - old.eps) * (first["eps"] - old.eps) < 0
    spans = [item["eps_span"] for item in checks["questions"]]
    assert spans == sorted(spans, reverse=True)
    op = report["operating_paths"]
    assert len(op["paths"]) == 3
    for variant in op["paths"]:
        assert variant["volume_ratio"] * variant[
            "price_ratio"
        ] * old.revenue_m == pytest.approx(first["revenue_m"])
        assert variant["volume_ratio"] * variant["cost_ratio"] * (
            old.revenue_m - old.gross_m
        ) == pytest.approx(first["revenue_m"] - first["gross_m"])
    assert {100 * (s["volume_ratio"] - 1) > op["split_pct"] for s in op["paths"]} == {
        True,
        False,
    }


def test_issuer_guidance_is_for_one_quarter_only(packet):
    r = generate(packet)
    assert r["scenarios"]["base"]["quarters"][0]["operating_pct"] == 46.5
    assert r["scenarios"]["upper"]["quarters"][0]["gross_pct"] == 57.5
    assert r["guide_gap_m"] < 0
    mt = model.forecast(replay.packet("2454"))
    assert mt["scenarios"]["lower"]["quarters"][0]["cost_pct"] == 33
    assert mt["share_method"] == "implied_median"
    packet["guide"] = None
    without = generate(packet)
    assert (
        r["scenarios"]["base"]["quarters"][1:]
        == without["scenarios"]["base"]["quarters"][1:]
    )
    assert r["scenarios"]["base"]["eps"] != without["scenarios"]["base"]["eps"]


def test_monthly_pe_is_point_in_time_and_recomputed(packet):
    m = generate(packet)["market"]
    assert m["sample_size"] == 12
    for month in m["history"]:
        visible = [
            q for q in packet["quarters"] if q["published"][:7] <= month["month"]
        ]
        expected = month["close"] / sum(q["eps"] for q in visible[-4:])
        assert month["pe"] == pytest.approx(expected)
    assert m["multiples"]["base"] == median(v["pe"] for v in m["history"])
    packet["quarters"][-1]["eps"] *= 2
    packet["quarters"][-1]["net_m"] *= 2
    updated = generate(packet)["market"]
    assert updated["history"][:-1] == m["history"][:-1]
    assert updated["history"][-1]["pe"] != m["history"][-1]["pe"]


def test_after_publication_only(packet):
    from research.hypogen2.tw_earnings import replay as tw

    _, years = tw.archive()
    b = replay.packet("2330").sales.brief
    obs = tw.reveal(years, "2330", b, "2025-07")
    before = generate(packet)
    packet["sales"]["observations"] = [obs.model_dump(mode="json")]
    with pytest.raises(ValidationError):
        generate(packet)
    packet["as_of"] = "2025-09-20"
    packet["market"] = None
    after = generate(packet)
    assert after["sales"]["lead"]["months_m"][0] == obs.sales_m
    assert after["scenarios"]["base"]["eps"] != before["scenarios"]["base"]["eps"]
    assert after["scenarios"]["base"]["price"] is None


def test_insufficient_history_and_nonpositive_eps_abstain(packet):
    r = generate(packet)
    packet["market"]["closes"] = {"2025-07": 1160}
    brief = generate(packet)
    assert brief["market"]["status"] == "short_history"
    assert brief["scenarios"]["base"]["price"] is None
    assert brief["scenarios"]["base"]["eps"] == r["scenarios"]["base"]["eps"]
    packet["market"] = None
    assert generate(packet)["market"]["status"] == "missing_month_end_price"
    loss = model.forecast(replay.packet("2408"))
    assert loss["market"]["status"] == "nonpositive_trailing_eps"
    assert all(s["price"] is None for s in loss["scenarios"].values())
    actual = replay.review(loss)
    assert actual["eps_hit"] and not actual["profit_sign_hit"]
    assert actual["price_ape"] is actual["flat_price_ape"] is None


def test_break_even_does_not_make_a_multiple(packet):
    for q, eps in zip(packet["quarters"][-4:], [0.1, 0.2, -0.3, 0.0], strict=True):
        q["eps"] = eps
        q["net_m"] = q["shares_m"] * eps
    r = generate(packet)
    assert r["market"]["ttm_eps"] == 0
    assert r["market"]["multiples"] == {}
    assert r["scenarios"]["base"]["price"] is None


def test_missing_shares_do_not_erase_income(packet):
    for q in packet["quarters"][-4:]:
        q["shares_m"] = None
        q["eps"] = q["net_m"] = 0
    r = generate(packet)
    assert r["share_method"] == "unstable_or_missing"
    assert r["checks"]["questions"] == []
    assert r["scenarios"]["base"]["eps"] is None
    assert r["scenarios"]["base"]["quarters"][0]["gross_m"] > 0


@pytest.mark.parametrize(
    "path,value",
    [
        ("code", "2303"),
        ("unit", "USD_m"),
        ("as_of", "2025-07-01"),
        ("shares_m", 100),
        ("revenue_m", 400),
        ("gross_m", 990000),
        ("period", "2025Q3"),
        ("published", "2025-08-10"),
        ("published", "2025-06-30"),
        ("source", "javascript:alert(0)"),
        ("eps", float("nan")),
        ("net_m", True),
        ("review", {}),
        ("actual", 12.2),
        ("guide", {"gross_pct": [57, 55], "locator": "p.3"}),
    ],
)
def test_closed_schema_and_timing(packet, path, value):
    dest = packet["quarters"][-1] if path in packet["quarters"][-1] else packet
    dest[path] = value
    with pytest.raises(ValidationError):
        generate(packet)


def test_future_quote_and_wrong_scale_rejected(packet):
    packet["market"]["closes"]["2025-08"] = 1
    with pytest.raises(ValidationError):
        generate(packet)
    packet["market"] = None
    packet["quarters"][-2]["revenue_m"] *= 1000
    with pytest.raises(ValidationError):
        generate(packet)


def test_results_mutation_and_archive_isolation(packet, monkeypatch):
    original = replay.read
    frozen = generate(packet)

    def guarded(name):
        assert name != "outcomes.json"
        return original(name)

    monkeypatch.setattr(replay, "read", guarded)
    assert model.forecast(replay.packet("2330")) == frozen
    monkeypatch.setattr(replay, "read", lambda _: pytest.fail("custom read"))
    monkeypatch.setattr(replay.tw, "archive", lambda: pytest.fail("custom archive"))
    assert generate(packet) == frozen


@pytest.mark.parametrize(
    "wrong", ["code", "unit", "eps_basis", "period", "published", "month"]
)
def test_cross_join_blocked(wrong, monkeypatch):
    report = model.forecast(replay.packet("2330"))
    actual = deepcopy(replay.read("outcomes.json"))
    row = actual["2330"]
    if wrong == "month":
        row["price"]["month"] = "2026-08"
    elif wrong == "period":
        row["quarters"][0]["period"] = "2025Q2"
    elif wrong == "published":
        row["quarters"][0]["published"] = "2027-01-01"
    else:
        row[wrong] = "mismatch"
    monkeypatch.setattr(replay, "read", lambda _: actual)
    with pytest.raises(ValueError):
        replay.review(report)


def test_http_workbench_and_replay(tmp_path):
    with TestClient(create_app(Store(tmp_path / "db"))) as app:
        assert "/workbench/analyst-numbers" in app.get("/").text
        assert "分析師數字假說" in app.get("/workbench/analyst-numbers").text
        root = "/earnings/tw/analyst"
        assert app.get(root + "/0000").status_code == 404
        for code in replay.CODES:
            path = root + "/" + code
            packet = app.get(path + "?stage=input").json()
            draft = app.get(path).json()
            assert "review" not in draft and "actual_close" not in json.dumps(draft)
            assert app.post(root, json=packet).json() == draft
            packet["review"] = {}
            assert app.post(root, json=packet).status_code == 422
            update = app.get(path + "?stage=update").json()
            assert "review" not in update
            full = app.get(path + "?stage=review").json()
            v = full.pop("review")
            assert full == update
            assert len(full.pop("revision")["steps"]) == 2
            assert full == draft and len(v["errors"]) == 4
            if v["price_attribution"]:
                diff = (
                    v["actual"]["price"]["close"] - draft["scenarios"]["base"]["price"]
                )
                assert sum(v["price_attribution"].values()) == pytest.approx(diff)
    assert replay.read("results.json") == replay.evaluate()


def test_update_reads_two_months_and_keeps_estimate_immutable(monkeypatch):
    p = replay.packet("2408")
    original = model.forecast(p)
    source = replay.tw.amount
    seen = []

    def observe(years, code, index):
        seen.append(model.tw.ym(index))
        return source(years, code, index)

    monkeypatch.setattr(replay.tw, "amount", observe)
    monkeypatch.setattr(
        replay, "read", lambda _: pytest.fail("outcome used before review")
    )
    steps = replay.revision(p)["steps"]
    assert seen == ["2025-07", "2025-08"]
    assert model.forecast(p) == original
    first = original["scenarios"]["base"]["quarters"][0]
    assert steps[-1]["first"]["gross_pct"] == first["gross_pct"]
    assert steps[-1]["first"]["eps"] < first["eps"] < 0
    assert steps[-1]["first"]["revenue_m"] > first["revenue_m"]


def test_offline_html():
    from research.hypogen2.analyst_numbers.offline import render

    page = render()
    assert '<script type="application/json" id="examples">' in page
    assert "/workbench-assets/" not in page
    assert 'id="update"' in page


@pytest.mark.parametrize("code", replay.CODES)
def test_same_revenue_revision_cost_endpoints(code):
    p = replay.packet(code)
    original = model.forecast(p)
    assert original["revision_paths"] is None
    prior = original["scenarios"]["base"]["quarters"][0]
    for step in replay.revision(p)["steps"]:
        change = step["revision_paths"]
        a, b = change["volume_only"], change["price_only"]
        assert a["revenue_m"] == b["revenue_m"] == step["first"]["revenue_m"]
        assert a["gross_pct"] == prior["gross_pct"]
        assert b["revenue_m"] - b["gross_m"] == pytest.approx(
            prior["revenue_m"] - prior["gross_m"]
        )
        assert b["net_m"] - a["net_m"] == pytest.approx(
            change["revision_m"] * (1 - prior["gross_pct"] / 100)
        )
        t = change["zero_profit_price_share_pct"]
        if t is not None:
            assert 0 <= t <= 100
            assert a["net_m"] + t / 100 * change["net_spread_m"] == pytest.approx(
                0, abs=1e-8
            )
        if code == "2408" and step["evidence"]["month"] == "2025-08":
            assert a["eps"] < 0 < b["eps"] and change["profit_positive_above"]
            assert t == pytest.approx(65.8678, abs=0.0001)
