"""Run with pytest from this directory. No credentials or live requests."""

from copy import deepcopy
import json
import pytest
from design import *
from runner import check, replay, MODELS
from analysis import (
    baselines,
    trajectory,
    paired,
    full_solution,
    contrasts,
    record_regression,
)
from diagnostics import exact_loss


def test_lock_and_splits():
    check()
    packets = bank()
    assert [len(x) for x in schedule()] == [60, 96, 96]
    assert all(len(set(x)) == len(x) for x in schedule())
    assert len({dump(x["task"]) for p in packets for x in p.values()}) == 48
    for packet in packets:
        assert {r["task"]["family"] for r in packet.values()} == set(FAMILIES)
        for row in packet.values():
            assert (
                len(row["S"]) == 60
                and len(row["T"]) == 61
                and set(row["S"] + row["T"]) == set(GRID)
            )
            assert 31 <= sum(effect(row["task"], *p) > 0 for p in GRID) <= 90


def test_interventions_and_information_firewall():
    for b, packet in enumerate(bank()):
        old = {k: (4, 7, 2) for k in packet}
        hidden = deepcopy(packet)
        for row in hidden.values():
            del row["T"]
        assert len({prompt(b, a, 0, packet) for a in SHARE}) == 1
        for r in [0, 1, 2]:
            data = {}
            for a in ARMS:
                s = prompt(b, a, r, packet, old, old)
                assert s == prompt(b, a, r, hidden, old, old)
                data[a] = json.loads(s.splitlines()[-1])
                for k, item in data[a].items():
                    assert ("net_equation" in item) == (a not in ["A0", "A1"])
                    assert ("previous" in item) == bool(r and a != "A0")
                    assert ("prior_errors_out_of_60" in item) == bool(
                        r and a in ["A5", "A6", "R"]
                    )
                    assert ("calculated_probes" in item) == (a in SHARE)
                    assert ("extra_sample_effects" in item) == bool(
                        r and a in ["A6", "R"]
                    )
                    for x, y, z in item.get("extra_sample_effects", []):
                        assert (x, y) in packet[k]["S"]
                        if a == "A6":
                            assert predict(old[k], x, y) != (z > 0)
            if r:
                for k in old:
                    assert len(data["R"][k]["extra_sample_effects"]) == len(
                        data["A6"][k]["extra_sample_effects"]
                    )


def test_rules_and_oracles():
    assert len(RULES) == 1440
    assert predict((1, 0, 11), 0, 0) and not predict((1, 0, 11), 1, 10)
    bad = {k: dict(s=1, l=11, r=0) for k in "abcd"}
    bad["b"]["l"] = True
    with pytest.raises(ValueError):
        decode(bad)
    refs = baselines()
    for b, p in enumerate(bank()):
        for k, row in p.items():
            h = full_solution(row["task"])[1]
            assert (
                exact_loss(row["task"], h)
                == refs[b, k, "median"]["S"] + refs[b, k, "median"]["T"]
            )
            assert refs[b, k, "erm"]["S"] <= refs[b, k, "median"]["S"]
            assert refs[b, k, "oracle"]["T"] <= refs[b, k, "median"]["T"]


def test_paired_null_and_signs():
    assert paired([0] * 12)["p"] == 1
    assert paired([1] * 12)["p"] == 2 / 4096
    assert paired([-1] * 12)["hi"] < 0
    with pytest.raises(ValueError):
        paired([1] * 11)


def test_earliest_best():
    pool = {
        (b, a, r): {k: (4 + r, 0, 0) for k in "abcd"}
        for b in range(12)
        for a in ARMS
        for r in range(3)
    }
    rows = trajectory(pool, baselines())
    assert all(x["selected"] == 1 and x["selection_gap"] == 0 for x in rows)
    assert not record_regression(rows)


@pytest.mark.parametrize("model", MODELS)
def test_complete_archive(model):
    answers, records = replay(model)
    assert len(records) == 252
    rows = trajectory(answers, baselines())
    assert len(rows) == 1152
    assert all(
        x["selected_T"] == x["oracle_T"] + x["selection_gap"] + x["proposal_gap"]
        for x in rows
    )
    assert all(
        len({answers[b, a, 0][k] for a in SHARE}) == 1
        for b in range(12)
        for k in "abcd"
    )
    assert len(contrasts(rows)[1]) == 12
    example = record_regression(rows)
    if example:
        assert example["previous"]["S"] > example["update"]["S"]
        assert example["previous"]["T"] < example["update"]["T"]


@pytest.mark.parametrize("model", MODELS)
def test_posthoc_headroom(model):
    import csv
    from analysis import RESULTS
    from diagnostics import exact_loss

    answers, _ = replay(model)
    packets = bank()
    with (RESULTS / model / "headroom_tasks.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 48 * 8
    for z in rows:
        b, k, a = int(z["packet"]), z["key"], z["arm"]
        row = packets[b][k]
        cards = [answers[b, a, r][k] for r in range(3)]
        first = cards[0]
        chosen = min(cards, key=lambda h: errors(row, h))
        opt = full_solution(row["task"])[0]
        headroom = exact_loss(row["task"], first) - opt
        improvement = errors(row, first) - errors(row, chosen)
        excess = exact_loss(row["task"], chosen) - opt
        gain = errors(row, first, "T") - errors(row, chosen, "T")
        assert gain == int(z["heldout_gain"]) == headroom - improvement - excess
        assert int(z["negative_certificate"]) == int(improvement > headroom)
        if improvement > headroom:
            assert gain < 0
