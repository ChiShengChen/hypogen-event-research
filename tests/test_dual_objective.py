"""Synthetic decision, time split, lock and scoring regressions for R3."""

import json
from copy import deepcopy

import pytest

from research.hypogen2.reasoning_r3 import pipeline, score, sources
from research_app.dual_objective import (
    NAMES,
    OBJECTIVES,
    SCHEMA,
    decide,
    describe,
    predict,
)
from research_app.reasoning_rank import rank


@pytest.fixture
def history():
    return sources.read(pipeline.HERE / "example.json")


@pytest.fixture
def model():
    return sources.read(pipeline.HERE / "model.json")


def test_menu_reproduces_r2(history):
    r = describe(history, 2026, 2)
    before = rank(history)
    assert r["r2"] == before["picks"]
    assert r["forecasts"] == {k: v["forecast"] for k, v in before["cards"].items()}
    shifted = {f"{int(k[:4]) - 7}{k[4:]}": v for k, v in history.items()}
    assert r == describe(shifted, 2019, 2)


def test_public_model(history, model):
    d = predict(model, history, 2026, 2)
    assert d["different"] and d["picks"] == {"hit": "recent", "error": "damped"}
    cards = d["candidates"]
    assert sum(c["win_probability"] for c in cards.values()) == pytest.approx(1)
    assert d["estimated_win_gain"] > 0 and d["estimated_loss_cost"] > 0
    for a in OBJECTIVES:
        x = predict(model, history, 2026, 2, objective=a)
        assert x["name"] == d["orders"][a][0]
        assert x["forecast"] == cards[x["name"]]["forecast"]
    assert predict(json.loads(json.dumps(model, sort_keys=True)), history, 2026, 2) == d


def test_invalid_queries(history, model):
    with pytest.raises(ValueError, match="objective|choose"):
        predict(model, history, 2026, 2, objective="blend")
    with pytest.raises(ValueError, match="overlaps"):
        predict(model, history, 2025, 2)
    with pytest.raises(ValueError, match="forecast quarter"):
        predict(model, history, 2026, 4)
    history["2026Q2"] = history["2025Q2"]
    with pytest.raises(ValueError, match="history"):
        predict(model, history, 2026, 2)
    assert predict(model, history, 2026, 3)["picks"]
    history["2026Q2"] = dict(history["2026Q2"], O=float("inf"))
    with pytest.raises(ValueError):
        predict(model, history, 2026, 3)


@pytest.mark.parametrize("bad", ["names", "swap", "empty", "probability", "loss"])
def test_model_contract(history, model, bad):
    if bad == "names":
        model["names"].reverse()
    if bad == "swap":
        model["hit"] = model["error"]
    if bad == "empty":
        model["hit"]["trees"] = []
    if bad == "probability":
        model["hit"]["trees"] = [{"values": [0.4] * 6}]
    if bad == "loss":
        model["error"]["trees"] = [{"values": [-0.1] * 6}]
    with pytest.raises(ValueError):
        predict(model, history, 2026, 2)


def test_rare_costly_miss(history):
    pytest.importorskip("numpy")
    from research.hypogen2.reasoning_r3.learn import grow, smooth

    rows = []
    for i in range(100):
        costs = ([0, 1] if i < 80 else [20, 0]) + [100] * 4
        rows.append(
            {
                "issuer": str(i),
                "error": costs,
                "hit": [int(v == 0) for v in costs],
                "x": {"a": i},
            }
        )
    m = {"schema": SCHEMA, "names": list(NAMES)}
    for a in OBJECTIVES:
        m[a] = smooth(grow(rows, a, 0), 0)
    r = describe(history, 2026, 2)
    d = decide(m, r)
    assert d["picks"] == {"hit": "r1", "error": "carry"}
    assert d["candidates"]["r1"]["expected_loss_pct"] == 4
    m["error"]["trees"][0]["values"][0] = 0
    assert not decide(m, r)["different"]


def test_validation_split():
    pytest.importorskip("numpy")
    from research.hypogen2.reasoning_r3.learn import split

    rows = [
        {"issuer": str(i), "year": y}
        for i in range(50)
        for y in (2021, 2022, 2025, 2026)
    ]
    for k in range(4):
        fit, valid = split(rows, k)
        assert {r["year"] for r in fit} == {2021}
        assert {r["year"] for r in valid} == {2022, 2025}
        assert not {r["issuer"] for r in fit} & {r["issuer"] for r in valid}


