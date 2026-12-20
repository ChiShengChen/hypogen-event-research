"""Offline synthetic tests of R4 generation, audit and paired scoring."""

import json
from copy import deepcopy

import pytest

from research.hypogen2.reasoning_r2.sources import put, read
from research.hypogen2.reasoning_r3.sources import history as historical
from research.hypogen2.reasoning_r4 import cohort, pipeline, score
from research.hypogen2.reasoning_r4.brief import brief
from research_app import hypothesis_generation as gen
from research_app.reasoning_lab import check


@pytest.fixture
def model():
    return read(pipeline.HERE / "model.json")


@pytest.fixture
def example():
    return read(pipeline.HERE / "example.json")


@pytest.mark.parametrize("q", [2, 3])
def test_six_accounting_hypotheses(q, example, model):
    if q == 3:
        example["2026Q2"] = example["2025Q2"]
    result = gen.generate(model, example, 2026, q)
    candidates = result["candidates"]
    assert len(candidates) == 6
    assert (
        len({(c["forecast"]["R"], c["forecast"]["O"]) for c in candidates.values()})
        == 6
    )
    # With zero annual change, carry and seasonal coincide. Keep the point once.
    ctx = gen.context(example, 2026, q)
    for key in gen.ANCHORS:
        forecast = ctx["legacy"][key]
        assert (
            sum(
                gen.same(forecast, c["forecast"], ctx["base"])
                for c in candidates.values()
            )
            == 1
        )
    if q == 3:
        assert "seasonal" not in candidates and "center" in candidates
    assert sum(c["win_probability"] for c in candidates.values()) == pytest.approx(1.0)
    assert result["picks"]["hit"] == max(
        candidates, key=lambda k: candidates[k]["win_probability"]
    )
    assert result["picks"]["error"] == min(
        candidates, key=lambda k: candidates[k]["expected_loss_pct"]
    )
    for k, c in candidates.items():
        f = check(c["forecast"])
        assert f["R"] > 0 and f["C"] >= 0
        change = f["O"] - example[f"2026Q{q - 1}"]["O"]
        assert sum(c["bridge"]["terms"].values()) == pytest.approx(change, abs=1e-10)
        test = c["test"]
        assert test["alternative"] != k
        other = candidates[test["alternative"]]["forecast"]
        a = f[test["field"]] - test["threshold"]
        b = other[test["field"]] - test["threshold"]
        assert a * b < 0
        assert (a > 0) == (test["predicted_side"] == "above")
    assert brief(result).count("此情境預期") == 6
    assert result == gen.generate(
        json.loads(json.dumps(model, sort_keys=True)), example, 2026, q
    )


def test_question_balances_mass(example, model):
    result = gen.generate(model, example, 2026, 2)
    q, cards = result["next_question"], result["candidates"]
    assert set(q["below"]).isdisjoint(q["otherwise"])
    assert set(q["below"] + q["otherwise"]) == set(cards)
    assert all(cards[k]["forecast"][q["field"]] < q["threshold"] for k in q["below"])
    achieved = abs(0.5 - q["below_mass"])
    for field in gen.FIELDS:
        for f in cards.values():
            mass = sum(
                c["win_probability"]
                for c in cards.values()
                if c["forecast"][field] < f["forecast"][field]
            )
            assert abs(mass - 0.5) >= achieved - 1e-9


def test_equal_values_do_not_pad_menu(example, model):
    h = {k: example["2024Q1"] for k in example}
    ctx = gen.context(h, 2026, 2)
    for kwargs in ({}, {"simple": True}, {"pilot": True}):
        menu = gen.build(model, ctx, **kwargs)
        assert (
            len(
                {
                    (v["forecast"]["R"], v["forecast"]["O"])
                    for v in menu["candidates"].values()
                }
            )
            == 6
        )


def test_mechanism_search(example, model):
    ctx = gen.context(example, 2026, 2)
    center, worlds = gen.support(model, ctx, 1)
    options = gen.compositions(ctx, center)
    assert len(options) == 67 and len(worlds) == 25
    alt = options["two_year__fixed"]
    assert alt["R"] == pytest.approx(108 * (110 / 100 + 118 / 109) / 2)
    assert alt["E"] == 31
    assert options["learned__shared"]["R"] == center["R"]
    assert all(check(c) for c in options.values())


