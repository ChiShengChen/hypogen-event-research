import json
from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from research import economic_eval as ev, statement_generation as gen, statement_run as run
from research import statement_evaluation as se, statement_paths as paths, statement_study as study


@pytest.fixture
def snap():
    return gen.Snapshot(
        id="demo",
        issuer="Demo",
        cutoff="2024-08-02",
        target="FY24 Q4",
        deadline="2025-03-01",
        low_m=90,
        high_m=110,
        margin_reference=".35",
        evidence={
            "G": {"source": "demo source", "available": "2024-08-01", "text": "合併營收指引與毛利率指引"}
        },
    )


def branch(s, axis="gross_margin", flags=(65, 35)):
    return {
        "axis": axis,
        "paths": [
            {
                "driver": d,
                "condition": s + d,
                "mechanism": "機制" + s + d,
                "citation": "G",
                "quote": "合併營收指引",
                "confound": "費用",
                "follow_up": "查營收附註",
                "p_high": p,
            }
            for d, p in zip(("mix", "volume"), flags)
        ],
        "gap": "",
    }


@pytest.fixture
def raw():
    return {"forecast": {"below": 20, "within": 50, "above": 30}, **{s: branch(s) for s in gen.STANCES}}


def actual(**kw):
    d = dict(
        id="demo",
        issuer="Demo",
        target="FY24 Q4",
        period_end="2024-12-31",
        reported="2025-01-30",
        revenue_m=100,
        gross_profit_m=35,
        op_income_m=1,
        eps=-0.1,
        source="report",
    )
    return paths.Actual(**(d | kw))


def test_data_boundary(snap):
    with pytest.raises(ValidationError):
        gen.Snapshot.model_validate(snap.model_dump() | {"actual": 101})
    bad = snap.model_dump()
    bad["evidence"]["G"]["available"] = "2024-08-03"
    with pytest.raises(ValidationError):
        gen.Snapshot.model_validate(bad)
    cases = study.inputs()
    assert len(cases) == 18 and len({c.issuer for c in cases}) == 6
    for c in cases:
        assert not {"actual_date", "revenue_m", "eps", "far_end", "actual_source"} & c.packet().keys()
        assert all(s.available <= c.cutoff for s in c.evidence.values())


def test_four_stances_one_call_and_offline_receipts(tmp_path, snap, raw):
    calls = []

    def fake(model, prompt, schema):
        calls.append(prompt)
        assert set(schema["properties"]) == {"forecast", "bull", "base", "bear", "wait"}
        return raw, {"seconds": 0.1}

    a = run.generate(snap, tmp_path, "paired", "model", 1, fake)
    b = run.generate(snap, tmp_path, "paired", "model", 0, fake)
    assert a == b and len(calls) == 1
    assert [len(k["cases"]) for k in a["stance_cases"]] == [2] * 4
    assert all(g["separable"] and g["bits"] > 0 for g in a["groups"].values())
    assert "actual_date" not in calls[0] and "gross_profit_m" not in calls[0]
    assert run.settle(tmp_path, snap.deadline, actual())["compatible_driver"] == "volume"
    with pytest.raises(ValueError):
        run.generate(snap, tmp_path, "direct", "model", 1, fake)
    (tmp_path / "locked.json").write_text("{}")
    with pytest.raises(ValueError):
        run.settle(tmp_path, snap.deadline, actual())


def test_evidence_and_repetition(snap, raw):
    raw["base"]["paths"][1]["quote"] = "無法在原文找到的數字"
    raw["bear"]["paths"][1]["citation"] = "future"
    raw["wait"]["paths"][0]["mechanism"] = raw["bull"]["paths"][0]["mechanism"]
    raw["bull"]["paths"][1]["driver"] = "mix"
    z = paths.lock(snap, raw)
    assert all(not v["separable"] for v in z["groups"].values())
    assert len(z["groups"]["bear"]["paths"]) == 1
    assert "unverified_quote" in z["groups"]["base"]["errors"][0]
    assert "duplicate" in z["groups"]["wait"]["errors"][0]


def test_empty_branch_does_not_count_and_conflicting_evidence_not_imputed(snap, raw):
    raw["wait"] = dict(axis="eps", paths=[], gap="缺公開資訊")
    raw["bear"] = branch("bear", flags=(51, 50))
    raw["bull"] = branch("bull", flags=(70, 70))
    a = paths.lock(snap, raw)
    assert not a["groups"]["wait"]["paths"] and not a["stance_cases"][-1]["cases"]
    assert not a["groups"]["bear"]["separable"] and a["groups"]["bull"]["bits"] == 0
    assert paths.resolve(snap, a, actual(revenue_m=120), snap.deadline)["compatible_driver"] is None
    assert paths.resolve(snap, a, actual(gross_profit_m=None), snap.deadline)["compatible_driver"] is None


@pytest.mark.parametrize("revenue,expected", [(89, "bear"), (90, "base"), (110, "base"), (111, "bull")])
def test_revenue_band_and_wait(snap, raw, revenue, expected):
    d = paths.resolve(snap, paths.lock(snap, raw), actual(revenue_m=revenue), snap.deadline)
    assert d["stance"] == expected
    if revenue == 90:
        assert d["rps"] == pytest.approx((0.2**2 + 0.3**2) / 2)
        assert d["compatible_driver"] == "mix"


