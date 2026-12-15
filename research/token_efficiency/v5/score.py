"""Compare policies and each one-paragraph intervention on the V4 panel."""
from collections import Counter
import json
from math import isfinite
from pathlib import Path
from unittest.mock import patch

import tiktoken

from research.token_efficiency.v4 import score as v4
from research.token_efficiency.v3.score import capture
from research.token_efficiency.retrieval import FILES, MODELS, documents
from research_app.adapters import ScenarioLive, ScenarioCodex, with_generation
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import V2, V4, V5

HERE = Path(__file__).resolve().parent


def predictions(model, docs):
    scores = v4.lookup(model, docs)
    for row in map(json.loads, (HERE / (model + ".jsonl")).read_text().splitlines()):
        labels, values = tuple(row["labels"]), row["scores"]
        key = row["case"], V2, labels, row["gold"]
        assert key not in scores and len(values) == len(labels) and all(map(isfinite, values))
        scores[key] = labels[values.index(max(values))]
    return scores


def run():
    docs = dict(documents())
    outputs = {m: predictions(m, docs) for m in MODELS}
    encoding = tiktoken.get_encoding("o200k_base")
    draft = json.loads((HERE.parents[2] / "docs/guidance-table/scenario-draft.json").read_text())
    archived = {g["stance"]: {i for c in g["cases"] for i in c["evidence_ids"]}
                for g in draft["stance_cases"]}
    totals, cases, interventions = {}, {}, []
    for file in FILES:
        case = file.stem
        context = build_context(Event.model_validate_json(file.read_bytes()))
        rows = docs[case]
        cases[case] = {}

        def observe(profile, discount=0, price=160):
            metrics = {}
            for key, client in (("live", ScenarioLive), ("codex", ScenarioCodex)):
                engine = with_generation(client(), "v20")
                engine.identity.update(token_cache_discount=discount, token_omission_chars=32,
                                       token_value_chars=price)
                measured, audit = capture(engine, context, profile, encoding)
                metrics[key] = measured["input_tokens"]
                metrics[key + "_weighted"] = measured["input_tokens"] - discount * measured["prefix_overlap"]
            panels = {s: a["included"] for s, a in audit["stance_evidence"].items()}
            metrics["missing"] = sum(len(rows) - len(panel) for panel in panels.values())
            metrics["archive_missing"] = sum(len(archived[s] - set(panel)) for s, panel in panels.items()
                                             if case == "asml-q3")
            matched = {}
            for model, scores in outputs.items():
                correct = []
                for side, panel in panels.items():
                    labels = tuple(i for i, row in enumerate(rows) if row["id"] in panel)
                    assert list(panel) == [rows[i]["id"] for i in labels]
                    correct.extend(side + "/" + rows[i]["id"] for i in labels
                                   if scores[case, V2, labels, i] == i)
                metrics[model] = len(correct)
                matched[model] = set(correct)
            return metrics, panels, audit.get("routing", {}), matched

        for discount in (0, .5):
            for profile, price in ((V4, 0), (V5, 80), (V5, 160), (V5, 320)):
                name = f"{profile}/{discount}/{price}"
                metrics, panels, routing, matched = observe(profile, discount, price)
                totals.setdefault(name, Counter()).update(metrics)
                steps = routing.get("marginal", {}).get("steps", [])
                cases[case][name] = dict(metrics=metrics, panels=panels,
                                         restored=[s["restored"] for s in steps if s["restored"]])
                if discount == 0 and profile == V4:
                    base, initial, original = metrics, panels, matched
                if discount == 0 and price == 160 and steps:
                    for offer in steps[0]["offers"]:
                        ref = offer["id"]

                        def force(packet, side):
                            panel = [r for r in packet["evidence"]
                                     if r["id"] in initial[side] or r["id"] == ref]
                            return panel, {"included": [r["id"] for r in panel]}

                        with patch("research_app.stance_evidence.select", force):
                            counterfactual, _, _, changed = observe(v4.V3)
                        delta = {k: counterfactual[k] - base[k] for k in base}
                        effects = {
                            model: dict(gained=sorted(changed[model] - original[model]),
                                        lost=sorted(original[model] - changed[model]),
                                        net_per_100_tokens=round(100 * delta[model] / delta["live"], 3)
                                        if delta["live"] > 0 else None)
                            for model in outputs
                        }
                        interventions.append(dict(case=case, offer=offer, delta=delta, effects=effects))
    return dict(totals=totals, cases=cases, interventions=interventions,
                archived_citations=sum(map(len, archived.values())))


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2, ensure_ascii=False))
