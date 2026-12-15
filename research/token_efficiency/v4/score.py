"""Offline V20 proposal costs and method-blind exact excerpt retrieval."""
import json
import random
from math import isfinite
from pathlib import Path
from unittest.mock import patch

import tiktoken

from research.token_efficiency.v3 import score as prior
from research.token_efficiency.retrieval import FILES, MODELS, documents
from research_app.adapters import ScenarioLive, ScenarioCodex, with_generation
from research_app.competing import STANCE_LABELS
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import V2, V3, V4

HERE = Path(__file__).resolve().parent
V1 = "compact-v1"
ROUTES = {"full": V2, "stance": V3, "union": "union"}


def control(name, case):
    def select(packet, side):
        rows = packet["evidence"]
        n = len(prior.select(packet, side)[0])
        indices = list(range(len(rows)))
        if name == "random":
            random.Random(f"42/{case}/{side}").shuffle(indices)
        visible = [rows[i] for i in sorted(indices[:n])]
        return visible, {"included": [r["id"] for r in visible]}
    return select


def measure():
    enc = tiktoken.get_encoding("o200k_base")
    cases = prior.prompts()
    for path in FILES:
        case = cases[path.stem]
        context = build_context(Event.model_validate_json(path.read_bytes()))
        for mode, client in (("live", ScenarioLive), ("codex", ScenarioCodex)):
            costs = case[mode]
            engine = with_generation(client(), "v20")
            costs[V1], _ = prior.capture(engine, context, V1, enc)
            for name in ("first", "random"):
                with patch("research_app.stance_evidence.select", control(name, path.stem)):
                    costs[name], audit = prior.capture(engine, context, V3, enc)
                case[name] = audit["stance_evidence"]
            for d in (0, .2, .3, .5, .9):
                engine.identity.update(token_cache_discount=d, token_omission_chars=32)
                metrics, audit = prior.capture(engine, context, V4, enc)
                choice = ROUTES[audit["routing"]["choice"]]
                assert metrics == costs[choice]
                case.setdefault("routes", {})[str(d)] = choice
    return cases


def lookup(model, docs):
    scores = {}
    for folder in (HERE.parent, prior.HERE, HERE):
        for row in map(json.loads, (folder / (model + ".jsonl")).read_text().splitlines()):
            case, gold = row["case"], row["gold"]
            labels = tuple(row.get("labels", range(len(docs[case]))))
            profile = row.get("profile", V2)
            values = row["scores"]
            assert gold in labels and len(values) == len(labels) and all(map(isfinite, values))
            key = case, profile, labels, gold
            assert key not in scores
            scores[key] = labels[values.index(max(values))]
    return scores


def evaluate(cases):
    docs = dict(documents())
    outputs = {model: lookup(model, docs) for model in MODELS}
    results = {}
    for case, record in cases.items():
        rows = docs[case]
        union = {i for a in record["selection"].values() for i in a["included"]}
        for name in record["live"]:
            hits = {} if name in ("random", "first") else dict.fromkeys(outputs, 0)
            missing = []
            protected_missing = []
            for side in STANCE_LABELS:
                visible = {r["id"] for r in rows}
                if name == "union":
                    visible = union
                if name in (V3, "random", "first"):
                    visible = record["selection" if name == V3 else name][side]["included"]
                labels = tuple(i for i, row in enumerate(rows) if row["id"] in visible)
                for i, row in enumerate(rows):
                    if i not in labels:
                        missing.append(side + "/" + row["id"])
                        if row["id"] in record["selection"][side]["protected"]:
                            protected_missing.append(missing[-1])
                        continue
                    for model in hits:
                        profile = name if name in ("off", V1) else V2
                        hits[model] += outputs[model][case, profile, labels, i] == i
            results.setdefault(case, {})[name] = dict(
                hits=hits, missing=missing, protected_missing=protected_missing)
    return results


def summarize(cases, results, mode, d):
    def cost(case, method):
        m = cases[case][mode][method]
        return m["input_tokens"] - d * m["prefix_overlap"]

    totals = {}
    for name in next(iter(cases.values()))[mode].keys() | {"v4", "cost_oracle"}:
        plans = {case: name for case in cases}
        if name == "v4":
            plans = {case: rec["routes"][str(d)] for case, rec in cases.items()}
        if name == "cost_oracle":
            plans = {case: min(ROUTES.values(), key=lambda m: cost(case, m)) for case in cases}
        hits = {} if name in ("first", "random") else {
            model: sum(results[c][m]["hits"][model] for c, m in plans.items()) for model in MODELS}
        totals[name] = dict(cost=round(sum(cost(c, m) for c, m in plans.items()), 2),
                            missing=sum(len(results[c][m]["missing"]) for c, m in plans.items()),
                            protected_missing=sum(len(results[c][m]["protected_missing"])
                                                  for c, m in plans.items()),
                            hits=hits, plans=plans)
    frontier = sorted(a for a, x in totals.items() if not any(
        y["cost"] <= x["cost"] and y["missing"] <= x["missing"] and
        (y["cost"], y["missing"]) != (x["cost"], x["missing"]) for y in totals.values()))
    return dict(cost_vs_missing=frontier, totals=totals)


if __name__ == "__main__":
    cases = measure()
    results = evaluate(cases)
    summary = {mode: {str(d): summarize(cases, results, mode, d) for d in (0, .2, .3, .5, .9)}
               for mode in ("live", "codex")}
    print(json.dumps(dict(summary=summary, cases=cases, retrieval=results),
                     sort_keys=True, ensure_ascii=False, indent=2))
