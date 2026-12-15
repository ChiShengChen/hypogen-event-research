"""Holdout only. Score a fixed initial panel and all matched allocation controls."""
from collections import Counter
from contextlib import nullcontext
import json
from math import isfinite
from unittest.mock import patch

import tiktoken

from research_app.adapters import ScenarioLive, with_generation
from research_app.allocation import allocate
from research_app.competing import DRAFT, STANCE_LABELS, Proposal
from research_app.stance_evidence import SUBSET_NOTE
from research_app.token_efficiency import V6, V7
from .probe import HERE, MODELS, FIXTURES, packet, panels


def predictions(model):
    expected = {(case, tuple(ids), i) for case, ids, _ in panels() for i in ids}
    outputs = {}
    for row in map(json.loads, (HERE / (model + ".jsonl")).read_text().splitlines()):
        ids, scores = tuple(row["labels"]), row["scores"]
        key = row["case"], ids, row["gold"]
        assert key not in outputs and len(ids) == len(scores) and all(map(isfinite, scores))
        outputs[key] = ids[scores.index(max(scores))]
    assert outputs.keys() == expected
    return outputs


def run():
    enc = tiktoken.get_encoding("o200k_base")
    outputs = {m: predictions(m) for m in MODELS}
    totals, cases = {}, {}
    for case, (_, optional, _) in FIXTURES.items():
        context = packet(case)
        rows = context["evidence"]
        seed = [r for i, r in enumerate(rows) if i not in optional]
        initial = dict.fromkeys(STANCE_LABELS, seed)
        cases[case] = {}
        engine = with_generation(ScenarioLive(), "v20")

        def tokens(side, panel):
            instruction = DRAFT + (SUBSET_NOTE if len(panel) < len(rows) else "")
            messages = engine._messages(Proposal, instruction, dict(context, evidence=panel, stance=side))
            return sum(len(enc.encode_ordinary(msg["content"])) for msg in messages)

        for budget in (64, 128, 256, 512):
            for policy in ("stop", "shortest", "v6", "forced", "v7"):
                engine.identity.update(token_efficiency=V6 if policy == "v6" else V7,
                                       token_extra_budget=0 if policy == "stop" else budget,
                                       token_cost_per_100=0 if policy == "shortest" else 0.1)
                control = patch("research_app.allocation.predict", return_value=1.0)
                with control if policy == "shortest" else nullcontext():
                    selected, log = allocate(context, initial, engine.identity, engine=engine,
                                             force_spend=policy == "forced")
                metric = Counter(extra=0, added=0, qwen=0, llama=0)
                for side, panel in selected.items():
                    labels = tuple(rows.index(row) for row in panel)
                    extra = tokens(side, panel) - tokens(side, seed)
                    assert extra == log["spent"][side]
                    metric.update(extra=extra, added=len(panel) - len(seed))
                    for model, pred in outputs.items():
                        metric[model] += sum(pred[case, labels, i] == i for i in labels)
                assert 0 <= metric["extra"] <= budget
                # Fixed utility scale for all policies, including the no-stop ablation.
                metric["utility"] = (metric["qwen"] + metric["llama"]) / 2 - metric["extra"] * 0.001
                name = f"{budget}/{policy}"
                totals.setdefault(name, Counter()).update(metric)
                cases[case][name] = dict(metrics=metric, allocation=log)
    return dict(totals=totals, cases=cases)


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2, ensure_ascii=False))
