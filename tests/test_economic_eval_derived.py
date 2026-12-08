"""Offline tests for the derived dev72 arms (S1 selection, S2 repair): no model calls."""
import json

from research import economic_eval as ev
from research import economic_eval_derived as dv
from research_app.adapters import Fixture
from research_app.scenario_research import ScenarioHypotheses

ROW = {"id": "N01", "target": "Acme Corp", "date": "2024-07-15", "group": "agreements",
       "url": "https://www.sec.gov/Archives/edgar/data/1/2/a.htm",
       "evidence": "Item 1.01 Entry into a Material Definitive Agreement. Acme signed a supply agreement. " * 8}


def candidate(ident, source, **fields):
    return {"id": ident, "source_field": source, **{field: fields.get(field, "") for field in ev.FIELDS}}


def test_complete_first_keeps_order_and_falls_back_to_the_61_selection():
    full = {field: "x" for field in ev.FIELDS}
    shortlist = {"candidates": [candidate("h1", "hypotheses", mechanism="m", condition="c"),
                                candidate("s1", "stance_cases", **{**full, "baseline": "  "}),
                                candidate("s2", "stance_cases", **full),
                                candidate("s3", "stance_cases", **full)],
                 "selected_ids": ["h1", "s1", "s2"]}
    chosen, rule = dv.complete_first(shortlist)
    assert (chosen["id"], rule) == ("s2", "complete_first")
    shortlist["candidates"] = shortlist["candidates"][:2]
    chosen, rule = dv.complete_first(shortlist)
    assert (chosen["id"], rule) == ("h1", "fallback_first_selected")


def test_repair_copies_scope_and_drops_only_unresolvable_entries():
    context = {"target": "Acme Corp", "horizon": "2025-01-11",
               "evidence": [{"id": "S:1", "kind": "disclosure"}, {"id": "X", "kind": "scenario"}]}
    raw = {"hypotheses": [{"stance": "bull", "target": "Acme Corp 現金", "horizon": "2025-01-11"},
                          {"stance": "bear", "target": "Acme Corp", "horizon": "2025Q1"}],
           "assessment": {"evidence_limits": [{"evidence_id": "S:1"}, {"evidence_id": "S:1"}, {"evidence_id": "X"}],
                          "public_checks": [{"evidence_ids": ["S:1"]}, {"evidence_ids": ["S:1", "S:9"]}],
                          "supply_chain": [{"evidence_ids": ["S:1"]}]}}
    fixed, actions = dv.repair(raw, context)
    assert [(h["target"], h["horizon"]) for h in fixed["hypotheses"]] == [("Acme Corp", "2025-01-11")] * 2
    assert fixed["assessment"]["evidence_limits"] == [{"evidence_id": "S:1"}]
    assert fixed["assessment"]["public_checks"] == [{"evidence_ids": ["S:1"]}]
    assert fixed["assessment"]["supply_chain"] == [{"evidence_ids": ["S:1"]}]
    assert actions == ["hypotheses/0/target", "hypotheses/1/horizon", "assessment/evidence_limits/1",
                       "assessment/evidence_limits/2", "assessment/public_checks/1"]
    assert raw["hypotheses"][0]["target"] == "Acme Corp 現金"  # the recorded draft is not modified
    assert dv.repair(fixed, context) == (fixed, [])


class Transport:
    """Fake models: a production draft (optionally with a mangled target), a native card, fixed ballots."""

    def __init__(self, bad_target_arms=()):
        self.prompts, self.bad = [], set(bad_target_arms)

    def __call__(self, model, prompt, schema):
        self.prompts.append((model, prompt))
        if "hypotheses" in schema["properties"]:
            data = json.loads(prompt.rsplit("\n\n", 1)[1])
            draft = Fixture().hypotheses(data).model_dump()
            result = ScenarioHypotheses(**draft, business_linkages=[], business_linkage_gap="待查連動業務。",
                                        stance_cases=[]).model_dump(mode="json")
            if "ECONOMIC BRIDGE" not in prompt:  # A0: its own wording, and a mangled target if asked
                for hypothesis in result["hypotheses"]:
                    hypothesis["mechanism"] += "（A0）"
                if "A0" in self.bad:
                    result["hypotheses"][0]["target"] += " 現金"
            return result, {"seconds": 0.1, "usage": {}}
        if "vote" in schema["properties"]:
            return {"vote": "B", "reason": "r"}, {"seconds": 0.1, "usage": {}, "cost_usd": 0.05}
        return {field: f"{field} text" for field in ev.FIELDS}, {"seconds": 0.1, "usage": {}}