def test_changing_future_cannot_affect_choice(example, model):
    before = gen.generate(model, example, 2026, 2)
    with pytest.raises(ValueError, match="overlap"):
        gen.generate(model, example, 2025, 2)
    history = {k: {"filed": "2026-05-01", "level": v} for k, v in example.items()}
    future = {"R": 1e6, "C": 1.0, "E": 0.0, "O": 999999.0}
    history["2026Q2"] = {"filed": "2026-09-01", "level": future}
    assert before == gen.generate(model, historical(history, 2026, 2), 2026, 2)
    assert historical(history, 2026, 3) is None
    with pytest.raises(ValueError, match="history"):
        gen.generate(model, {**example, "2026Q2": future}, 2026, 2)


@pytest.mark.parametrize(
    "key,value", [("schema", "bad"), ("programs", ["bogus", "damped"]), ("support", [])]
)
def test_invalid_model(example, model, key, value):
    model[key] = value
    with pytest.raises(ValueError):
        gen.generate(model, example, 2026, 2)


def test_any_joint_can_differ_from_closest():
    # A total miss of 2.1 in profit is outside the gate. 2.8 + 1.9 is inside.
    menu = {
        "candidates": {
            str(n): {"forecast": {"R": r, "O": o}}
            for n, (r, o) in enumerate(
                [(100, 12.1), (102.8, 11.9), (112, 12), (80, 11), (120, 11), (99, -4)]
            )
        },
        "picks": {"hit": "0", "error": "1"},
    }
    r = score.evaluate(menu, {"R": 100, "O": 10}, 100)
    assert r["covered"] == 1 and r["closest_joint"] == 0
    assert r["hit"]["hit"] == 1 and r["hit"]["joint"] == 0
    assert r["error"]["joint"] == 1 and r["error"]["hit"] == 0
    assert r["best_loss"] == pytest.approx(1.05)
    menu["candidates"].pop("0")
    with pytest.raises(ValueError, match="inconsistent"):
        score.evaluate(menu, {"R": 100, "O": 10}, 100)


def test_missing_and_tied(model, example):
    menu = gen.generate(model, example, 2026, 2)
    first = menu["picks"]["hit"]
    actual = menu["candidates"][first]["forecast"]
    second = next(k for k in menu["candidates"] if k != first)
    menu["candidates"][second]["forecast"] = deepcopy(actual)
    obs = score.evaluate(menu, actual, 118)
    assert len(obs["best"]) == 2
    missing = score.evaluate(None, actual, None)
    group = score.aggregate([obs, missing, score.evaluate(menu, None, 118)])
    assert group["n"] == 3 and group["scored"] == 1
    assert group["best_loss"] == 0 and group["joint"] == 1 and group["ties"] == 1
    assert score.paired([{"r3": missing, "r4": missing}], True)["holm_loss"] is None


def test_locked_inputs_cannot_be_replaced(tmp_path):
    for n in (*pipeline.PRIVATE, "q2.json", "targets2.json", "q3.json"):
        put(tmp_path / n, {})
    with pytest.raises(ValueError, match="wrong registry"):
        cohort.roster(tmp_path)
    for q in (2, 3):
        put(tmp_path / f"q{q}_lock.json", pipeline.lock(tmp_path, q))
        pipeline.validate(tmp_path, q)
    (tmp_path / "targets2.json").write_bytes(b"null")
    with pytest.raises(ValueError, match="mismatch"):
        pipeline.validate(tmp_path, 3)


def test_conditional_fit_aggregates_cells_and_search(model, example):
    pytest.importorskip("numpy")
    from research.hypogen2.reasoning_r4 import learn

    ctx = gen.context(example, 2026, 2)
    rows = []
    for i in range(150):
        y = gen.project(ctx["last"], (0.001 * i - 0.05, 0.003 * (i % 12), -0.001 * i))
        rows.append(
            {
                "issuer": "secret" + str(i),
                "ctx": ctx,
                "target": gen.movement(ctx["last"], y),
                "actual": y,
                "year": 2018 + i % 4,
            }
        )
    fitted = learn.fit(rows)
    assert fitted["trained_through"] == 2021 and len(fitted["support"]) == 25
    assert "secret" not in json.dumps(fitted)
    pairs = learn.program_pairs(fitted, rows)
    assert all(len(set(p)) == 2 for p in pairs.values())
    with pytest.raises(ValueError, match="five historical"):
        learn.fit(rows[:100])
