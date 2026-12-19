"""Archive invariants and an end-to-end replay on a fresh notice."""

from hashlib import sha256
from pathlib import Path

from research.hypogen2.probe import packets, replay
from research.hypogen2.probe.packets import HERE, d, probe


def test_replay_versions_and_independent_answers():
    data = d.read(HERE / "results.json")
    for name, expected in data["files"].items():
        f = Path(probe.__file__) if name == "receipt_probe.py" else HERE / name
        assert sha256(f.read_bytes()).hexdigest() == expected
    assert packets.review(d.read(HERE / "answers.json")) == data["review"]
    assert data["review"]["bills"] == 16 and not data["review"]["differences"]
    assert data["review"]["unique"] == 32


def test_matched_controls_and_trace_counts():
    data = d.read(HERE / "results.json")
    traces = d.read(HERE / "traces.json")
    for group, events in traces.items():
        records = [r for event in events.values() for r in event.values()]
        row = data[group]
        assert len(records) == 4 * len(events)
        for arm in replay.ARMS:
            assert row[arm] == replay.counts(records, arm)
            for r in records:
                q = r[arm]["trace"]
                assert r[arm]["rows"] == sum(len(x["rows"]) for x in q) <= 3
                assert len(q) == r[arm]["questions"] <= 2
            for condition, n in [("full", 1), ("retained", 3)]:
                stats = row[condition][arm]
                assert stats["correct"] + stats["unresolved"] == n * len(records)
                assert not stats["wrong"] and not stats["conflict"]
        for r in records:
            if r["controls"]["eligible"]:
                assert (r["joint"]["questions"], r["joint"]["rows"]) == (1, 3)
            else:
                assert r["prior"] == r["joint"]
        if "recovered" in row:
            for arm in replay.ARMS:
                assert row["recovered"][arm] == sum(r[arm]["hit"] for r in records)
    assert data["fresh"]["prior"]["wrong"] == 18
    assert data["fresh"]["joint"]["wrong"] == 10
    assert data["development"]["prior"]["wrong"] == 24


def test_recompute_first_notice_from_inputs():
    trial = packets.trials()["Q01"]
    _, rows, positive = replay.evaluate(("Q01", trial.c, True))
    assert rows == d.read(HERE / "traces.json")["fresh"]["Q01"]
    assert len(positive["full"]) == 4 and len(positive["retained"]) == 12
