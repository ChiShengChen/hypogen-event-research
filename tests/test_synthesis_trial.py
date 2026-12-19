"""Replay scored notices and audit the sealed comparisons."""

from hashlib import sha256
from pathlib import Path

from research.hypogen2.synthesis import score, sensitivity, trial
from research.hypogen2.synthesis.trial import HERE, d


def test_versions_and_frozen_submissions():
    data = d.read(HERE / "results.json")
    for name, h in data["files"].items():
        f = Path(trial.gen.__file__) if name == "receipt_synthesis.py" else HERE / name
        assert sha256(f.read_bytes()).hexdigest() == h
    events = d.read(HERE / "traces.json")
    for label, group in events.items():
        assert score.summarize(group) == data[label]
        for event in group.values():
            for row in event.values():
                if row["state"] != "conflict":
                    assert "answers" not in row
                    continue
                answers = row["answers"]
                assert len(answers["combined"]) <= 2
                assert answers["combined"][: len(answers["prior"])] == answers["prior"]
                assert not row["prior"]["hit"] or row["combined"]["hit"]
    assert sensitivity.analyze() == d.read(HERE / "sensitivity.json")


def test_new_holdout_and_independent_packet_replay():
    jobs = trial.inputs()
    raw = trial.run(jobs, workers=3)
    books, maps, _, _, stamp = trial.packets(raw)
    assert maps["clay"] != maps["lake"]
    assert stamp == d.read(HERE / "lock.json")
    for role in ("odd", "even"):
        assert all(
            set(v) == {"event", "fields", "clause", "bills"}
            for v in books[role].values()
        )
    for role in ("clay", "lake"):
        assert all(
            set(v) == {"event", "fields", "formula"} for v in books[role].values()
        )
    summary, details = score.compute(jobs, raw, workers=3)
    assert details == d.read(HERE / "traces.json")["fresh"]
    assert summary == d.read(HERE / "results.json")["fresh"]
    assert trial.ARMS == ("prior", "fields", "fill", "combined")
    assert summary["combined"]["hit"] == 47
    assert summary["prior"]["hit"] == 36
    assert summary["control"] == {"correct": 96}
    assert (
        score.reviews(raw, d.read(HERE / "answers.json"))
        == d.read(HERE / "results.json")["review"]
    )
