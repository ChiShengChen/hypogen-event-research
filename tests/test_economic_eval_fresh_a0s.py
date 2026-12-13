"""Offline tests for the form control (Nr4 against the product's first complete card): no model calls."""
import pytest

from research import economic_eval as ev
from research import economic_eval_fresh_a0 as fa
from research import economic_eval_fresh_a0s as fs

EVENTS = [{"id": f"FR{n:02}", "target": f"Issuer {n}", "date": "2026-12-08", "group": "financing",
           "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm", "evidence": "Item 2.03. A note. " * 40}
          for n in range(1, 4)]
NR4 = {field: f"{field} 修補後" for field in ev.FIELDS}
SHORT = {field: (f"{field} 首選" if field in ev.FIELDS[:4] else "") for field in ev.FIELDS}
FULL = {field: f"{field} 完整劇本" for field in ev.FIELDS}


def _vote(store, event, pair, orders, name, winner):
    for judge in fs.JUDGES:
        for flip in (0, 1):
            order = orders[f"{event['id']}-Terra-{name}"][::-1 if flip else 1]
            store.write(f"calls/{ev.ballot_key(event['id'], 'Terra', pair, judge, flip)}.json",
                        {"model": ev.JUDGES[judge], "receipt": {"seconds": 1, "usage": {}, "cost_usd": .04},
                         "result": {"vote": "AB"[order.index(winner)], "reason": ""}})


def _runs(tmp_path):
    """FR01: the shortlist holds a complete card. FR02: only the four-field card. FR03: no production card."""
    source, source_orders = ev.Store(tmp_path / "a0"), fa.make_orders(EVENTS)
    for event, candidates in zip(EVENTS, ([SHORT, FULL], [SHORT], None)):
        key = f"{event['id']}-Terra"
        source.write(f"cards/{key}-Nr4.json", {"card": NR4, "attempts": 1})
        source.write(f"cards/{key}-A0.json", {"card": SHORT if candidates else None, "attempts": 1 if candidates else 2,
                                              "errors": [] if candidates else ["AdapterError: x"] * 2, "seconds": 1.0})
        if candidates:
            cards = [card | {"id": f"c{i}", "source_field": "hypotheses" if card is SHORT else "stance_cases"}
                     for i, card in enumerate(candidates)]
            source.write(f"shortlists/{key}-A0-0.json", {"candidates": cards, "selected_ids": ["c0"]})
            _vote(source, event, fa.PAIR, source_orders, fa.NAME, "Nr4")
    store, orders = ev.Store(tmp_path / "a0s"), fs.make_orders(EVENTS)
    return source, source_orders, store, orders


def test_derive_picks_the_complete_card_and_marks_the_rest(tmp_path):
    source, _, store, _ = _runs(tmp_path)
    assert fs.derive(source, store, EVENTS) == {"delivered": 2, "complete_first": 1, "same_as_a0": 1, "no_card": 1}
    assert [event["id"] for event in fs.new_pairs(store, EVENTS)] == ["FR01"]
    assert store.read("cards/FR01-Terra-A0s.json")["card"] == FULL
    assert store.calls == 0


def test_only_changed_cards_are_judged_and_the_rest_carry_the_a0_outcome(tmp_path):
    source, source_orders, store, orders = _runs(tmp_path)
    fs.derive(source, store, EVENTS)
    _vote(store, EVENTS[0], fs.PAIR, orders, fs.NAME, "A0s")
    rows, summary = fs.compare(store, source, EVENTS, orders, source_orders, "sol")
    assert [(row["origin"], row["outcome"]) for row in rows] == [("new", "A0s"), ("carried", "Nr4"), ("carried", "Nr4")]
    assert (summary["win"], summary["loss"], summary["pending"]) == (2, 1, 0)
    assert summary["complete_card_pairs"]["decided"] == 1 and summary["complete_card_pairs"]["loss"] == 1
    assert summary["same_events_vs_four_field_card"] == 1.0


def test_a_changed_card_without_ballots_is_pending(tmp_path):
    source, source_orders, store, orders = _runs(tmp_path)
    fs.derive(source, store, EVENTS)
    _, summary = fs.compare(store, source, EVENTS, orders, source_orders, "opus")
    assert summary["pending"] == 1 and summary["incomplete"]


@pytest.mark.parametrize("sol, opus, outcome", [("above", "above", "nr4_ahead"), ("below", "below", "nr4_behind"),
                                                ("above", "inconclusive", "no_detectable_difference"),
                                                ("below", "above", "judges_disagree")])
def test_the_label_rests_on_the_complete_card_pairs(sol, opus, outcome):
    cell = lambda verdict: {"verdict": "above", "incomplete": False,
                            "complete_card_pairs": {"verdict": verdict, "decided": 15}}
    assert fs.decide({"sol": cell(sol), "opus": cell(opus)})["outcome"] == outcome


def test_report_runs_end_to_end(tmp_path):
    source, source_orders, store, orders = _runs(tmp_path)
    fs.derive(source, store, EVENTS)
    _vote(store, EVENTS[0], fs.PAIR, orders, fs.NAME, "Nr4")
    summary = fs.report(store, source, EVENTS, orders, source_orders)
    assert summary["a0s"] == {"delivered": 2, "complete_first": 1, "fallback_same_card": 1, "no_card": 1}
    assert summary["decision"]["pairs"] == 1 and summary["spent_usd"] == pytest.approx(.16)
    assert summary["median_chars_on_complete_pairs"]["A0s"] > summary["median_chars_on_complete_pairs"]["A0"]
