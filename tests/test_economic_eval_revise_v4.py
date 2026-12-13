"""Offline tests for Nr4, Nr's prompt with the flagged-number step and the checkable-threshold rule: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_revise as rv
from research import economic_eval_revise_v3 as r3
from research import economic_eval_revise_v4 as r4

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "financing",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 2.03 Creation of a Direct Financial Obligation. Acme issued a note of $65,000 to its "
                   "sponsor to extend the deadline by one month. " * 6}
CLEAN = {field: f"{field} 原稿" for field in ev.FIELDS} | {"financial_effect": "本票面額 65,000 美元。"}
DRAFT = CLEAN | {"financial_effect": "例如若募得 900,000 美元。"}  # a number the evidence does not carry
ISSUES = [{"code": "no_rival", "note": "沒有替代解釋"}, {"code": "unsupported_number", "note": "900,000 美元"}]
PATCH = CLEAN | {"condition": "主要替代解釋是一般展期安排。"}
KEPT = PATCH | {"financial_effect": DRAFT["financial_effect"]}


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt, schema))
        return self.answers.pop(0), {"seconds": 0.1, "usage": {}, "cost_usd": 0.01}


def _data(text: str) -> dict:
    return json.loads(text[len(r4.PROMPT + ev.SUFFIX):])


def _store(tmp_path, answers, draft=DRAFT):
    transport = Transport(answers)
    out = ev.Store(tmp_path / "out", transport=transport)
    out.write("cards/N01-Terra-N.json", {"card": draft})
    return out, transport


def test_prompt_is_nr_word_for_word_plus_the_additions():
    rest = r4.PROMPT
    for _, addition in r4.ADDITIONS:
        assert rest.count(addition) == 1
        rest = rest.replace(addition, "")
    assert rest == rv.PROMPT + r4.CHECKABLE
    assert r4.SCHEMA == rv.SCHEMA and r4.CODES == rv.CODES
    assert "attributable" not in r4.PROMPT and "歸因" not in r4.PROMPT  # Nr3's rule is not carried over
    with pytest.raises(ValueError, match="no longer carries"):
        r4._build("另一份提示")


def test_prompt_data_is_nr3s_inputs_without_a_schema_for_tests():
    flagged = r3.untraceable(DRAFT, ROW, au.visible(ROW))
    assert [number["number"] for number in flagged] == ["900,000 美元"]
    assert _data(r4.prompt(ROW, DRAFT, flagged, "退回原因")) == json.loads(
        r3.prompt(ROW, DRAFT, flagged, "退回原因")[len(r3.PROMPT + ev.SUFFIX):])
    assert "tests" not in r4.SCHEMA["properties"]


def test_check_keeps_nrs_refusals_and_reports_leftover_numbers():
    seen = au.visible(ROW)
    assert r4.check({"issues": ISSUES, **PATCH}, DRAFT, ROW, seen) == (PATCH, ISSUES, [])
    assert r4.check({"issues": ISSUES, **KEPT}, DRAFT, ROW, seen) == (KEPT, ISSUES, ["900,000 美元"])
    assert r4.check({"issues": [], **PATCH}, DRAFT, ROW, seen) == (DRAFT, [], ["900,000 美元"])
    with pytest.raises(ValueError, match="blanks"):
        r4.check({"issues": ISSUES, **PATCH, "baseline": " "}, DRAFT, ROW, seen)
    with pytest.raises(ValueError, match="no source"):
        r4.check({"issues": ISSUES, **PATCH, "prediction": "公司將募得 9,870,000 美元。"}, DRAFT, ROW, seen)


def test_leftover_number_is_sent_back_once_and_the_last_accepted_patch_is_kept(tmp_path):
    out, transport = _store(tmp_path / "a", [{"issues": ISSUES, **KEPT}, {"issues": ISSUES, **PATCH}])
    r4.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr4.json")
    assert record["card"] == PATCH and record["patched"] and not record["fallback"] and record["attempts"] == 2
    assert record["flagged"] == ["900,000 美元"] and record["unsourced_left"] == []
    first, second = (_data(text) for _, text, _ in transport.prompts)
    assert "refused" not in first and "900,000 美元" in second["refused"]
    assert transport.prompts[0][0] == "gpt-6.1-terra" and transport.prompts[0][2] == rv.SCHEMA
    # Left over twice: the patch stays and the leftover is recorded. A later refusal keeps the earlier patch.
    out, _ = _store(tmp_path / "b", [{"issues": ISSUES, **KEPT}, {"issues": ISSUES, **PATCH, "baseline": ""}])
    r4.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr4.json")
    assert record["card"] == KEPT and not record["fallback"] and record["unsourced_left"] == ["900,000 美元"]
    # Refused twice with nothing accepted: the draft.
    bad = {"issues": ISSUES[:1], **CLEAN, "baseline": ""}
    out, _ = _store(tmp_path / "c", [bad, bad], draft=CLEAN)
    r4.revise_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr4.json")
    assert record["card"] == CLEAN and record["fallback"] and not record["patched"]


def test_card_is_judged_against_nr_and_an_identical_card_is_a_tie(tmp_path):
    out, _ = _store(tmp_path, [{"issues": ISSUES, **PATCH}, {"vote": "A", "reason": "r"}, {"vote": "B", "reason": "r"}])
    out.write("cards/N01-Terra-Nr.json", {"card": KEPT, "patched": True})
    out.write("cards/N01-Terra-Ng.json", {"card": PATCH, "patched": True})
    r4.revise_one(out, ROW, "Terra")
    orders = {"N01-Terra-Nr4vNr": ["Nr", "Nr4"], "N01-Terra-Nr4vNg": ["Nr4", "Ng"]}
    jobs = rv.ballot_jobs(out, [ROW], ["Terra"], r4.PAIRS["Nr4vNr"], "sol", orders)
    assert len(jobs) == 2
    for job in jobs:
        ev.judge_one(out, *job)
    row = r4.report(out, [ROW], orders, "Nr4vNr", backbones=["Terra"])["comparisons"][0]
    # "A" then "B" with the order reversed: Nr both times, a loss for Nr4.
    assert (row["win"], row["tie"], row["loss"], row["score"]) == (0, 0, 1, 0.0)
    assert (row["flagged"], row["unsourced_left"], row["retried"]) == (1, 0, 0)
    assert row["no_source_per_card"] == {"Nr4": 0, "Nr": 1}
    assert rv.ballot_jobs(out, [ROW], ["Terra"], r4.PAIRS["Nr4vNg"], "sol", orders) == []
    same = r4.report(out, [ROW], orders, "Nr4vNg", backbones=["Terra"])["comparisons"][0]
    assert (same["win"], same["tie"], same["loss"], same["identical"]) == (0, 1, 0, 1)


def test_orders_are_fixed_per_study_and_cover_the_three_pairs():
    events = [{"id": "N01"}, {"id": "N02"}]
    orders = r4.make_orders("dev72", events)
    assert orders == r4.make_orders("dev72", events) and len(orders) == 2 * len(ev.MODELS) * 3
    assert sorted(orders["N01-Terra-Nr4vNr"]) == ["Nr", "Nr4"] and orders != r3.make_orders("dev72", events)
