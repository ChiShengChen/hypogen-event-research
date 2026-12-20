import json
import os
from pathlib import Path

import pytest

from research.hypogen2.analyst_v3 import replay as old
from research.hypogen2.desk_v56 import audit
from research.hypogen2.desk_v56 import replay as r
from research.hypogen2.desk_v56 import snapshots as snap
from research_app.tw_earnings import ym


def mock():
    return {
        "name": "測試股份",
        "sector": "測試",
        "monthly": "https://example.org/revenue",
        "quarterly": "https://example.org/earnings",
        "quarters": {old.period_at(i): [300, 60, 30, 20, 0.2] for i in range(16)},
        "shares": {old.period_at(i): 100 for i in range(16)},
        "reasons": {},
        "discrepancies": {},
        "m": {ym(2022 * 12 + j): 100000 for j in range(48)},
    }


def test_unseen_target_label_and_future_months_cannot_affect_predictions():
    firm = mock()
    a = r.evaluate("D", {"1234": firm}, 2, [9])
    firm["quarters"]["2024Q2"] = [300, 150, 110, 100, 1]
    firm["m"]["2024-06"] = 200000000
    b = r.evaluate("D", {"1234": firm}, 2, [9])
    assert a[2] == b[2] and a[0][0]["actual"] != b[0][0]["actual"]
    assert "actual" not in a[2][0]
    del firm["quarters"]["2024Q2"]
    z = r.evaluate("D", {"1234": firm}, 2, [9])
    assert z[2] == a[2] and z[1]["1234-2024Q2"] == "missing_label"


def test_no_sibling_outcome_in_same_quarter():
    p = {"1234": mock(), "4321": mock()}
    _, _, a = r.evaluate("D", p, 2, [9])
    p["1234"]["quarters"]["2024Q2"] = [300, 250, 150, 100, 1]
    _, _, b = r.evaluate("D", p, 2, [9])
    assert a == b and len(a) == 2


def test_monthly_tolerance_is_not_relaxed():
    d = mock()
    d["m"]["2024-03"] += 5000
    r.packet("1234", d, 9, 2)
    d["m"]["2024-03"] += 1
    with pytest.raises(r.Blocked, match="reconciliation"):
        r.packet("1234", d, 9, 2)


def test_residual_pool_separates_time_and_months():
    x = {
        "period": "2025Q2",
        "budget": 2,
        "sector": "11",
        "v6": 3,
        "scale": 1,
        "actual": 6,
    }
    assert r.band([x] * 20, x, "v6") is None
    before = x | {"period": "2024Q4", "v6": 1, "actual": 2}
    assert r.band([before] * 8 + [before | {"budget": 1}], x, "v6") is None
    assert r.band([before] * 9, x, "v6") == [2, 4]


def test_audit_and_annual_vs_quarter_logic():
    ledger = snap.load(snap.ROOT / "ledger.json")
    assert len(ledger["all_gaps"]) == 74 and len(ledger["windows"]) == 84
    assert len({t for x in ledger["focus"] for t in x["sole"]}) == 12
    assert [x["q_minus_months_k"] for x in ledger["focus"]] == [
        167614,
        19492,
        1650499,
        106755,
    ]
    for x in ledger["focus"]:
        assert x["annual_gap_k"] - x["first_9m_gap_k"] == x["q_minus_months_k"]
        assert x["after_k"] == x["before_k"] and x["adjustment_k"] is None
        for check in x["checks"]:
            assert round(check["owner_k"] / check["weight_k"], 2) == check["basic_eps"]
            assert check["note"]["page"] > 0
    for s in ledger["steel"]:
        assert s["owner_k"] - s["preferred_k"] == s["basic_k"]
        if s["scope"] == "FY":
            assert s["eps_as_in_v4"] is None
        else:
            assert round(s["implied"], 2) == s["eps_as_in_v4"]
    assert ledger["formosa"]["accepted"] and ledger["formosa"]["first_visible"] is None
    assert ledger["v5"]["2"]["metrics"]["matched_eps_n"] == 90
    assert ledger["v5"]["2"]["pair"]["lost"]["n"] == 0


def test_results_are_paired_and_do_not_promote():
    t = snap.load(snap.ROOT / "results.json")
    assert (
        t["prior"]["A2"]["v6"] == pytest.approx(0.631372)
        and t["prior"]["B2"]["n"] == 57
    )
    assert not t["promote"]
    assert t["main"]["CD"]["n"] == sum(t["main"][k]["n"] for k in ["C", "D"])
    for k in ["C", "D"]:
        for b in [0, 1]:
            x = t["months"][k + str(b)]
            assert x["v4"] == x["v6"]
        m = t["main"][k]
        assert m["n"] == sum(z["n"] for z in m["by_issuer"].values())
        assert not m["gates"]["prospective"]
        assert sum(t["missing"][k + "2"].values()) == t["mismatch"][k]["all"]
        assert m["intervals"]["v4"]["n"] == m["intervals"]["v6"]["n"]


def test_private_inputs_when_available():
    path = os.getenv("HYPOGEN_V4_SNAPSHOTS")
    if not path or not (Path(path) / "notes").exists():
        pytest.skip("private notes not provided")
    assert json.loads(json.dumps(audit.build(Path(path)))) == snap.load(
        snap.ROOT / "ledger.json"
    )


def test_strict_replay_and_interval_support():
    result = snap.load(snap.ROOT / "results.json")
    strict = snap.load(snap.ROOT / "strict.json")
    assert result["historical_pass"] and not result["promote"]
    assert (
        strict["paired"]["shared"] + strict["paired"]["lost"]
        == result["main"]["CD"]["n"]
    )
    assert strict["paired"]["added"] == 0
    assert strict["clean_replay"]["v6"] < strict["clean_replay"]["v4"]
    assert (
        strict["clean_replay"]["n"]
        == strict["C"]["clean"]["n"] + strict["D"]["clean"]["n"]
    )
    v = snap.load(snap.ROOT / "intervals.json")["CD"]
    assert len({r["n"] for r in v.values()}) == 1
    assert (
        v["v6_revenue"]["coverage"]
        == result["main"]["CD"]["intervals"]["v6"]["coverage"]
    )
