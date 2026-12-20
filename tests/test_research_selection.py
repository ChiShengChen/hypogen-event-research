"""R5 selection, one-step evidence, data separation and blinded review regressions."""

import json
from copy import deepcopy

import pytest

from research.hypogen2.reasoning_r2.sources import encode, put, read
from research.hypogen2.reasoning_r3.sources import calendar
from research.hypogen2.reasoning_r5 import blind, diagnostics, evidence, pipeline, score
from research_app import research_selection as rs
from research_app.hypothesis_generation import generate


@pytest.fixture
def demo():
    return (
        read(pipeline.HERE / "model.json"),
        read(pipeline.GENERATOR),
        read(pipeline.HERE / "example.json"),
    )


@pytest.mark.parametrize("q", [2, 3])
def test_frozen_r4_menu_and_score_invariants(demo, q):
    model, g, h = demo
    if q == 3:
        h["2026Q2"] = deepcopy(h["2025Q2"])
    before = deepcopy(h)
    out = rs.select(model, g, h, 2026, q)
    assert h == before
    assert out["menu"] == generate(g, h, 2026, q)
    decision = out["decision"]
    scores = decision["scores"]
    assert sum(v["win"] for v in scores.values()) == pytest.approx(1.0)
    assert all(0 <= v["tail"] <= 1 and v["regret"] >= 0 for v in scores.values())
    assert decision["hit"] == max(scores, key=lambda n: scores[n]["win"])
    assert out["selected"] == min(scores, key=lambda n: scores[n]["regret"])
    assert out["alert"] == (scores[out["selected"]]["tail"] >= rs.ALERT)
    assert rs.select(model, g, dict(reversed(list(h.items()))), 2026, q) == out


def test_exclude_overlap_and_unseen_periods(demo):
    m, g, h = demo
    with pytest.raises(ValueError, match="overlaps"):
        rs.select(m, g, h, 2025, 2)
    with pytest.raises(ValueError, match="history"):
        rs.select(m, g, dict(h, **{"2026Q2": h["2025Q2"]}), 2026, 2)
    with pytest.raises(ValueError, match="cost"):
        rs.select(m, g, h, 2026, 2, cost=float("nan"))
    m["schema"] = "other"
    with pytest.raises(ValueError, match="selector"):
        rs.select(m, g, h, 2026, 2)


def test_single_query_has_counterexample_and_no_answer_fallback(demo):
    calls = []

    def acquire(field):
        calls.append(field)
        return {"state": "low", "field": field}

    p = rs.select(*demo, 2026, 2, lookup=acquire)
    d = p["decision"]
    assert calls == ["inventory"]
    assert d["options"]["inventory"]["value"] > d["cost"]
    assert d["error"] != p["selected"]
    assert p["selected"] == d["options"]["inventory"]["counterexample"]["challenger"]
    assert rs.apply(d, {"state": "missing", "field": "inventory"}) == d["error"]
    assert rs.apply(d) == d["error"]
    with pytest.raises(ValueError, match="response"):
        rs.apply(d, {"state": "low", "field": "receivables"})
    no = rs.select(*demo, 2026, 2, cost=1e6, lookup=acquire)
    assert not no["decision"]["ask"] and len(calls) == 1
    assert no["evidence"] is None and no["selected"] == d["error"]


def test_centered_value_matches_weighted_cost_improvement(demo):
    p = rs.select(*demo, 2026, 2)
    d = p["decision"]
    for field, option in d["options"].items():
        probs = demo[0]["queries"][field]["mass"]
        for n, v in d["scores"].items():
            assert sum(
                w * option["relative"][s][n]
                for w, s in zip(probs, rs.STATES, strict=True)
            ) == pytest.approx(v["regret"])
        after = sum(
            w * min(option["relative"][s].values())
            for w, s in zip(probs, rs.STATES, strict=True)
        )
        assert d["scores"][d["error"]]["regret"] - after == pytest.approx(
            option["value"]
        )
        assert option["value"] >= 0


def test_no_information_no_lookup(demo):
    m, g, h = demo
    for query in m["queries"].values():
        for state in rs.STATES[1:]:
            query[state] = [0.0] * len(query[state])
    assert (
        rs.select(m, g, h, 2026, 2, lookup=lambda k: pytest.fail(k))["decision"]["ask"]
        is None
    )
    m["queries"]["inventory"]["mass"] = [1.0, 0.0, 0.0, 0.0]
    with pytest.raises(ValueError, match="weights"):
        rs.select(m, g, h, 2026, 2)


def filing_fixture():
    filings = {}
    rows = []
    for year, value in [(2025, 10), (2026, 20)]:
        ref = {
            "filed": f"{year}-05-01",
            "end": f"{year}-03-31",
            "accession": str(year),
            "level": {"R": 100},
        }
        filings[f"{year}Q1"] = ref
        rows.append(
            {
                "form": "10-Q",
                "accn": ref["accession"],
                "filed": ref["filed"],
                "end": ref["end"],
                "val": value * 1000000,
            }
        )
    return {"InventoryNet": {"units": {"USD": rows}}}, filings


