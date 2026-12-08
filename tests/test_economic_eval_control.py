"""Offline tests for the N+ control arm: no model calls."""
import json

from research import economic_eval as ev
from research import economic_eval_control as cx
from research import economic_eval_synthesis as sx

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 1.01 Entry into a Material Definitive Agreement. Acme signed a supply agreement. " * 8}


def test_control_instruction_matches_synthesis_except_for_candidates():
    synthesis, control = sx.PROMPT.splitlines(), cx.PROMPT.splitlines()
    assert len(control) == len(synthesis) == 6
    assert control[2:5] == synthesis[2:5]
    assert synthesis[1].replace("；可合併多張候選", "") == control[1]
    assert not any(word in cx.PROMPT for word in ("candidates", "basis_ids", "gaps", "候選"))
    text = cx.prompt(ROW)
    assert text.startswith(cx.PROMPT + ev.SUFFIX)
    data = json.loads(text[len(cx.PROMPT + ev.SUFFIX):])
    assert set(data) == {"event_text", "as_of", "target", "horizon", "evidence", "claims", "supply_edges"}


class Transport:
    def __init__(self, answers):
        self.answers, self.prompts = list(answers), []

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt, schema))
        answer = self.answers.pop(0)
        if "vote" in schema["properties"]:
            return answer, {"seconds": 0.1, "usage": {}, "cost_usd": 0.02}
        return answer, {"seconds": 0.1, "usage": {}, "cost_usd": 0.01}


def test_control_card_is_retried_recorded_and_judged_against_a1x(tmp_path):
    card = {field: f"{field} 對照" for field in ev.FIELDS}
    synthesis = ev.Store(tmp_path / "synthesis")
    synthesis.write("cards/N01-Sonnet-A1x.json", {"card": {f: f"{f} 整合" for f in ev.FIELDS}, "synthesized": True})
    transport = Transport([{**card, "mechanism": " "}, card, {"vote": "A", "reason": "r"}, {"vote": "B", "reason": "r"}])
    out = ev.Store(tmp_path / "out", transport=transport)
    cx.copy_arm(synthesis, out, ROW, "Sonnet")
    cx.control_one(out, ROW, "Sonnet")
    record = out.read("cards/N01-Sonnet-Nx.json")
    assert record["card"] == card and record["attempts"] == 2 and "empty" in record["errors"][0]
    assert transport.prompts[0][0] == "claude-sonnet-5-5" and transport.prompts[0][2] == ev.CARD_SCHEMA
    orders = {"N01-Sonnet-A1xvNx": ["A1x", "Nx"]}
    for flip in (0, 1):
        ev.judge_one(out, ROW, "Sonnet", cx.PAIR, "sol", flip, orders)
    summary = cx.report(out, [ROW], orders, backbones=["Sonnet"])
    row = summary["comparisons"][0]
    # "A" then "B" with the order reversed: A1x both times, a win.
    assert (row["win"], row["loss"], row["score"]) == (1, 0, 1.0)
    assert summary["generation"] == {"calls": 2, "usd": 0.02} and summary["ballots"]["count"] == 2
