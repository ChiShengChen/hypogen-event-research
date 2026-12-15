"""Integration diagnostic only. Includes training cases and cannot measure generalization."""
from collections import Counter
import json

import tiktoken

from research.token_efficiency.v5.score import predictions, documents, MODELS
from research.token_efficiency.v3.score import capture, FILES
from research_app.adapters import ScenarioLive, ScenarioCodex, with_generation
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import V2, V4, V6, V7


def run():
    docs = dict(documents())
    lookup = {model: predictions(model, docs) for model in MODELS}
    enc = tiktoken.get_encoding("o200k_base")
    cases, totals = {}, {}
    for path in FILES:
        case = path.stem
        cases[case] = {}
        context = build_context(Event.model_validate_json(path.read_bytes()))
        for mode, client in (("live", ScenarioLive), ("codex", ScenarioCodex)):
            for profile in (V4, V6, V7):
                engine = with_generation(client(), "v20")
                engine.identity.update(token_cache_discount=0, token_omission_chars=32,
                                       token_extra_budget=128, token_cost_per_100=0.1)
                cost, audit = capture(engine, context, profile, enc)
                tokens = cost["input_tokens"]
                if profile == V4:
                    baseline = tokens
                else:
                    assert tokens - baseline == sum(audit["routing"]["allocation"]["spent"].values()) <= 128
                metric = Counter(tokens=tokens, extra=tokens - baseline, missing=0, qwen=0, llama=0)
                for panel in audit["stance_evidence"].values():
                    ids = tuple(i for i, r in enumerate(docs[case]) if r["id"] in panel["included"])
                    metric["missing"] += len(panel["omitted"])
                    for model, scores in lookup.items():
                        metric[model] += sum(scores[case, V2, ids, i] == i for i in ids)
                name = f"{mode}/{profile}"
                totals.setdefault(name, Counter()).update(metric)
                cases[case][name] = dict(metrics=metric, allocation=audit["routing"].get("allocation"))
    return dict(totals=totals, cases=cases)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2, ensure_ascii=False))
