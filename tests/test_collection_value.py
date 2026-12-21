"""Settlement arithmetic of the collection test and the integrity of its committed forecasts."""
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parents[1] / "research/hypogen2/collection_value"


@pytest.fixture
def settle(monkeypatch):
    monkeypatch.syspath_prepend(str(HERE))
    for name in ("run", "settle"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    import settle as module
    yield module
    for name in ("run", "settle"):
        sys.modules.pop(name, None)


def test_pinball_is_zero_only_on_target_and_grows_with_the_miss(settle):
    f = {"p10": 5, "p50": 5, "p90": 5}
    assert settle.pinball(f, 5) == 0
    assert settle.pinball(f, 8) == pytest.approx(1.5) and settle.pinball(f, 2) == pytest.approx(1.5)
    assert settle.pinball({"p10": 0, "p50": 5, "p90": 10}, 5) == pytest.approx(1 / 3)


def test_settlement_uses_the_base_shown_to_the_arms(settle):
    events = settle.read(HERE / "events.json")
    forecasts = settle.read(HERE / "summary.json")["forecasts"]
    out = settle.settle(events, forecasts, {"G01": {"revenue": "USD 14,592 thousand"}})
    assert out["settled"] == 1 and out["rows"][0]["actual_pct"] == 100.0  # 14,592 / 7,296
    assert set(out["mean_loss"]) == {"headline", "hypogen", "free", "baseline"}


def test_every_event_has_three_ordered_forecasts(settle):
    forecasts = settle.read(HERE / "summary.json")["forecasts"]
    assert len(forecasts) == 12
    assert all(f["p10"] < f["p50"] < f["p90"] for arms in forecasts.values() for f in arms.values()) and all(len(a) == 3 for a in forecasts.values())
