"""P3 fixed one-check replay. Guard the time mask, period key and missing results."""

import json
from copy import deepcopy
from fractions import Fraction

import pytest

from research.hypogen2.p3 import filings as f

ANCHOR = ("2025-06-30", "2025-07-22", "q2", "Q2")
START = "2025-04-01"
TAG = f.FIELDS["gp"]


def fact(**kw):
    row = {
        "form": "10-Q",
        "fp": "Q2",
        "accn": "q2",
        "filed": ANCHOR[1],
        "end": ANCHOR[0],
        "start": START,
        "val": 10,
    }
    return row | kw


def pair():
    return {
        TAG: {
            "units": {
                "USD": [fact(), fact(start="2024-04-01", end="2024-06-30", val=4)]
            }
        }
    }


@pytest.mark.parametrize(
    "edit",
    [
        {"form": "10-K"},
        {"fp": "Q1"},
        {"accn": "amended"},
        {"filed": "2025-07-23"},
        {"start": "2024-01-01"},
        {"end": "2023-06-30", "start": "2023-04-01"},
    ],
)
def test_same_filing_two_single_quarters_or_no_delta(edit):
    facts = pair()
    assert f.delta(facts, ANCHOR, START, TAG) == "6"
    facts[TAG]["units"]["USD"][1].update(edit)
    assert f.delta(facts, ANCHOR, START, TAG) is None


def test_duplicate_conflict_and_zero_fact():
    facts = pair()
    rows = facts[TAG]["units"]["USD"]
    rows[0]["val"] = 4
    rows.append(rows[0].copy())
    assert f.delta(facts, ANCHOR, START, TAG) == "0"
    rows.append(fact(val=5))
    assert f.delta(facts, ANCHOR, START, TAG) is None


def test_first_accession_mask_not_changed_by_future_quarter():
    facts = pair()
    facts[f.EPS] = {"units": {"USD/shares": [fact()]}}
    prior = f.history(facts, ANCHOR)
    facts[f.EPS]["units"]["USD/shares"].append(
        fact(
            start="2025-07-01", end="2025-09-30", fp="Q3", filed="2025-10-18", accn="q3"
        )
    )
    facts[TAG]["units"]["USD"].append(fact(accn="q3", filed="2025-10-18", val=9000))
    assert f.history(facts, ANCHOR) == prior
    assert f.target(facts, ANCHOR)[-1] == [None] * 4


def test_impact_weight_and_unavailable_ranking():
    item = {
        "attempts": [
            ["2025-03-31", "2025-04-25", "q1", "Q1", "0001"],
            [*ANCHOR, ["10", None, None, "9"]],
        ],
        "base": None,
    }
    assert f.choose(item, ANCHOR)["impact"] == "gp"
    assert f.choose(item, ANCHOR)["weighted"] == "sga"
    item["attempts"][-1][-1] = [None, "0", None, None]
    assert f.choose(item, ANCHOR)["weighted"] == "opex"
    item["attempts"][-1][-1] = [None, None, None, None]
    assert f.choose(item, ANCHOR)["weighted"] == "gp"
    late = deepcopy(item)
    late["attempts"][0][1] = "2025-10-01"
    with pytest.raises(ValueError):
        f.choose(late, ANCHOR)


def test_product_availability_and_exact_ranking_agree():
    from research_app.contrast import availability

    for attempted in range(1, 7):
        for n in range(attempted + 1):
            assert availability(n, attempted) == pytest.approx(
                float(Fraction(n + 1, attempted + 2)), abs=1e-6
            )


def test_archive_and_scores_reproduce():
    assert f.lock() == json.loads((f.HERE / "filings_lock.json").read_bytes())
    assert f.run() == json.loads((f.HERE / "filings_results.json").read_bytes())


def test_settlement_uses_exact_signed_delta_and_counts_failed_requests():
    prior = {
        "base": ["q3old", "Revenues", "100"],
        "attempts": [["2024-09-30", "2024-10-18", "q3old", "Q3", "1111"]],
    }
    later = ["2025-09-30", "2025-10-19", "q3new", "Q3", ["-1", "0.99999", None, "10"]]
    assert f.settle("gp", prior, ANCHOR, later) == "hit"
    assert f.settle("opex", prior, ANCHOR, later) == "small"
    assert f.settle("rd", prior, ANCHOR, later) == "no_pair"
    assert f.settle("sga", prior, ANCHOR, None) == "no_q3"
    assert f.settle("sga", dict(prior, base=None), ANCHOR, later) == "no_base"
    late = deepcopy(later)
    late[1] = ANCHOR[1]
    with pytest.raises(ValueError, match="wrong target"):
        f.settle("sga", prior, ANCHOR, late)


def test_no_case_lost_or_replaced_after_anchor():
    data = f.run()
    assert [data["blocks"][p]["n"] for p in f.BLOCKS] == [180, 192]
    assert data["all"]["n"] == 372
    for detail in data["all"]["policies"].values():
        assert sum(detail["picks"].values()) == 372
        assert detail["obtained"] == detail["hit"] + detail["small"] + detail["no_base"]
        assert detail["obtained"] + detail["no_pair"] + detail["no_q3"] == 372
    assert data["all"]["different_choice"] == len(data["changes"]) == 6
    assert data["all"]["wins"] == data["all"]["losses"] == 0