@pytest.mark.parametrize(
    "modified",
    [
        {"filed": "2026-08-01"},
        {"accn": "another"},
        {"form": "10-Q/A"},
        {"end": "2026-06-30"},
        {"start": "2026-01-01"},
    ],
)
def test_exact_instant_same_original_filing_only(modified):
    raw, periods = filing_fixture()
    rows = raw["InventoryNet"]["units"]["USD"]
    rows.append(dict(rows[-1], **modified, val=1))
    result = evidence.lookup(raw, periods, 2026, 2, "inventory")
    assert result["change"] == pytest.approx(0.10) and result["state"] == "high"
    assert result["values"] == [10.0, 20.0]
    assert evidence.lookup(raw, periods, 2026, 2, "receivables")["state"] == "missing"
    rows.append(dict(rows[1], val=1))
    assert evidence.lookup(raw, periods, 2026, 2, "inventory")["state"] == "missing"
    periods["2026Q1"]["filed"] = "2026-06-01"
    with pytest.raises(ValueError, match="late"):
        evidence.lookup(raw, periods, 2026, 2, "inventory")


def test_risk_counts_and_missing_outcomes():
    r = score.risk_summary([(0.1, 0), (0.20, 1), (0.3, 0), (0.1, 1)], 0.5)
    assert r["precision"] == r["recall"] == 0.5
    assert r["flagged"] == r["extremes"] == 2
    assert r["constant_brier"] == 0.25
    missing = score.measure(None, None, None)
    assert score.summarize([missing])["first"] == 0
    assert score.summarize([missing])["loss"] is None
    assert score.risk_summary([], 0.1)["recall"] is None


def test_exploratory_fallback_does_not_modify_primary(demo):
    p = rs.select(*demo, 2026, 2)
    for flag in (True, False):
        p["alert"] = flag
        before = deepcopy(p)
        assert diagnostics.fallback(p) == (
            p["menu"]["picks"]["error"] if flag else p["selected"]
        )
        assert p == before


def test_reversible_case_masking_equal_tokens_and_judge_orders(demo):
    pytest.importorskip("tiktoken")
    p = rs.select(*demo, 2026, 2)
    entry = {
        "cik": "hidden company",
        "pred": p,
        "key": dict(zip(blind.LETTERS, sorted(p["menu"]["candidates"]), strict=True)),
        "H": [blind.compact(demo[2][i]) for i in calendar(2026, 2)],
        "signal": None,
    }
    entries = {f"F{i + 1:02}": entry for i in range(34)}
    packets = blind.tasks(entries)
    assert len(packets) == 4 and packets[0] != packets[2]
    assert "hidden company" not in "".join(packets)
    assert blind.count(packets[0]) == blind.count(packets[2])
    a, b = [json.loads(packets[n].splitlines()[1]) for n in (0, 2)]
    for n in blind.LETTERS:
        assert a["choices"][n][:-1] == b["choices"][n][:-1]
        assert b["choices"][n][-1] == "000000000"
    replies = {
        arm: {k: ["A", "營收增1", "若低於9則B"] for k in list(entries)[:32]}
        for arm in blind.ARMS
    }
    maps = []
    for j in (0, 1):
        prompt, key = blind.material(entries, replies, j)
        assert "hidden company" not in prompt
        assert "000000000" not in prompt
        maps.append({v["id"]: v["order"] for v in key.values()})
        assert sum(v["order"][0] == "assisted" for v in key.values()) == 16
        assert len(key) == 34
    assert all(maps[0][k] == maps[1][k][::-1] for k in entries)
    assert not blind.valid(["F01", "A", "長" * 27, "test"])


def test_chain_seals(tmp_path):
    for f in (
        *pipeline.cohort.LOCKS,
        "slate.json",
        "historical.json",
        "inputs.json",
        "audit.json",
        "evidence2.json",
        "q2.json",
        "evidence3.json",
        "q3.json",
        "ballots.json",
        "targets2.json",
        *[f"task{i}.txt" for i in range(4)],
    ):
        put(tmp_path / f, {})
    for q in (2, 3):
        put(tmp_path / f"q{q}_lock.json", pipeline.lock(tmp_path, q))
        pipeline.validate(tmp_path, q)
    (tmp_path / "task1.txt").write_bytes(encode(["edited"]))
    with pytest.raises(ValueError, match="mismatch"):
        pipeline.validate(tmp_path, 3)


def test_reject_training_leakage_and_small_groups(demo):
    pytest.importorskip("numpy")
    from research.hypogen2.reasoning_r5 import learn

    with pytest.raises(ValueError, match="training period"):
        learn.samples([{"history": demo[2], "year": 2026, "quarter": 2}])
    with pytest.raises(ValueError, match="incomplete menu"):
        learn.matrices([{"x": [[1.0]]}])
    with pytest.raises(ValueError, match="empty"):
        learn.matrices([])
