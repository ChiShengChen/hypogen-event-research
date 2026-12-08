"""Offline tests for the S3 synthesis arm: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_synthesis as sx

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 1.01 Entry into a Material Definitive Agreement. Acme signed a supply agreement. " * 8}
FULL = {field: f"{field} 候選" for field in ev.FIELDS}
SHORTLIST = {"candidates": [{"id": "hypothesis-a", "source_field": "stance_cases", "stance": "bull", "title": "t",
                             "source_paths": ["/stance_cases/0/cases/0"], "assumption_ids": [],
                             "evidence_ids": ["S:1"], **FULL},
                            {"id": "hypothesis-b", "source_field": "hypotheses", "stance": "bear", "title": "",
                             "source_paths": ["/hypotheses/1"], "assumption_ids": [], "evidence_ids": ["S:1"],
                             **{**FULL, "baseline": ""}}],
             "selected_ids": ["hypothesis-a", "hypothesis-b"], "gaps": [{"source_field": "assessment", "text": "缺口"}]}


def answer(basis, mechanism="整合機制"):
    return {**{field: f"{field} 整合" for field in ev.FIELDS}, "mechanism": mechanism, "basis_ids": basis}


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt, schema))
        return self.answers.pop(0), {"seconds": 0.1, "usage": {}, "cost_usd": 0.01}


def stores(tmp_path, answers):
    derived = ev.Store(tmp_path / "derived")
    derived.write("cards/N01-Haiku-A1sr.json", {"card": FULL, "rule": "complete_first"})
    derived.write("shortlists/N01-Haiku-A1sr.json", SHORTLIST)
    transport = Transport(answers)
    return derived, ev.Store(tmp_path / "out", transport=transport), transport


def test_prompt_carries_native_inputs_candidates_and_gaps_only():
    text = sx.prompt(ROW, SHORTLIST)
    assert text.startswith(sx.PROMPT + ev.SUFFIX)
    data = json.loads(text[len(sx.PROMPT + ev.SUFFIX):])
    assert {"event_text", "evidence", "claims", "target", "horizon"} <= data.keys()
    assert [c["id"] for c in data["candidates"]] == ["hypothesis-a", "hypothesis-b"]
    assert "source_paths" not in data["candidates"][0] and "baseline" not in data["candidates"][1]
    assert data["gaps"] == ["缺口"]


def test_check_refuses_empty_mechanism_or_unknown_basis():
    assert sx.check(answer(["hypothesis-b"]), SHORTLIST) == {**{f: f"{f} 整合" for f in ev.FIELDS},
                                                            "mechanism": "整合機制"}
    with pytest.raises(ValueError, match="basis"):
        sx.check(answer(["hypothesis-z"]), SHORTLIST)
    with pytest.raises(ValueError, match="basis"):
        sx.check(answer([]), SHORTLIST)
    with pytest.raises(ValueError, match="mechanism"):
        sx.check(answer(["hypothesis-a"], mechanism=" "), SHORTLIST)


def test_synthesis_retries_then_records_the_card(tmp_path):
    derived, out, transport = stores(tmp_path, [answer(["nope"]), answer(["hypothesis-a", "hypothesis-b"])])
    sx.synthesize_one(derived, out, ROW, "Haiku")
    record = out.read("cards/N01-Haiku-A1x.json")
    assert record["synthesized"] and not record["fallback"] and record["attempts"] == 2
    assert record["basis_ids"] == ["hypothesis-a", "hypothesis-b"] and "basis_ids" in record["errors"][0]
    assert set(record["card"]) == set(ev.FIELDS) and record["card"]["mechanism"] == "整合機制"
    assert transport.prompts[0][0] == "claude-haiku-5-5" and "basis_ids" in transport.prompts[0][2]["required"]
    sx.synthesize_one(derived, out, ROW, "Haiku")
    assert len(transport.prompts) == 2


def test_failed_synthesis_keeps_the_a1sr_card(tmp_path):
    derived, out, _ = stores(tmp_path, [answer(["nope"]), answer([])])
    sx.synthesize_one(derived, out, ROW, "Haiku")
    record = out.read("cards/N01-Haiku-A1x.json")
    assert record["card"] == FULL and record["fallback"] and not record["synthesized"]


def test_orders_follow_the_a1sr_order():
    derived = {f"N01-{b}-A1srvN": ["N", "A1sr"] for b in ev.MODELS}
    assert sx.orders_for(derived, [ROW])["N01-Opus-A1xvN"] == ["N", "A1x"]
