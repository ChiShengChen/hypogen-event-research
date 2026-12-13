"""Offline tests for the Nr4 table writer: no model calls."""
import pytest

from research import economic_eval as ev
from research import economic_eval_revise_table as table

ROW = {"outcome": "Nr4", "identical": "False", "vote_1": "Nr4", "vote_2": "Nr4"}


def test_outcome_label_shows_split_ballots_and_unchanged_cards():
    assert table.outcome_label(ROW) == "Nr4 勝"
    assert table.outcome_label(ROW | {"outcome": "N", "vote_1": "N", "vote_2": "N"}) == "原生勝"
    assert table.outcome_label(ROW | {"outcome": "tie", "vote_2": "N"}) == "平手（兩票：Nr4、原生）"
    assert table.outcome_label(ROW | {"outcome": "tie", "vote_1": "tie", "vote_2": "tie"}) == "平手"
    assert "卡片未改" in table.outcome_label({"outcome": "tie", "identical": "True", "vote_1": "", "vote_2": ""})
    assert table.outcome_label(ROW | {"outcome": ""}) == "未完成"


def test_card_block_keeps_the_text_and_survives_a_missing_card():
    card = {field: f"{field}\n第二行｜" for field in ev.FIELDS} | {"baseline": "", "prediction": "a | b"}
    lines = table.card_block("Terra 原生答案（N）", card)
    assert lines[0].startswith("<details><summary>Terra 原生答案（N）（") and lines[-2] == "</details>"
    assert "- **機制**：mechanism 第二行｜" in lines and "- **基準**：（空白）" in lines
    assert "- **預測**：a ｜ b" in lines  # a pipe would break a table cell
    assert len([line for line in lines if line.startswith("- **")]) == len(ev.FIELDS)
    assert "沒有交付卡片。" in table.card_block("Astra 原生答案（N）", None)


def test_fill_replaces_only_what_stands_between_the_markers():
    text = "前文\n<!-- SUMMARY:START -->\n舊表\n<!-- SUMMARY:END -->\n後文\n"
    filled = table.fill(text, "SUMMARY", "| 新表 |")
    assert filled == "前文\n<!-- SUMMARY:START -->\n| 新表 |\n<!-- SUMMARY:END -->\n後文\n"
    assert table.fill(filled, "SUMMARY", "| 新表 |") == filled
    with pytest.raises(ValueError, match="EVENTS"):
        table.fill(text, "EVENTS", "x")


def test_summary_row_counts_untraceable_numbers_over_the_set():
    comparison = {"events": 24, "win": 20, "tie": 3, "loss": 1, "score": 0.8958, "ci_low": 0.7917, "ci_high": 0.9792,
                  "median_chars": {"N": 664.0, "Nr4": 923.0}, "no_source_per_card": {"N": 10 / 24, "Nr4": 0},
                  "retried": 10, "fallback": 0}
    records = [{"seconds": 26.0, "attempts": 1}, {"seconds": 560.0, "attempts": 2}, {"seconds": 24.0, "attempts": 1}]
    row = table.summary_row("Astra", "dev72", comparison, records)
    assert row == "| Astra | dev72 | 24 | 20 / 3 / 1 | 0.896（0.792–0.979） | 10 → 0 | 664 → 923 | 26 秒 | 10 | 0 |"
