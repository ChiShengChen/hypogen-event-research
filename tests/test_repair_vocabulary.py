from research.evidence_repair import replay
from research_app import evidence_repair as repair
import pytest


def test_replay_scopes_archived_cost_name(monkeypatch):
    def render():
        return repair.bridge(["d:a"], {"d:a": "去年第二季基準。合併營收 120，營業利益 -5。"})

    assert "隱含營業總成本及費用" in render()

    def abort():
        assert "隱含營業費用" in render()
        raise RuntimeError("stop replay")

    monkeypatch.setattr(replay, "events", abort)
    with pytest.raises(RuntimeError, match="stop replay"):
        replay.evaluate()
    assert "隱含營業總成本及費用" in render()
