"""The two self-contained cohorts require no model, downloads or tokeniser."""

import pytest

from research.hypogen2.quantities import replay


def test_decisions_and_receipts_match_frozen_replays():
    for name, result in replay.run(None):
        assert replay.read(replay.HERE / f"{name}.json") == result
        assert not result["displaced_hits"]
        assert not result["controls"]["still_accepted"]
        assert not result["controls"]["still_proved"]
        assert result["after"]["visible_tokens"] <= result["before"]["visible_tokens"]
    assert name == "focus" and result["controls"]["operand_changed"] == 7


def test_unpinned_retry_inputs_cannot_be_scored(tmp_path):
    for name in (
        "events.json",
        "cases.jsonl",
        "diagnostic.json",
        *[f"w{i}.json" for i in range(1, 7)],
        *[f"f{i}.json" for i in range(1, 4)],
    ):
        (tmp_path / name).write_text("[]", encoding="utf8")
    with pytest.raises(ValueError, match="require retry files"):
        list(replay.matched(tmp_path))
