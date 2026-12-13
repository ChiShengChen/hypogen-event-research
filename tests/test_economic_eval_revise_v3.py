"""Offline tests for Nr3, the review-and-patch arm with flagged numbers and threshold tests: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_revise as rv
from research import economic_eval_revise_v3 as r3

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "financing",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 2.03 Creation of a Direct Financial Obligation. Acme issued a note of $65,000 to its "
                   "sponsor to extend the deadline by one month. " * 6}
CLEAN = {field: f"{field} 原稿" for field in ev.FIELDS} | {"financial_effect": "本票面額 65,000 美元。"}
DRAFT = CLEAN | {"financial_effect": "例如若募得 900,000 美元。"}  # a number the evidence does not carry
ISSUES = [{"code": "no_rival", "note": "沒有替代解釋"}, {"code": "unsupported_number", "note": "900,000 美元"}]
TESTS = [{"threshold": "本票餘額高於上一季", "extra": "無", "other_drivers": "無。", "available": "下一份 10-Q"}]
PATCH = CLEAN | {"condition": "主要替代解釋是一般展期安排。"}


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt, schema))
        return self.answers.pop(0), {"seconds": 0.1, "usage": {}, "cost_usd": 0.01}


def _data(text: str) -> dict:
    return json.loads(text[len(r3.PROMPT + ev.SUFFIX):])


def _store(tmp_path, answers, draft=DRAFT):
    transport = Transport(answers)
    out = ev.Store(tmp_path / "out", transport=transport)
    out.write("cards/N01-Terra-N.json", {"card": draft})
    return out, transport


def test_prompt_names_the_untraceable_numbers_and_asks_for_tests_before_the_card():
    seen = au.visible(ROW)
    flagged = r3.untraceable(DRAFT, ROW, seen)
    assert [(number["field"], number["number"]) for number in flagged] == [("financial_effect", "900,000 美元")]
    assert r3.untraceable(CLEAN, ROW, seen) == []
    data = _data(r3.prompt(ROW, DRAFT, flagged))
    # Nr's inputs, plus the numbers found by the audit rule.
    assert {key: value for key, value in data.items() if key != "flagged_numbers"} == json.loads(
        rv.prompt(ROW, DRAFT)[len(rv.PROMPT + ev.SUFFIX):])
    assert data["flagged_numbers"] == flagged
    assert _data(r3.prompt(ROW, DRAFT, flagged, "退回原因"))["refused"] == "退回原因"
    assert list(r3.SCHEMA["properties"])[:2] == ["issues", "tests"]
    assert all(code in r3.PROMPT for code in r3.CODES) and set(rv.CODES) < set(r3.CODES)
    assert all(word in r3.PROMPT for word in ("flagged_numbers", "horizon", "extra", "other_drivers", "refused", "保留語"))


def test_check_reports_leftover_numbers_and_keeps_the_hard_refusals():
    seen = au.visible(ROW)
    assert r3.check({"issues": ISSUES, "tests": TESTS, **PATCH}, DRAFT, ROW, seen) == (PATCH, ISSUES, TESTS, [])
    kept = PATCH | {"financial_effect": DRAFT["financial_effect"]}
    assert r3.check({"issues": ISSUES, "tests": [], **kept}, DRAFT, ROW, seen) == (kept, ISSUES, [], ["900,000 美元"])
    # No listed defect: the draft stays, and its untraceable number is still reported.
    assert r3.check({"issues": [], "tests": TESTS, **PATCH}, DRAFT, ROW, seen) == (DRAFT, [], [], ["900,000 美元"])
    with pytest.raises(ValueError, match="blanks"):
        r3.check({"issues": ISSUES, "tests": [], **PATCH, "baseline": " "}, DRAFT, ROW, seen)
    with pytest.raises(ValueError, match="no source"):
        r3.check({"issues": ISSUES, "tests": [], **PATCH, "prediction": "公司將募得 9,870,000 美元。"}, DRAFT, ROW, seen)


def test_card_with_a_leftover_number_is_sent_back_once_with_the_reason(tmp_path):
    kept = PATCH | {"financial_effect": DRAFT["financial_effect"]}
    out, transport = _store(tmp_path, [{"issues": ISSUES, "tests": [], **kept},
                                       {"issues": ISSUES, "tests": TESTS, **PATCH}])
    r3.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr3.json")
    assert record["card"] == PATCH and record["patched"] and not record["fallback"] and record["attempts"] == 2
    assert record["flagged"] == ["900,000 美元"] and record["unsourced_left"] == [] and record["tests"] == TESTS
    first, second = (_data(text) for _, text, _ in transport.prompts)
    assert "refused" not in first and "900,000 美元" in second["refused"]
    assert transport.prompts[0][0] == "gpt-6.1-terra" and transport.prompts[0][2] == r3.SCHEMA


def test_leftover_twice_keeps_the_patch_and_a_later_refusal_keeps_the_earlier_patch(tmp_path):
    kept = PATCH | {"financial_effect": DRAFT["financial_effect"]}
    out, _ = _store(tmp_path / "a", [{"issues": ISSUES, "tests": [], **kept}] * 2)
    r3.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr3.json")
    assert record["card"] == kept and record["patched"] and not record["fallback"]
    assert record["unsourced_left"] == ["900,000 美元"] and record["attempts"] == 2
    out, _ = _store(tmp_path / "b", [{"issues": ISSUES, "tests": [], **kept},
                                     {"issues": ISSUES, "tests": [], **PATCH, "baseline": ""}])
    r3.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr3.json")
    assert record["card"] == kept and not record["fallback"] and "blanks" in record["errors"][1]


def test_clean_draft_takes_one_call_and_a_twice_refused_patch_falls_back(tmp_path):
    out, transport = _store(tmp_path / "a", [{"issues": ISSUES[:1], "tests": TESTS, **PATCH}], draft=CLEAN)
    r3.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr3.json")
    assert record["attempts"] == 1 and record["flagged"] == [] and len(transport.prompts) == 1
    bad = {"issues": ISSUES[:1], "tests": [], **CLEAN, "baseline": ""}
    out, _ = _store(tmp_path / "b", [bad, bad], draft=CLEAN)
    r3.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr3.json")
    assert record["card"] == CLEAN and record["fallback"] and not record["patched"]


def test_card_is_judged_against_the_generic_second_pass(tmp_path):
    out, _ = _store(tmp_path, [{"issues": ISSUES, "tests": TESTS + [TESTS[0] | {"extra": "要求高於其他用途"}], **PATCH},
                               {"vote": "A", "reason": "r"}, {"vote": "B", "reason": "r"}])
    out.write("cards/N01-Terra-Ng.json", {"card": CLEAN | {"public_check": "補充查核步驟。"}, "patched": True})
    r3.revise_one(out, ROW, "Terra")
    orders = {"N01-Terra-Nr3vNg": ["Nr3", "Ng"]}
    jobs = rv.ballot_jobs(out, [ROW], ["Terra"], r3.PAIRS["Nr3vNg"], "sol", orders)
    assert len(jobs) == 2
    for job in jobs:
        ev.judge_one(out, *job)
    row = r3.report(out, [ROW], orders, "Nr3vNg", backbones=["Terra"])["comparisons"][0]
    # "A" then "B" with the order reversed: Nr3 both times, a win.
    assert (row["win"], row["tie"], row["loss"], row["score"]) == (1, 0, 0, 1.0)
    assert row["tests"] == {"listed": 2, "extra": 1, "other_drivers": 0} and (row["flagged"], row["unsourced_left"]) == (1, 0)
    assert row["no_source_per_card"] == {"Nr3": 0, "Ng": 0} and row["retried"] == 0


def test_orders_are_fixed_per_study_and_cover_the_three_pairs():
    events = [{"id": "N01"}, {"id": "N02"}]
    orders = r3.make_orders("dev72", events)
    assert orders == r3.make_orders("dev72", events) and len(orders) == 2 * len(ev.MODELS) * 3
    assert sorted(orders["N01-Terra-Nr3vNg"]) == ["Ng", "Nr3"] and sorted(orders["N02-Terra-Nr3vN"]) == ["N", "Nr3"]