def test_september_filing_only_a_label(history):
    periods = {k: {"filed": "2026-05-30", "level": v} for k, v in history.items()}
    later = {"filed": "2026-09-01", "level": history["2025Q2"]}
    future = sources.append({"a": periods}, {"a": later}, 2)["a"]
    assert sources.history(future, 2026, 2) == history
    assert sources.history(future, 2026, 3) is None
    assert sources.truth(future, 2026, 2) == later["level"]
    with pytest.raises(ValueError, match="target in inputs"):
        pipeline.forecasts({}, {"a": future}, 2)
    with pytest.raises(ValueError, match="cohort drift"):
        sources.append({"a": periods}, {}, 2)
    later["filed"] = "2026-05-30"
    with pytest.raises(ValueError, match="disclosed"):
        sources.truth(future, 2026, 2)


def test_chain_refuses_tampering(tmp_path):
    for n in (*pipeline.BASE_FILES, "q2.json", "targets2.json", "q3.json"):
        pipeline.put(tmp_path / n, {})
    for q in (2, 3):
        pipeline.put(tmp_path / f"q{q}_lock.json", pipeline.lock(tmp_path, q))
        pipeline.validate(tmp_path, q)
    (tmp_path / "q2.json").write_text("null")
    with pytest.raises(ValueError, match="mismatch"):
        pipeline.validate(tmp_path, 3)


def test_missing_labels_and_ties(history, model):
    d = predict(model, history, 2026, 2)
    d["candidates"]["carry"] = deepcopy(d["candidates"]["recent"])
    y = {"level": d["candidates"]["recent"]["forecast"]}
    pred = {"decision": d, "base": 118, "r2": {"expected": "recent", "robust": "carry"}}
    r = score.adjudicate(pred, y)
    assert set(r["winners"]) == {"carry", "recent"}
    assert r["metrics"]["hit"]["hit"] == 1
    rows = [r, score.adjudicate(pred, None), score.adjudicate(None, y)]
    assert score.averages(rows)["hit"] == {
        "n": 3,
        "scored": 1,
        "first": 1,
        "joint": 1,
        "mean_loss": 0,
    }
    assert score.averages(rows)["error"]["mean_loss"] > 0


def test_paired_tests():
    assert score.flip([]) is None
    assert score.flip([1, -1]) == 1
    assert score.flip([1] * 10, 1000) < 0.02
    assert score.holm(0.04, 0.03) == [0.06, 0.06]
    assert score.holm(0.02, 0.8) == [0.04, 0.8]
    assert score.holm(0.7, 0.6) == [1.0, 1.0]
    assert score.holm(None, 0.1) == [None, None]


def test_split_can_learn_different_actions_by_region():
    pytest.importorskip("numpy")
    from research.hypogen2.reasoning_r3.learn import grow, smooth
    from research_app.dual_objective import estimates

    rows = [
        {"issuer": str(i), "x": {"x": i}, "hit": [int(i < 60), int(i >= 60)] + [0] * 4}
        for i in range(120)
    ]
    m = smooth(grow(rows, "hit", 2, trees=10), 0)
    assert m == smooth(grow(rows, "hit", 2, trees=10), 0)
    assert estimates(m, {"x": 0}, "hit")["r1"] > 0.85
    assert estimates(m, {"x": 119}, "hit")["carry"] > 0.85


def test_exploratory_tail_uses_matched_pairs():
    from research.hypogen2.reasoning_r3.sensitivity import tail

    rows = []
    for loss in (1, 4, 110):
        row = {"loss": loss, "hit": 1}
        methods = {n: row for n in ("hit", "robust", "recent", "growth", "carry")}
        methods["error"] = {"loss": 2, "hit": 0}
        rows.append({"winners": ["r1", "carry"], "metrics": methods})
    actual = tail(rows + [{"winners": []}])
    assert actual["n"] == 3
    assert actual["methods"]["hit"]["median"] == 4
    assert actual["methods"]["hit"]["fractional_wins"] == 1.5
    assert actual["hit_minus_error"]["leave_one_out_range"] == [0.5, 55.0]


def test_no_duplicate_or_training_issuers(tmp_path):
    pipeline.put(tmp_path / "previous.json", [{"cik": "0000000001"}])
    pipeline.put(tmp_path / "slate.json", [{"cik": "0000000001"}])
    with pytest.raises(ValueError, match="issuer overlap"):
        sources.screen(tmp_path)
    with pytest.raises(ValueError, match="wrong R2 archive"):
        pytest.importorskip("numpy")
        pipeline.prepare(tmp_path)


def test_label_cannot_drive_sealed_predictions(history, model):
    periods = {k: {"filed": "2026-05-20", "level": v} for k, v in history.items()}
    p = pipeline.forecasts(model, {"A": periods}, 2)
    altered = deepcopy(p)
    for k in ("recent", "seasonal"):
        result = score.adjudicate(
            p["A"], {"level": p["A"]["decision"]["candidates"][k]["forecast"]}
        )
        assert k in result["winners"]
    assert p == altered