def test_derive_rescues_format_failures_replays_faithfully_and_reuses_identical_ballots(tmp_path):
    source_root, out_root = tmp_path / "dev72", tmp_path / "derived"
    source = ev.Store(source_root, transport=Transport(bad_target_arms={"A0"}))
    for arm in ("A0", "A1", "N"):
        ev.generate_one(source, ROW, "Luna", arm)
    assert source.read("cards/N01-Luna-A0.json")["card"] is None
    assert "標的或期間" in source.read("cards/N01-Luna-A0.json")["errors"][0]
    source_orders = {f"N01-{b}-{x}v{y}": [y, x] for b in ev.MODELS for x, y in ev.COMPARISONS}
    for flip in (0, 1):
        ev.judge_one(source, ROW, "Luna", ("A1", "N"), "sol", flip, source_orders)

    out = ev.Store(out_root)
    dv.copy_native(source, out, ROW, "Luna")
    for variant in dv.VARIANTS:
        dv.derive_one(source, out, ROW, "Luna", variant)
    cards = {v: out.read(f"cards/N01-Luna-{v}.json") for v in dv.VARIANTS}
    assert cards["A0s"]["card"] is None and cards["A0s"]["errors"]
    assert cards["A0sr"]["card"] and cards["A0sr"]["source_attempt"] == 0
    assert cards["A0sr"]["repairs"] == ["hypotheses/0/target"]
    # No stance cases or linkages in the fixture draft, so S1 falls back to the #61 first selection.
    assert cards["A1s"]["rule"] == "fallback_first_selected" and cards["A1s"]["same_as_source"]
    assert cards["A1sr"]["card"] == cards["A1s"]["card"] and cards["A1sr"]["repairs"] == []
    assert out.read("cards/N01-Luna-N.json") == source.read("cards/N01-Luna-N.json")

    orders = {key: value for key, value in dv.derived_orders(source_orders, [ROW]).items()}
    assert (orders["N01-Luna-A1svN"], source_orders["N01-Luna-A1vN"]) == (["N", "A1s"], ["N", "A1"])
    judge = Transport()
    reuse = dv.Reuse([source_root, out_root], transport=judge)
    store = ev.Store(out_root, transport=reuse)
    assert dv.ballots(store, reuse, [ROW], ["Luna"], ["A1s", "A0sr"], "sol", orders) == {
        "recorded": 0, "reusable": 2, "new": 2, "no_pair": 0}
    for variant in ("A1s", "A0sr"):
        for flip in (0, 1):
            ev.judge_one(store, ROW, "Luna", (variant, "N"), "sol", flip, orders)
    # A1s shows the same cards in the same order as the recorded A1 vs N ballots: reused, not re-asked.
    assert out.read("calls/N01-Luna-A1svN-sol-vote0.json")["receipt"]["reused_from"] == "dev72/N01-Luna-A1vN-sol-vote0"
    assert len(judge.prompts) == 2
    cards_shown = {"A0sr": cards["A0sr"]["card"], "N": out.read("cards/N01-Luna-N.json")["card"]}
    assert judge.prompts[0][1] in {dv.ballot_prompt(ROW, cards_shown, orders["N01-Luna-A0srvN"], f) for f in (0, 1)}

    summary = dv.report(store, source, [ROW], orders, backbones=["Luna"])
    rows = {r["comparison"]: r for r in summary["comparisons"]}
    # Both ballots say "B"; with the order reversed between them the arms disagree: a tie.
    assert (rows["A1s vs N"]["tie"], rows["A0sr vs N"]["tie"], rows["A0s vs N"]["loss"]) == (1, 1, 1)
    assert summary["ballots"] == {"reused": 2, "new": 2, "usd_priced": 0.1}
