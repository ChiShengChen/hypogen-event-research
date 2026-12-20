"""Regenerate all answers using only the released locked preference weights."""

from hashlib import sha256
from pathlib import Path

from research.hypogen2.composition import score, trial
from research.hypogen2.composition.trial import HERE, d, engine


def test_models_are_frozen_and_cases_are_disjoint():
    result = d.read(HERE / "results.json")
    for key, sig in result["files"].items():
        p = (
            Path(engine.__file__).parent / key
            if key.startswith("receipt_")
            else HERE / key
        )
        assert sha256(p.read_bytes()).hexdigest() == sig
    old = {c["event"] for group in trial.fit.batches().values() for _, c in group}
    assert not old.intersection(c["event"] for _, c in trial.inputs())
    assert set(engine.parameters()) == set(trial.TASKS)
    assert all(
        type(v) is int
        for weights in engine.parameters().values()
        for v in weights.values()
    )


def test_replay_and_blind_packet_isolation():
    raw = trial.run(trial.inputs(), workers=3)
    books, order, _, _, lock = trial.packets(raw)
    assert lock == d.read(HERE / "lock.json")
    assert order["maple"] != order["cedar"]
    for role in order:
        assert all(
            set(x) == {"event", "fields", "formula"} for x in books[role].values()
        )
    assert not set(books["odd"]) & set(books["even"])
    assert all(
        set(x) == {"event", "fields", "clause", "bills"}
        for role in ("odd", "even")
        for x in books[role].values()
    )
    summary, trace = score.compute(raw, d.read(HERE / "answers.json"))
    assert summary == d.read(HERE / "results.json")
    assert trace == d.read(HERE / "traces.json")
    assert summary["independent"]["differences"] == {}
    for task, before, after in (("recovery", 67, 77), ("fields", 50, 69)):
        agg = summary["fresh"][task]
        assert (agg["previous"]["first"], agg["combined"]["first"]) == (before, after)
        assert (
            agg["new_first"] > 0
            and agg["old_hit"] + agg["new_pool"] == agg["expanded_hit"]
        )
    for worlds in trace.values():
        for x in worlds.values():
            row = x["recovery"]
            if row["state"] != "conflict":
                assert all(
                    a == row["answers"]["previous"] for a in row["answers"].values()
                )


def test_outside_pool_first_choices_are_exact_on_the_contract_domain():
    from research.hypogen2.composition import verify

    evidence = verify.audit(d.read(HERE / "traces.json"))
    assert evidence == d.read(HERE / "verify.json")
    assert sum(k.startswith("recovery/") for k in evidence) == 5
    assert sum(k.startswith("fields/") for k in evidence) == 18
    for proof in evidence.values():
        assert proof["method"] in ("same_tree", "sum_by_rows")
        assert not proof["earlier_hits"]
        if proof["method"] == "sum_by_rows":
            assert proof["rows"] in (216, 1296)
