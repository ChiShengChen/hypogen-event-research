"""Offline tests for Ng, the generic second-pass control for Nr: no model calls."""
import json

from research import economic_eval as ev
from research import economic_eval_revise as rv
from research import economic_eval_revise_control as rc

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "financing",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 2.03 Creation of a Direct Financial Obligation. Acme issued a note of $65,000 to its "
                   "sponsor to extend the deadline by one month. " * 6}
DRAFT = {field: f"{field} 原稿" for field in ev.FIELDS}


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt, schema))
        return self.answers.pop(0), {"seconds": 0.1, "usage": {}, "cost_usd": 0.01}


def test_control_prompt_has_the_same_inputs_and_no_defect_list():
    text = rc.prompt(ROW, DRAFT)
    assert json.loads(text[len(rc.PROMPT + ev.SUFFIX):]) == json.loads(rv.prompt(ROW, DRAFT)[len(rv.PROMPT + ev.SUFFIX):])
    assert not any(code in rc.PROMPT for code in rv.CODES) and "issues" not in rc.PROMPT


def test_control_card_passes_the_same_refusals_and_is_judged_against_nr(tmp_path):
    revised = {**DRAFT, "condition": "補充替代解釋。"}
    generic = {**DRAFT, "public_check": "補充查核步驟。"}
    transport = Transport([{**generic, "prediction": "公司將募得 9,870,000 美元。"}, generic,
                           {"vote": "A", "reason": "r"}, {"vote": "B", "reason": "r"}])
    out = ev.Store(tmp_path / "out", transport=transport)
    out.write("cards/N01-Terra-N.json", {"card": DRAFT})
    out.write("cards/N01-Terra-Nr.json", {"card": revised, "patched": True})
    rc.control_one(out, ROW, "Terra")
    record = out.read("cards/N01-Terra-Ng.json")
    assert record["card"] == generic and record["patched"] and record["attempts"] == 2
    assert "no source" in record["errors"][0] and transport.prompts[0][2] == ev.CARD_SCHEMA
    orders = {"N01-Terra-NrvNg": ["Nr", "Ng"]}
    for job in rv.ballot_jobs(out, [ROW], ["Terra"], rc.PAIRS["NrvNg"], "sol", orders):
        ev.judge_one(out, *job)
    row = rc.report(out, [ROW], orders, backbones=["Terra"])["comparisons"][0]
    assert (row["win"], row["tie"], row["loss"], row["control_patched"]) == (1, 0, 0, 1)
