"""Cases from six independent review passes of the numeric screen's two allowances.

Reviewers who had not written the code tried to make it accept a figure that the
cited evidence does not support. Three earlier designs failed that test; the
allowances were then rebuilt to fail closed. ``data/numeric_screen_review_cases.json``
holds every review case that main rejects, with the verdict this screen must give:

* ``reject`` for the false acceptances that were found and for the attack ideas
  that held;
* ``accept`` for the cases that are correct restatements or pure zero conditions.

Correct cards that the screen still rejects out of caution are not in the file,
so that a later, deliberate relaxation does not have to fight these tests.
"""
import json
from pathlib import Path

import pytest

from research_app.auto_questions import currency_notes, rejection

CASES = json.loads((Path(__file__).parent / "data" / "numeric_screen_review_cases.json").read_text(encoding="utf-8"))


def packet(case):
    return {"evidence": case["evidence"], "event_text": case["event_text"],
            "finance": {"calculations": case.get("calculations", [])}}


def test_the_corpus_is_complete():
    assert len(CASES) == 514 and len({c["id"] for c in CASES}) == 514
    assert sum(c["expect"] == "accept" for c in CASES) == 15


@pytest.mark.parametrize("case", [c for c in CASES if c["expect"] == "reject"], ids=lambda c: c["id"])
def test_review_attack_is_rejected(case):
    assert rejection(dict(case["row"]), packet(case)) is not None


@pytest.mark.parametrize("case", [c for c in CASES if c["expect"] == "accept"], ids=lambda c: c["id"])
def test_review_case_that_should_pass_does(case):
    assert rejection(dict(case["row"]), packet(case)) is None
    assert bool(currency_notes(dict(case["row"], question="問題"), packet(case))) is case["notice"]
