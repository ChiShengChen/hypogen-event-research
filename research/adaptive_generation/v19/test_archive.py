"""Replay both sets of eight cases, including missing questions, locally."""

from collections import Counter
import json

import pytest

from research.adaptive_generation.v19.design import ARMS, CASES, HERE, assignment, request
from research.adaptive_generation.v19.panels import display, panel, run
from research.adaptive_generation.v19.score import ballot, score
from research.adaptive_generation.v19.sensitivity import sensitivity
from research.adaptive_generation.v19.showcase import PAGE, render


def read(name):
    return json.loads((HERE / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("desk", [False, True])
def test_reproduce_ratings_and_balance(desk):
    result = score(desk)
    assert result == read("desk" if desk else "results")
    records = run()
    for k in CASES:
        assert Counter(assignment(i, desk)[k]["A"] for i in range(4)) == {"v18": 2, "v19": 2}
    for i in range(4):
        packet = panel(records, i, desk)
        assert Counter(d["A"] for d in assignment(i, desk).values()) == {"v18": 4, "v19": 4}
        text = json.dumps(packet).lower()
        assert all(
            term not in text for term in ("v19", "v18", "support_sets", "rejected", "priorities")
        )
        assert set(packet["cases"]) == set(CASES)


def test_same_inputs_and_no_conditioning():
    for i in range(2):
        batch = request(i, "v18")["data"]
        assert batch == request(i, "v19")["data"]
        for data in batch.values():
            assert not data["reviewed"] and not data["evidence"] and data["candidate_limit"] == 4
    with pytest.raises(AssertionError):
        ballot([[2, 1, 2], [0, 0, 1], 0, "missing slot"], 1)


def test_leads_use_only_free_slots():
    for case in run().values():
        for arm in ARMS:
            auto = case[arm]
            selected = display(auto)
            both = display(auto, True)
            assert selected == both[: len(selected)] and len(both) <= auto["limit"]
            assert auto["candidate_count"] == len(selected) + len(auto.get("pending", [])) + len(
                auto["rejected"]
            )
            if arm == "v18":
                assert both == selected
            for item in both[len(selected) :]:
                assert "暫緩" in item[5][-1] and item[6][1] == "需另查資料"


def test_offline_page_and_sensitivity():
    assert PAGE.read_text(encoding="utf-8") == render()
    info = sensitivity(read("desk"))
    assert info == read("sensitivity")
    assert info["leave_one_out"]["D10"]["difference"] == pytest.approx(0.125)
