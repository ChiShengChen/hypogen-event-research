"""Offline tests for the holdout confirmation: no model calls."""
import json

import pytest

from research import economic_eval as ev
from research import economic_eval_audit as au
from research import economic_eval_cohort as cohort
from research import economic_eval_holdout as ho

ROW = {"id": "HO01", "target": "Acme Corp", "date": "2026-10-15", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 1.01 Entry into a Material Definitive Agreement. Acme signed a supply agreement. " * 8}
NATIVE = {field: f"{field} 直答" for field in ev.FIELDS}
CONTROL = {field: f"{field} 控制" for field in ev.FIELDS}
BASE = {field: f"{field} 候選" for field in ev.FIELDS}
SHORTLIST = {"candidates": [{"id": "hypothesis-a", "source_field": "stance_cases", "stance": "bull", "title": "t",
                             "evidence_ids": ["S:1"], **BASE}],
             "selected_ids": ["hypothesis-a"], "gaps": []}


def transport(model, prompt, schema):
    """Synthesis, control card, or a ballot that always prefers the Nx card."""
    receipt = {"seconds": 0.1, "usage": {}, "cost_usd": 0.01}
    if "basis_ids" in schema["properties"]:
        return {**{field: f"{field} 整合" for field in ev.FIELDS}, "basis_ids": ["hypothesis-a"]}, receipt
    if "vote" in schema["properties"]:
        data = json.loads(prompt[len(ev.JUDGE_PROMPT):])
        return {"vote": "A" if "控制" in data["A"]["mechanism"] else "B", "reason": "r"}, receipt
    return CONTROL, receipt


def cohort_seal(root, agent="Name contact@example.com"):
    path = root / cohort.OUT / "seal.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"user_agent": agent, "files": {}}))
    return path


def test_redact_keeps_only_a_hash_and_refuses_once_a_run_is_sealed(tmp_path):
    root, output = tmp_path / "repo", tmp_path / "out"
    path = cohort_seal(root)
    assert ho.redact(root, output) and not ho.redact(root, output)
    assert "@" not in path.read_text()
    assert json.loads(path.read_text())["user_agent"]["sha256"] == cohort.sha256(b"Name contact@example.com")
    cohort_seal(root)
    (output / "holdout").mkdir(parents=True)
    (output / "holdout" / "run-seal.json").write_text("{}")
    with pytest.raises(ValueError, match="already sealed"):
        ho.redact(root, output)


def test_seal_needs_redaction_and_stage_one_and_locks_the_plan(tmp_path):
    root, output = tmp_path / "repo", tmp_path / "out"
    for path in ho.SEALED_CODE:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(path)
    cohort_seal(root)
    with pytest.raises(ValueError, match="redact"):
        ho.seal(root, output, "holdout", [ROW], "source")
    ho.redact(root, output)
    with pytest.raises(ValueError, match="stage 1"):
        ho.seal(root, output, "holdout", [ROW], "source")
    ev.seal_run(root, output / "holdout", "holdout", [ROW], "source")
    orders = ho.seal(root, output, "holdout", [ROW], "source")
    assert set(orders) == {f"HO01-{b}-{x}v{y}" for b in ev.MODELS for x, y in ho.PAIRS.values()}
    assert ho.seal(root, output, "holdout", [ROW], "source") == orders
    (root / ho.PLAN).write_text("changed after sealing")
    with pytest.raises(ValueError, match="mismatch"):
        ho.seal(root, output, "holdout", [ROW], "source")


def test_generate_judge_report_and_decide(tmp_path):
    source, out = ev.Store(tmp_path / "holdout"), ev.Store(tmp_path / "holdout-confirm", transport=transport)
    source.write("cards/HO01-Sonnet-N.json", {"card": NATIVE, "errors": [], "attempts": 1, "seconds": 1.0})
    source.write("cards/HO01-Sonnet-A1.json", {"card": BASE, "errors": [], "attempts": 1, "seconds": 1.0})
    out.write("cards/HO01-Sonnet-A1sr.json", {"card": BASE, "rule": "complete_first"})  # derived already
    out.write("shortlists/HO01-Sonnet-A1sr.json", SHORTLIST)
    cards = ho.generate(source, out, [ROW], ["Sonnet"], workers=1, seed="test")
    assert cards == {"N": 1, "A1sr": 1, "A1x": 1, "Nx": 1}
    assert out.read("cards/HO01-Sonnet-Nx.json")["card"] == CONTROL
    assert out.read("cards/HO01-Sonnet-A1x.json")["synthesized"]

    orders = {f"HO01-Sonnet-{x}v{y}": [y, x] for x, y in ho.PAIRS.values()}
    pairs = ["NxvN", "A1xvNx"]
    assert ho.ballots_needed(out, [ROW], ["Sonnet"], pairs, "sol") == 4
    for name in pairs:
        for flip in (0, 1):
            ev.judge_one(out, ROW, "Sonnet", ho.PAIRS[name], "sol", flip, orders)
    assert ho.ballots_needed(out, [ROW], ["Sonnet"], pairs, "sol") == 0
    # Sonnet is a Claude backbone, so the cross-family judge is sol as well.
    sol, cross = (ho.report(out, [ROW], orders, judge, "holdout", ["Sonnet"], pairs) for judge in ("sol", "cross"))
    assert sol["pooled"]["NxvN"]["score"] == 1.0 and sol["pooled"]["NxvN"]["verdict"] == "above"
    assert sol["pooled"]["A1xvNx"]["verdict"] == "below" and cross["pooled"] == sol["pooled"] | {
        name: {**row, "judge": "cross"} for name, row in sol["pooled"].items()}
    assert ho.decide(sol, cross, None)["primary"]["outcome"] == "pending_audit"
    audit = {"comparisons": [{"comparison": "Nx vs N", "measure": "no_source", "p": 1.0, "fewer": 0, "more": 0}],
             "decision": {"faithfulness_gain": False}}
    decision = ho.decide(sol, cross, audit)
    assert decision["primary"]["outcome"] == "confirmed" and not decision["primary"]["incomplete"]
    assert decision["secondary"]["outcome"] == "shortlist_costs" and "exploratory" not in decision
    assert (tmp_path / "holdout-confirm" / "report" / "cross" / "pooled.csv").exists()


def test_pooled_score_averages_backbones_within_an_event_first():
    rows = [{"id": "E1", "outcome": "x", "score": 1.0}, {"id": "E1", "outcome": "y", "score": 0.0},
            {"id": "E2", "outcome": "x", "score": 1.0}, {"id": "E2", "outcome": "x", "score": 1.0},
            {"id": "E3", "outcome": None, "score": None}]
    result = ho.pooled(rows, "seed")
    assert (result["events"], result["score"], result["above"], result["below"]) == (2, .75, 1, 0)


@pytest.mark.parametrize("sol, cross, more, expected", [
    ("above", "above", 3, "confirmed_but_less_faithful"), ("above", "below", 0, "judges_disagree"),
    ("inconclusive", "above", 0, "one_judge"), ("below", "inconclusive", 0, "nx_loses"),
    ("inconclusive", "inconclusive", 0, "not_confirmed")])
def test_primary_outcomes_follow_the_preregistered_table(sol, cross, more, expected):
    def summary(verdict, pending=0):
        return {"pooled": {"NxvN": {"verdict": verdict, "pending": pending, "pairs": 336}},
                "comparisons": [{"comparison": "NxvN", "backbone": "Opus", "score": .7, "holm_p": .01}]}

    audit = {"comparisons": [{"comparison": "Nx vs N", "measure": "no_source", "p": .01, "fewer": 0, "more": more}]}
    primary = ho.decide(summary(sol), summary(cross, pending=40), audit)["primary"]
    assert primary["outcome"] == expected and primary["incomplete"] and primary["backbones_won_sol_holm"] == ["Opus"]


def test_judges_backbones_audit_folders_and_the_budget_guard(tmp_path):
    assert ho.judge_backbones("opus", None) == ["Astra", "Terra", "Luna", "Sol"]
    assert ho.judge_backbones("sol", None) == list(ev.MODELS)
    with ho.audit_folders("holdout"):
        assert au.ARMS["Nx"] == ("holdout-confirm", ho.SEAL) and au.OUT == "holdout-audit"
        assert au.SHORTLIST.format(key="HO01-Opus") == "holdout-confirm/shortlists/HO01-Opus-A1sr.json"
    assert au.ARMS["Nx"][0] == "dev72-control" and au.OUT == "dev72-audit"

    generation = ev.Store(tmp_path / "holdout")
    generation.write("calls/HO01-Opus-N-0.json", {"model": "claude-opus-5-5", "result": {},
                                                  "receipt": {"usage": {}, "cost_usd": 150.0}})
    ballots = ev.Store(tmp_path / "dev-confirm")
    ballots.write("calls/DEV01-Opus-NxvN-sol-vote0.json", {"model": ev.JUDGES["sol"], "result": {},
                                                           "receipt": {"usage": {}}})
    ballots.write("calls/DEV01-Opus-NxvN-sol-vote1.json", {"model": ev.JUDGES["sol"], "result": {},
                                                           "receipt": {"usage": {}, "reused_from": "x"}})
    total = ho.spent(tmp_path)
    assert total["folders"]["holdout"]["generation"] == 150.0
    assert total["total"] == round(150 + ev.PRIOR_USD["ballot"]["sol"], 2)
    ho.guard(tmp_path, 49.0)
    with pytest.raises(SystemExit, match="budget"):
        ho.guard(tmp_path, 50.0)
