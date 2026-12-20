"""Fresh, deterministic replays of both experiments, including reviewer packets."""

from hashlib import sha256
from pathlib import Path

import pytest

from research.hypogen2.anticipate import score as a
from research.hypogen2.rival import score as r


@pytest.mark.parametrize("study,engine", [(a, a.anticipate), (r, r.rival)])
def test_frozen_implementations_and_blind_arms(study, engine):
    d = study.d
    data = d.read(study.HERE / "results.json")
    for name, stamp in data["files"].items():
        file = (
            Path(engine.__file__) if name.startswith("receipt_") else study.HERE / name
        )
        assert sha256(file.read_bytes()).hexdigest() == stamp
    jobs = study.trial.inputs()
    raw = study.trial.run(jobs, workers=3)
    books, keys, _, _, lock = study.trial.packets(raw)
    assert lock == d.read(study.HERE / "lock.json")
    first, second = keys
    assert keys[first] != keys[second]
    assert all(
        set(v) == {"event", "fields", "formula"}
        for role in keys
        for v in books[role].values()
    )
    assert not set(books["odd"]) & set(books["even"])
    assert all(
        set(v) == {"event", "clause", "fields", "bills"}
        for name in ["odd", "even"]
        for v in books[name].values()
    )
    answers = d.read(study.HERE / "answers.json")
    assert study.review(raw, answers) == data["independent"]
    assert not data["independent"]["differences"]
    assert data["independent"]["control_accepts"] == [0, 0]
    if study is a:
        summary, details = study.compute(jobs, raw, workers=3)
        assert summary == data["fresh"]
        assert study.sensitivity(details) == data["sensitivity"]
        for arm in summary["arms"].values():
            assert arm["questions"] == 96 and arm["rows"] == 288
            assert arm["full"] == {"correct": 96} and arm["retained"] == {
                "correct": 288
            }
        assert summary["arms"]["prior"]["hit"] == 63
        assert summary["arms"]["recover"]["hit"] == 53
    else:
        computed, details = study.compute(raw, answers)
        assert computed == data
        assert computed["fresh"]["top_two"] == {"prior": 66, "simple": 75, "rival": 75}
        assert computed["fresh"]["extra_over_list"] == 0
    assert details == d.read(study.HERE / "traces.json")
