"""Replay archived retrieval outputs for identical panels under two budget policies."""
from collections import Counter
import json
from unittest.mock import patch

import tiktoken

from research.token_efficiency.v5.score import predictions
from research.token_efficiency.v3.score import capture
from research.token_efficiency.retrieval import FILES, MODELS, documents
from research_app.adapters import ScenarioLive, ScenarioCodex, with_generation
from research_app.allocation import allocate
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import V2, V4, V5, V6


def run():
    docs = dict(documents())
    scores = {model: predictions(model, docs) for model in MODELS}
    encoding = tiktoken.get_encoding("o200k_base")
    cases, totals = {}, {}
    policies = [("v4", V4, 0), ("v5", V5, 0)]
    policies.extend((policy, V6, budget) for budget in (0, 64, 128, 256, 512, 1024)
                    for policy in ("equal", "shared"))
    for file in FILES:
        case = file.stem
        context = build_context(Event.model_validate_json(file.read_bytes()))
        cases[case] = {}
        for mode, client in (("live", ScenarioLive), ("codex", ScenarioCodex)):
            for policy, profile, budget in policies:
                engine = with_generation(client(), "v20")
                engine.identity.update(token_cache_discount=0, token_omission_chars=32,
                                       token_value_chars=160, token_extra_budget=budget)
                with patch("research_app.allocation.allocate", side_effect=lambda *a, **kw:
                           allocate(*a, equal=policy == "equal", **kw)):
                    measured, audit = capture(engine, context, profile, encoding)
                allocation = audit["routing"].get("allocation")
                tokens = measured["input_tokens"]
                if profile == V4:
                    baseline = tokens
                if allocation:
                    assert tokens - baseline == sum(allocation["spent"].values()) <= budget
                    assert allocation["remaining"] == budget - (tokens - baseline)
                metric = Counter(tokens=tokens, extra=tokens - baseline, missing=0, qwen=0, llama=0)
                panels = {}
                for side, panel in audit["stance_evidence"].items():
                    labels = tuple(i for i, r in enumerate(docs[case]) if r["id"] in panel["included"])
                    panels[side] = labels
                    metric["missing"] += len(panel["omitted"])
                    for model, outputs in scores.items():
                        metric[model] += sum(outputs[case, V2, labels, i] == i for i in labels)
                name = f"{mode}/{policy}/{budget}"
                totals.setdefault(name, Counter()).update(metric)
                cases[case][name] = dict(metric=metric, panels=panels, allocation=allocation)
    return dict(totals=totals, cases=cases)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2, ensure_ascii=False))
