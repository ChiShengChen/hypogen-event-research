"""Verify the published data without running a model."""
from decimal import Decimal
import json

from .design import ARMS, HERE, events, packet
from .analyze import report
from .diagnose import contextual_numbers, diagnose
from .judge import load, panel
from .records import bundled
from .view import render


def test_input_and_masking():
    assert len(dict(events())) == 12
    for c, e in events():
        rows = packet(e)["evidence"]
        assert len({r["id"] for r in rows}) == 10
        assert all(r["published_at"] <= e.as_of.isoformat() and r["kind"] == "disclosure" for r in rows)
        data, a = panel(c, e, False)
        _, b = panel(c, e, True)
        assert list(a.values()) == list(reversed(list(b.values())))
        assert set(data) == {"event", "submissions"}
        assert set(data["event"]) == {"as_of", "event_text", "target", "horizon", "evidence"}
        assert sorted(x for group in a.values() for x in group) == sorted(ARMS)
        for arm in ARMS:
            r = load(c, arm)
            assert 0 <= r["usage"]["cached_input_tokens"] <= r["usage"]["input_tokens"]
            assert len(r["trace"]) == (1 if arm == "native" else r["audit"]["calls"] + 1)


def test_archive_and_scores():
    result = report()
    assert result == json.loads((HERE / "results.json").read_text())
    assert len(bundled()) == 84 + 24 + 12 + result["unique_generation_requests"]
    assert render(result) == (HERE / "Review.html").read_text()


def test_context_only():
    assert contextual_numbers("SEC 10-Q 2024 年 10 和 2024 百萬", 2025) == {Decimal(10), Decimal(2024)}
    assert not contextual_numbers("10-Q，2024年", 2025)
    assert diagnose() == json.loads((HERE / "diagnostics.json").read_text())