def test_absence_deadline_and_wrong_scope(snap, raw):
    frozen = paths.lock(snap, raw)

    def status(a, t=snap.deadline):
        return paths.resolve(snap, frozen, a, t)["status"]

    assert status(actual(), date(2025, 1, 1)) == "pending"
    assert status(None, snap.deadline + timedelta(days=1)) == "not_reported"
    assert status(actual(reported="2025-03-02"), date(2025, 3, 2)) == "late"
    assert status(actual(revenue_m=None)) == "missing_revenue"
    with pytest.raises(ValueError):
        status(actual(target="FY24 Q3"))
    with pytest.raises(ValueError):
        status(actual(issuer="other"))
    with pytest.raises(ValueError):
        status(actual(), snap.cutoff - timedelta(days=1))
    with pytest.raises(ValueError):
        paths.resolve(snap.model_copy(update={"id": "tampered"}), frozen, actual(), snap.deadline)


def test_invalid_probabilities(snap, raw):
    raw["forecast"]["within"] = 10
    res = paths.resolve(snap, paths.lock(snap, raw), actual(), snap.deadline)
    assert res["rps"] == 1 and res["top_credit"] == 0 and not res["valid_probabilities"]


def test_unblind_swaps_and_abstains():
    yes = {s: {"linked": True, "distinct": True} for s in gen.STANCES}
    no = {s: {"linked": False, "distinct": False} for s in gen.STANCES}
    votes = [dict(vote="A", A=yes, B=no), dict(vote="B", A=no, B=yes)]
    win, scores = se.unblind(["paired", "direct"], votes, "paired")
    assert win == "paired" and all(r["linked"] for r in scores["paired"]["base"])
    votes[1]["vote"] = "A"
    assert se.unblind(["paired", "direct"], votes, "paired")[0] == "tie"
    with pytest.raises(ValueError):
        se.unblind(["paired", "direct"], votes[:1], "paired")


def test_companyfacts_vintage_gross_margin_and_eps(snap):
    q = dict(start="2024-10-01", end="2024-12-31", filed="2025-02-01", accn="a", form="10-K")
    annual = q | {"start": "2024-01-01", "val": 2.1}
    nine = annual | {"end": "2024-09-30", "filed": "2024-10-30", "accn": "q3", "val": 1.2}
    us = {
        "Revenues": {
            "units": {
                "USD": [q | {"val": 100000000}, q | {"val": 110000000, "filed": "2025-02-15", "accn": "b"}]
            }
        },
        "GrossProfit": {"units": {"USD": [q | {"val": 35000000}]}},
        "OperatingIncomeLoss": {"units": {"USD": [q | {"val": 1234, "accn": "b", "filed": "2025-02-15"}]}},
        "EarningsPerShareDiluted": {"units": {"USD/shares": [annual, nine]}},
    }
    data = {"cik": 123, "facts": {"us-gaap": us}}
    end = date(2024, 12, 31)
    assert paths.from_companyfacts(snap, data, end, date(2025, 1, 31), 123) is None
    out = paths.from_companyfacts(snap, data, end, snap.deadline, 123)
    assert out.revenue_m == 100 and out.gross_profit_m == 35 and out.op_income_m is None and out.eps is None
    assert paths.signals(snap, out)["gross_margin"] is False
    with pytest.raises(ValueError):
        paths.from_companyfacts(snap, data, end, snap.deadline, 999)


def test_v12_audit_and_balanced_design():
    a = se.archive_counts()
    assert len(a) == 96 and not any(x[s] == 2 for x in a for s in gen.STANCES)
    assert sum(all(x[s] for s in gen.STANCES) for x in a) == 46
    plan = study.design(study.inputs())
    for j in study.JUDGES:
        assert sum(a[0] == "direct" for k, a in plan["order"].items() if k.endswith("-" + j)) == 9


def test_bridge_resolves_contributions_and_abstains_on_ties(snap, raw):
    from research.statement_bridge import Matched, Prior

    p = Prior(
        issuer="Demo",
        period_end="2023-12-31",
        reported="2024-01-15",
        revenue_m=100,
        gross_profit_m=30,
        op_income_m=10,
        source="prior Q4",
    )
    c = Matched(**snap.model_dump(), prior=p)
    for s in gen.STANCES:
        raw[s]["axis"] = "bridge"
        raw[s]["paths"][0]["driver"] = "gross_margin"
        raw[s]["paths"][1]["driver"] = "net_burden"
    plan = run.lock_answer(c, raw)
    a = actual(op_income_m=12)
    b = c.bridge_terms(a)
    assert b["gross_pp"] == 5 and b["burden_pp"] == 3 and b["operating_pp"] == 2
    assert paths.resolve(c, plan, a, c.deadline)["compatible_driver"] == "gross_margin"
    assert paths.resolve(c, plan, actual(op_income_m=10), c.deadline)["compatible_driver"] is None
    assert paths.resolve(c, plan, actual(op_income_m=8), c.deadline)["compatible_driver"] == "net_burden"
    assert paths.resolve(c, plan, actual(op_income_m=None), c.deadline)["compatible_driver"] is None
    with pytest.raises(ValidationError):
        Matched(**snap.model_dump(), prior=p.model_copy(update={"reported": date(2024, 10, 1)}))
    with pytest.raises(ValueError):
        c.bridge_terms(actual(period_end="2024-09-30"))


def test_event_columns_across_paired_studies_are_not_dropped(tmp_path):
    import csv

    filename = tmp_path / "pairs.csv"
    se.write_csv(filename, [{"direct": 0, "grounded": 0}, {"direct": 0, "paired": 1}])
    with filename.open() as f:
        rows = list(csv.DictReader(f))
    assert rows[1]["paired"] == "1" and rows[0]["paired"] == ""


def test_historical_matched_subset():
    from research.statement_bridge import subset

    cases = subset()
    assert len(cases) == 6
    assert all(x.prior.reported < x.cutoff and x.prior.issuer == x.issuer for x in cases)
    assert all("actual_date" not in x.packet() for x in cases)
