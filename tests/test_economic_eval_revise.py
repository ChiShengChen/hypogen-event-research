"""Offline tests for the review-and-patch arm Nr: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_revise as rv

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "financing",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 2.03 Creation of a Direct Financial Obligation. Acme issued a note of $65,000 to its "
                   "sponsor to extend the deadline by one month. " * 6}
DRAFT = {field: f"{field} 原稿" for field in ev.FIELDS} | {"financial_effect": "本票面額 65,000 美元。"}
ISSUES = [{"code": "no_rival", "note": "沒有替代解釋"}]


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt, schema))
        answer = self.answers.pop(0)
        return answer, {"seconds": 0.1, "usage": {}, "cost_usd": 0.02 if "vote" in schema["properties"] else 0.01}


def test_prompt_carries_the_native_inputs_and_the_draft():
    text = rv.prompt(ROW, DRAFT)
    assert text.startswith(rv.PROMPT + ev.SUFFIX)
    data = json.loads(text[len(rv.PROMPT + ev.SUFFIX):])
    assert set(data) == {"event_text", "as_of", "target", "horizon", "evidence", "claims", "supply_edges", "draft"}
    assert data["draft"] == DRAFT
    assert list(rv.SCHEMA["properties"])[0] == "issues"  # the review precedes the card
    assert all(code in rv.PROMPT for code in rv.CODES)


def test_no_listed_defect_keeps_the_draft_even_if_the_answer_rewrites_it():
    answer = {"issues": [], **{field: "改寫" for field in ev.FIELDS}}
    card, issues = rv.check(answer, DRAFT, ROW, au.visible(ROW))
    assert card == DRAFT and issues == []
    unknown = {"issues": [{"code": "style", "note": "x"}], **{field: "改寫" for field in ev.FIELDS}}
    assert rv.check(unknown, DRAFT, ROW, au.visible(ROW))[0] == DRAFT


def test_patch_is_refused_when_it_blanks_a_field_or_adds_an_unsourced_number():
    seen = au.visible(ROW)
    patch = {**DRAFT, "condition": "主要替代解釋是一般展期安排。"}
    assert rv.check({"issues": ISSUES, **patch}, DRAFT, ROW, seen) == (patch, ISSUES)
    with pytest.raises(ValueError, match="blanks"):
        rv.check({"issues": ISSUES, **patch, "baseline": " "}, DRAFT, ROW, seen)
    with pytest.raises(ValueError, match="no source"):
        rv.check({"issues": ISSUES, **patch, "prediction": "公司將募得 9,870,000 美元。"}, DRAFT, ROW, seen)
    # A number from the evidence, or one the draft already carried, is not an addition.
    grounded = {**patch, "prediction": "本票 65,000 美元將於合併時到期。"}
    assert rv.check({"issues": ISSUES, **grounded}, DRAFT, ROW, seen)[0] == grounded


def _stores(tmp_path, answers):
    source = ev.Store(tmp_path / "source")
    source.write("cards/N01-Terra-N.json", {"card": DRAFT})
    transport = Transport(answers)
    out = ev.Store(tmp_path / "out", transport=transport)
    rv.copy_card(source, out, ROW, "Terra", rv.DRAFT)
    return source, out, transport


def test_refused_patch_is_retried_then_judged_against_the_draft(tmp_path):
    patch = {**DRAFT, "condition": "主要替代解釋是一般展期安排。"}
    source, out, transport = _stores(tmp_path, [
        {"issues": ISSUES, **patch, "prediction": "公司將募得 9,870,000 美元。"}, {"issues": ISSUES, **patch},
        {"vote": "A", "reason": "r"}, {"vote": "B", "reason": "r"}])
    rv.revise_one(source, out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr.json")
    assert record["card"] == patch and record["patched"] and not record["fallback"]
    assert record["attempts"] == 2 and "no source" in record["errors"][0] and record["issues"] == ISSUES
    assert transport.prompts[0][0] == "gpt-6.1-terra" and transport.prompts[0][2] == rv.SCHEMA
    orders = {"N01-Terra-NrvN": ["Nr", "N"]}
    jobs = rv.ballot_jobs(out, [ROW], ["Terra"], rv.PAIRS["NrvN"], "sol", orders)
    assert len(jobs) == 2
    for job in jobs:
        ev.judge_one(out, *job)
    assert rv.ballot_jobs(out, [ROW], ["Terra"], rv.PAIRS["NrvN"], "sol", orders) == []
    row = rv.report(out, [ROW], orders, backbones=["Terra"])["comparisons"][0]
    # "A" then "B" with the order reversed: Nr both times, a win.
    assert (row["win"], row["tie"], row["loss"], row["score"]) == (1, 0, 0, 1.0)
    assert row["patched"] == 1 and row["issues"] == {"no_rival": 1} and row["groups"] == {"financing": {
        "win": 1, "tie": 0, "loss": 0}}


def test_unchanged_or_twice_refused_card_is_a_tie_without_ballots(tmp_path):
    bad = {"issues": ISSUES, **DRAFT, "baseline": ""}
    source, out, transport = _stores(tmp_path, [bad, bad])
    rv.revise_one(source, out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Nr.json")
    assert record["card"] == DRAFT and record["fallback"] and not record["patched"] and record["attempts"] == 2
    orders = {"N01-Terra-NrvN": ["N", "Nr"]}
    assert rv.ballot_jobs(out, [ROW], ["Terra"], rv.PAIRS["NrvN"], "sol", orders) == []
    row = rv.report(out, [ROW], orders, backbones=["Terra"])["comparisons"][0]
    assert (row["win"], row["tie"], row["loss"], row["identical"], row["fallback"]) == (0, 1, 0, 1, 1)


def test_orders_are_fixed_per_study_and_cover_both_pairs():
    events = [{"id": "N01"}, {"id": "N02"}]
    orders = rv.make_orders("holdout", events)
    assert orders == rv.make_orders("holdout", events) and len(orders) == 2 * len(ev.MODELS) * 2
    assert sorted(orders["N01-Terra-NrvN"]) == ["N", "Nr"] and sorted(orders["N02-Opus-NrvNx"]) == ["Nr", "Nx"]
