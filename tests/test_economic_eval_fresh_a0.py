"""Offline tests for the Nr4-vs-A0 supplement: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_fresh as fr
from research import economic_eval_fresh_a0 as fa

EVENTS = [{"id": f"FR{n:02}", "target": f"Issuer {n}", "date": "2026-12-08", "group": "financing",
           "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
           "evidence": "Item 2.03 Creation of a Direct Financial Obligation. The company issued a note. " * 8}
          for n in range(1, 5)]
NR4 = {field: f"{field} 修補後" for field in ev.FIELDS}
A0 = {field: f"{field} 正式版" for field in ev.FIELDS}


def _store(tmp_path, a0_cards: dict, winners: dict):
    """`a0_cards[event]` is a card, None (generated, nothing delivered) or absent (not generated yet)."""
    store, orders = ev.Store(tmp_path / "out"), fa.make_orders(EVENTS)
    for event in EVENTS:
        key = f"{event['id']}-Terra"
        store.write(f"cards/{key}-Nr4.json", {"card": NR4, "attempts": 1})
        if event["id"] in a0_cards:
            card = a0_cards[event["id"]]
            store.write(f"cards/{key}-A0.json", {"card": card, "attempts": 1 if card else 2, "selection": "hypotheses",
                                                "errors": [] if card else ["ValueError: no shortlist"]})
        for judge in fa.JUDGES:
            for flip in (0, 1):
                if event["id"] in winners:
                    order = orders[f"{key}-{fa.NAME}"][::-1 if flip else 1]
                    store.write(f"calls/{ev.ballot_key(event['id'], 'Terra', fa.PAIR, judge, flip)}.json",
                                {"model": ev.JUDGES[judge], "receipt": {"seconds": 1, "usage": {}, "cost_usd": .04},
                                 "result": {"vote": "AB"[order.index(winners[event['id']])], "reason": ""}})
    return store, orders


def test_orders_are_fixed_and_cover_the_pair():
    orders = fa.make_orders(EVENTS)
    assert orders == fa.make_orders(EVENTS) and set(orders) == {f"{e['id']}-Terra-Nr4vA0" for e in EVENTS}
    assert all(sorted(order) == ["A0", "Nr4"] for order in orders.values())


def test_an_undelivered_a0_card_loses_by_the_delivery_rule_and_is_split_out(tmp_path):
    store, orders = _store(tmp_path, {"FR01": A0, "FR02": A0, "FR03": A0, "FR04": None},
                           {"FR01": "Nr4", "FR02": "A0", "FR03": "Nr4"})
    rows, summary = fa.compare(store, EVENTS, orders, "sol")
    assert (summary["win"], summary["tie"], summary["loss"], summary["pending"]) == (3, 0, 1, 0)
    assert summary["valid_pairs"]["decided"] == 3 and summary["valid_pairs"]["win"] == 2
    assert [row["outcome"] for row in rows] == ["Nr4", "A0", "Nr4", "Nr4"] and not rows[3]["both_delivered"]


def test_an_event_without_an_a0_record_is_pending_not_a_win(tmp_path):
    store, orders = _store(tmp_path, {"FR01": A0, "FR02": A0, "FR03": A0}, {"FR01": "Nr4", "FR02": "Nr4", "FR03": "Nr4"})
    _, summary = fa.compare(store, EVENTS, orders, "opus")
    assert (summary["decided"], summary["pending"], summary["incomplete"]) == (3, 1, True)


@pytest.mark.parametrize("sol, opus, outcome, gate", [
    ("above", "above", "nr4_ahead", True), ("below", "below", "nr4_behind", False),
    ("above", "below", "judges_disagree", False), ("above", "inconclusive", "no_detectable_difference", True),
    ("inconclusive", "below", "no_detectable_difference", False)])
def test_decision_and_merge_gate(sol, opus, outcome, gate):
    results = {"sol": {"verdict": sol, "incomplete": False}, "opus": {"verdict": opus, "incomplete": False}}
    decision = fa.decide(results)
    assert (decision["outcome"], decision["merge_gate_passed"]) == (outcome, gate)
    results["opus"]["incomplete"] = True
    assert fa.decide(results)["merge_gate_passed"] is False


def test_report_writes_the_decision_and_card_measures(tmp_path):
    source = ev.Store(tmp_path / "source")
    for event in EVENTS:
        for arm in ("N", "Nr4"):
            source.write(f"calls/{event['id']}-Terra-{arm}-0.json",
                         {"model": ev.MODELS["Opus"], "result": {}, "receipt": {"cost_usd": .01}})
    store, orders = _store(tmp_path, {e["id"]: A0 for e in EVENTS}, {e["id"]: "Nr4" for e in EVENTS})
    summary = fa.report(store, source.root, EVENTS, orders)
    assert summary["decision"]["outcome"] == "nr4_ahead" and summary["decision"]["merge_gate_passed"]
    assert summary["a0"]["delivered"] == 4 and summary["a0"]["selection"] == {"hypotheses": 4}
    assert summary["generation_usd_per_event"]["Nr4"] == pytest.approx(.02)
    assert json.loads((store.root / "report" / "decision.json").read_text()) == summary["decision"]


def test_seal_and_guard(tmp_path):
    root, source = tmp_path / "root", tmp_path / "source"
    source.mkdir()
    (source / fr.SEAL).write_text("{}")
    for path in fa.SEALED_CODE:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(path)
    fa.seal(root, tmp_path / "out", source, EVENTS, "cohort")
    (source / fr.SEAL).write_text('{"changed": true}')
    with pytest.raises(ValueError, match="source_seal"):
        fa.seal(root, tmp_path / "out", source, EVENTS, "cohort")
    store = ev.Store(tmp_path / "spend")
    store.write("calls/a.json", {"model": ev.JUDGES["opus"], "result": {}, "receipt": {"cost_usd": fa.BUDGET_USD - 1}})
    with pytest.raises(SystemExit, match="budget"):
        fa.guard(store.root, 1.5)
