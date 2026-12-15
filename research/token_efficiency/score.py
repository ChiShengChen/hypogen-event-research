"""Offline retrieval Pareto frontier and lossless V20 prompt checks."""

from collections import defaultdict
import argparse
import json
from math import isfinite
from pathlib import Path

from research_app.adapters import ScenarioCodex, ScenarioLive
from research_app.competing import DRAFT, Proposal, STANCE_LABELS
from research_app.research import build_context
from research_app.schema import Event
from research_app.supply_research import PROMPT, SupplyBatch, packet
from .retrieval import FILES, HERE, PROFILES, documents


def expand(evidence):
    if isinstance(evidence, list):
        return evidence
    metadata = evidence.get("by_document_id", {})
    return [evidence["shared_by_all_paragraphs"] | metadata.get(row["document_id"], {}) | row
            for row in evidence["paragraphs"]]


def visible_parts(engine, schema, instruction, data):
    if isinstance(engine, ScenarioLive):
        return [r["content"] for r in engine._messages(schema, instruction, data)]
    return [engine._prompt(instruction, data)]


def prefix_counts(engine, data, encoding):
    shared = {key: data[key] for key in ("event_text", "as_of", "target", "horizon", "evidence")}
    sequences = []
    for side in STANCE_LABELS:
        parts = visible_parts(engine, Proposal, DRAFT, dict(shared, stance=side))
        sequences.append([token for text in parts for token in encoding.encode_ordinary(text)])
    lengths = list(map(len, sequences))
    common = next((i for i, ids in enumerate(zip(*sequences)) if len(set(ids)) > 1), min(lengths))
    return {"total": sum(lengths), "common_prefix": common, "repeated": common * (len(sequences) - 1)}


def prompts():
    import tiktoken

    encoding = tiktoken.get_encoding("o200k_base")
    results = {}
    for file in FILES:
        data = packet(build_context(Event.model_validate_json(file.read_bytes())), 6)
        results[file.stem] = {}
        for mode, engine in (("live", ScenarioLive()), ("codex", ScenarioCodex())):
            counts = []
            prefixes = []
            for profile in PROFILES:
                engine.identity.pop("token_efficiency", None)
                if profile != "off":
                    engine.identity["token_efficiency"] = profile
                texts = visible_parts(engine, SupplyBatch, PROMPT, data)
                decoded = json.loads(texts[-1].rsplit("\n\n", 1)[-1])
                prefixes.append(prefix_counts(engine, data, encoding))
                decoded["evidence"] = expand(decoded["evidence"])
                assert decoded == data
                counts.append(sum(len(encoding.encode_ordinary(t)) for t in texts))
            results[file.stem][mode] = {"question_tokens": counts, "stance_tokens": prefixes}
    return results


def score(rows):
    cases = dict(documents())
    expected = {(case, profile, i) for case, docs in cases.items()
                for profile in PROFILES for i in range(len(docs))}
    by_profile = defaultdict(list)
    for row in rows:
        case, profile, gold = row["case"], row["profile"], row["gold"]
        expected.remove((case, profile, gold))
        docs = cases[case]
        quote = docs[gold]["quote"]
        start = (len(quote) - 24) // 2
        assert row["excerpt"] == quote[start:start + 24]
        assert len(row["scores"]) == len(docs) and all(map(isfinite, row["scores"]))
        assert row["prefix"] > 0 and row["tail"] > 0
        by_profile[profile].append(row)
    assert not expected
    result = {}
    hits = {}
    for profile, group in by_profile.items():
        correct = {(r["case"], r["gold"]) for r in group
                   if r["scores"].index(max(r["scores"])) == r["gold"]}
        hits[profile] = correct
        result[profile] = dict(
            input_tokens=sum(r["prefix"] + r["tail"] for r in group),
            correct=len(correct), total=len(group),
            by_case={key: sum(case == key for case, _ in correct) for key in cases},
        )
    for row in result.values():
        row["pareto"] = not any(
            other["input_tokens"] <= row["input_tokens"] and other["correct"] >= row["correct"]
            and (other["input_tokens"] < row["input_tokens"] or other["correct"] > row["correct"])
            for other in result.values()
        )
    initial, packed = hits["compact-v1"], hits["evidence-v2"]
    result["v2_vs_v1"] = {
        "gained": sorted((case, cases[case][i]["id"]) for case, i in packed - initial),
        "lost": sorted((case, cases[case][i]["id"]) for case, i in initial - packed),
    }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=HERE)
    args = parser.parse_args()
    result = {"profiles": PROFILES, "v20": prompts()}
    for name in ("llama", "qwen"):
        with (args.folder / f"{name}.jsonl").open() as stream:
            result[name] = score(map(json.loads, stream))
    print(json.dumps(result, indent=2))
