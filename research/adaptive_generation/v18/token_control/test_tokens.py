"""Run with pytest from the repository root, without model downloads."""

import json
from collections import Counter

import pytest

from research.adaptive_generation.v18.token_control.design import (
    BUDGET,
    EVENTS,
    HERE,
    MODELS,
    trials,
)
from research.adaptive_generation.v18.token_control.score import (
    evaluate,
    predict,
    stats,
    verify,
)


def test_labels_flip_with_order_and_regime():
    generated = list(trials())
    assert len(generated) == 48
    assert len(EVENTS) == 6
    for key in ("direct", "contrast"):
        sub = [r for r in generated if r["arm"] == key]
        assert Counter(r["gold"] for r in sub) == {"A": 12, "B": 12}
        assert [r["gold"] for r in sub] == list("ABBA" * 6)
    # The instruction may change, the actual problem and two outputs must match.
    assert all(
        a["prompt"].split("\n", 1)[1] == b["prompt"].split("\n", 1)[1]
        for a, b in zip(generated[::2], generated[1::2], strict=True)
    )


def test_no_free_points_on_invalid_or_constant_choices():
    for decoder in ("binary", "greedy"):
        rows = [dict(r, a=1, b=2, top=1, A=2.0, B=1.0) for r in trials() if r["arm"] == "direct"]
        summary = stats(rows, decoder)
        assert summary["correct"] == 12 and summary["both_orders_correct"] == 0
        assert summary["both_orders_and_regimes"] == 0
        assert predict(dict(rows[0], A=1.0, top=3), decoder) == "?"


def test_recompute_and_token_lengths():
    result = evaluate()
    assert result == json.loads((HERE / "results.json").read_text())
    for key in MODELS:
        assert result[key]["input_tokens"] == 48 * BUDGET
        assert result[key]["predicted_tokens"] == 48
        for decoder in ("binary", "greedy"):
            s = result[key][decoder]
            assert s["contrast_wins"] + s["direct_wins"] + s["ties"] == 12


def test_truncated_input_fails():
    data = [json.loads(line) for line in (HERE / "qwen.jsonl").read_text().splitlines()]
    data[0]["ids"].pop()
    with pytest.raises(AssertionError):
        verify(data, "qwen")


def test_control_policy_and_accounting_solution():
    # A quantity-only heuristic cannot distinguish units of different economic value.
    raw_hits = weighted_hits = 0
    for _, _, _, a, b, widths in EVENTS:
        for regime, (dx, dy) in enumerate(widths):
            assert a * dx != b * dy and dx != dy
            raw_hits += (dx > dy) == (regime == 0)
            weighted_hits += (a * dx > b * dy) == (regime == 0)
    assert (raw_hits, weighted_hits) == (7, 12)
