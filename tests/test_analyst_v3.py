"""V3 point-in-time controls and published denominators."""

import hashlib
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from research.hypogen2.analyst_v3 import replay
from research_app import analyst_v2 as v2
from research_app import analyst_v3 as v3
from research_app.desk.examples import example
from research_app.desk.workflow import Submission, generate


def packet():
    return Submission(request_id="test-forecast-1", **example())


def history(n):
    return [
        v3.Feedback(
            str(i + 1000), "合成材料", "2025Q2", date(2025, 8, 12), 2, True, 0.02
        )
        for i in range(n)
    ]


def test_v2_frozen_and_nonidentifiability():
    inp = packet().data
    r = v3.forecast(inp)
    assert r["v2"] == v2.forecast(inp.packet)["v2"]
    assert r["drivers"]["status"] == "unresolved"
    assert r["drivers"]["alternatives"]
    assert r["weights"]["incremental_weight"] == 0.5
    assert r["screen"]["call"] == "to_profit"
    assert r["point_turn"]["crossing"] == "no_cross"
    assert "turn_disagreement" in r["triggers"]
    assert r["interval"] == {"status": "cold_start", "n": 0}


@pytest.mark.parametrize(("budget", "count"), [(0, 0), (1, 1), (2, 2), (3, 3), (5, 3)])
def test_retrieval_and_identity(budget, count):
    s = packet().model_copy(update={"budget": budget})
    r = generate(s, [])
    assert len(r["rechecks"]) == count
    assert len(r["unused"]) == 3 - count
    a = r["previous"]
    b = r["v3"]
    for lead in [r["drivers"]["lead"], *r["drivers"]["alternatives"]]:
        assert a["revenue_m"] * lead["volume_ratio"] * lead[
            "price_ratio"
        ] == pytest.approx(b["revenue_m"])
        assert (a["revenue_m"] - a["gross_m"]) * lead["volume_ratio"] * lead[
            "cost_ratio"
        ] == pytest.approx(b["revenue_m"] - b["gross_m"])
    assert b["eps"] * r["shares_m"] == pytest.approx(b["net_m"])
    if count == 3:
        assert r["drivers"]["status"] == "conditional_on_evidence"
        assert b["gross_pct"] == 14.9
        assert r["rechecks"][1]["after_eps"] - r["rechecks"][1][
            "before_eps"
        ] == pytest.approx(12 / 100)


@pytest.mark.parametrize(
    "field,value",
    [
        ("code", "0099"),
        ("period", "2026Q1"),
        ("obtained", "2025-09-21"),
        ("published", "2025-09-14"),
        ("source", "http://example.org/foo"),
        ("value", float("nan")),
    ],
)
def test_catalog_all_receipts_checked_even_if_unselected(field, value):
    data = example()
    data["catalog"][0][field] = value
    data["budget"] = 0
    with pytest.raises(ValidationError):
        Submission(request_id="test-forecast-2", **data)


def test_reject_cross_field_inconsistency():
    s = packet()
    gm, _, vol = s.catalog
    for field in ["price_ratio", "unit_cost_ratio"]:
        extra = vol.model_copy(update={"field": field, "value": 2})
        inp = v3.Input(
            packet=s.data.packet, sector=s.data.sector, evidence=[gm, vol, extra]
        )
        with pytest.raises(ValueError):
            v3.forecast(inp)
    with pytest.raises(ValidationError):
        v3.Input(packet=s.data.packet, sector=s.data.sector, evidence=[gm, gm])


def test_peer_hierarchy_has_no_future_or_unmatched_feedback():
    s = packet()
    own = replace(history(1)[0], code="0001", incremental_better=False)
    visible = [*history(9), own]
    bad = [
        replace(own, budget=1),
        replace(own, target="2025Q3"),
        replace(own, available=date(2025, 10, 1)),
    ]
    r = v3.forecast(s.data, visible)
    assert r == v3.forecast(s.data, visible + bad)
    assert r["weights"]["global_n"] == 10
    assert r["weights"]["peer_n"] == 9
    assert r["weights"]["issuer_n"] == 1
    assert 0.5 < r["weights"]["incremental_weight"] < 1
    with pytest.raises(ValueError, match="重複"):
        v3.forecast(s.data, visible + [own])


def test_interval_requires_a_real_rank_and_retains_coverage_flags():
    data = packet().data
    assert v3.forecast(data, history(8))["interval"]["status"] == "cold_start"
    r = v3.forecast(data, history(9))
    assert r["interval"]["pool"] == "all"
    assert r["interval"]["upper"] == pytest.approx(
        r["v3"]["eps"] + 0.02 * r["v3"]["revenue_m"] / 100
    )
    assert "interval_crosses_zero" in r["triggers"]
    assert v3.forecast(data, history(20))["interval"]["pool"] == "sector"


def test_no_signal_on_insufficient_operating_history():
    rows = [v3.OperatingRow(100, 50, 25, 1)] * 4
    reg = v3.regime([1] * 12, [])
    assert reg["status"] == "insufficient"
    assert v3.screen(rows, 110, reg)["call"] is None


def test_frozen_protocol_and_replay():
    root = Path(__file__).resolve().parents[1]
    for line in (replay.ROOT / "manifest.sha256").read_text().splitlines():
        expected, name = line.split()
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == expected
    out = replay.original()
    assert out == json.loads((replay.ROOT / "core.json").read_text())
    assert all(
        row["original_57"]["all"]["n"] == 57 and row["development_4"]["all"]["n"] == 4
        for row in out.values()
    )


def test_external_denominators_are_explicit():
    scores = json.loads((replay.ROOT / "extension.json").read_text())["scores"]
    for cohort in scores.values():
        assert len(cohort["by_issuer"]) == 30
        a = cohort["all"]
        assert sum(a["input_gaps"].values()) + a["full_n"] == a["n"] == 180
        assert (
            a["matched_eps_n"]
            == sum(row["matched_eps_n"] for row in cohort["by_issuer"].values())
            == 46
        )
        assert a["matched_issuers"] == 14
        assert a["all_screen"]["actual"] == 25
        assert a["all_screen"]["scored"] + a["all_screen"]["abstain"] == 180
        assert a["v3_point_turn"]["scored"] == a["matched_eps_n"]
        assert a["interval"]["n"] <= a["matched_eps_n"]


@pytest.mark.parametrize(
    ("field", "driver"),
    [("price_ratio", "price_ratio"), ("unit_cost_ratio", "cost_ratio")],
)
def test_recheck_can_substitute_independent_price_or_cost_for_missing_volume(
    field, driver
):
    raw = example()
    src = {
        **raw["catalog"][-1],
        "field": field,
        "value": 1.017,
        "locator": "合成替代證據",
        "source": "https://example.org/" + field,
    }
    raw.update(catalog=[src], budget=1)
    req = Submission(request_id="fallback-price-01", **raw)
    result = generate(req, [])
    assert result["rechecks"][0]["field"] == field
    assert result["drivers"]["status"] == "conditional_on_evidence"
    assert result["drivers"]["lead"][driver] == pytest.approx(1.017)
    assert not result["unused"]
    raw["budget"] = 0
    other = generate(Submission(request_id="fallback-price-02", **raw), [])
    assert other["drivers"]["status"] == "unresolved"
    assert other["unused"] == [field]
