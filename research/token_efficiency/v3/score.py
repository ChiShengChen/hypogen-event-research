"""Score all original targets, including excerpts removed before inference."""

from collections import Counter
import json
from math import isfinite
from pathlib import Path

import tiktoken

from research.token_efficiency.score import visible_parts
from research_app.adapters import ScenarioCodex, ScenarioLive, with_generation
from research_app.competing import Proposal, STANCE_LABELS, collect
from research_app.stance_evidence import SUBSET_NOTE, select
from research_app.research import build_context
from research_app.schema import Event
from research_app.token_efficiency import V2, V3
from .probe import FILES, HERE, MODELS, documents, panels


def capture(engine, context, profile, encoding, *, subset=False):
    calls = []
    if profile == "off":
        engine.identity.pop("token_efficiency", None)
    else:
        engine.identity["token_efficiency"] = profile

    def observe(schema, instruction, data):
        assert schema is Proposal
        if subset:
            instruction += SUBSET_NOTE
        parts = visible_parts(engine, schema, instruction, data)
        calls.append([token for part in parts for token in encoding.encode_ordinary(part)])
        return Proposal(case=None, gap="離線計數")

    engine._generate = observe
    _, audit = collect(engine, context)
    assert len(calls) == len(STANCE_LABELS)
    # Upper bound under unlimited exact-prefix reuse, without provider block rounding.
    reused = 0
    for i, sequence in enumerate(calls):
        best = 0
        for earlier in calls[:i]:
            common = next((j for j, (a, b) in enumerate(zip(sequence, earlier)) if a != b),
                          min(len(sequence), len(earlier)))
            best = max(best, common)
        reused += best
    return dict(input_tokens=sum(map(len, calls)), prefix_overlap=reused), audit


def prompts():
    encoding = tiktoken.get_encoding("o200k_base")
    result = {}
    for file in FILES:
        context = build_context(Event.model_validate_json(file.read_bytes()))
        case = result[file.stem] = {}
        for name, client in (("live", ScenarioLive), ("codex", ScenarioCodex)):
            case[name] = {}
            for profile in ("off", V2, V3):
                engine = with_generation(client(), "v20")
                metrics, audit = capture(engine, context, profile, encoding)
                case[name][profile] = metrics
                if profile == V3:
                    case["selection"] = audit["stance_evidence"]
            # Give every stance the union of the four V3 panels at one shared prefix.
            union = {ref for a in case["selection"].values() for ref in a["included"]}
            shared = [r for r in context["evidence"] if r["id"] in union]
            engine = with_generation(client(), "v20")
            case[name]["union"], _ = capture(engine, dict(context, evidence=shared), V2, encoding,
                                              subset=len(shared) < len(context["evidence"]))
    return result


def costs(cases):
    result = {}
    for mode in ("live", "codex"):
        totals = {}
        for profile in ("off", V2, V3, "union"):
            inputs = sum(case[mode][profile]["input_tokens"] for case in cases.values())
            reused = sum(case[mode][profile]["prefix_overlap"] for case in cases.values())
            totals[profile] = {"input": inputs, "overlap": reused, "unique": inputs - reused}
        savings = totals[V2]["input"] - totals[V3]["input"]
        lost = totals[V2]["overlap"] - totals[V3]["overlap"]
        totals["break_even_discount"] = savings / lost if lost > 0 else None
        result[mode] = totals
    return result


def coverage(cases):
    """Compare equal paragraph counts in both source orders, without any model scoring."""
    draft = json.loads((HERE.parents[2] / "docs/guidance-table/scenario-draft.json").read_text())
    archive = {g["stance"]: {ref for c in g["cases"] for ref in c["evidence_ids"]}
               for g in draft["stance_cases"]}
    probes = {
        "asml-q3": {"asml-q3:actual", "asml-q3:guidance", "asml-annual:supplier",
                    "asml-release:statement", "asml-calendar:calendar"},
        "asml-earnings": {"asml-q3:actual", "asml-q3:guidance", "asml-q2-2024:q3-guidance",
                          "asml-q1-2024:history", "asml-investor-day:outlook"},
    }
    result = {}
    for path in FILES:
        if path.stem not in probes:
            continue
        context = build_context(Event.model_validate_json(path.read_bytes()))
        ids = [item["id"] for item in context["evidence"]]
        assert probes[path.stem] <= set(ids)
        for stance, audit in cases[path.stem]["selection"].items():
            n = len(audit["included"])
            selected = set(audit["included"])
            reverse = dict(context, evidence=list(reversed(context["evidence"])))
            _, reverse_audit = select(reverse, stance)
            targets = probes[path.stem]
            record = {
                "v3_missing": sorted(targets - selected),
                "first_n_missing": sorted(targets - set(ids[:n])),
                "last_n_missing": sorted(targets - set(ids[-n:])),
                "reversed_v3_missing": sorted(targets - set(reverse_audit["included"])),
                "changed_after_reversal": selected != set(reverse_audit["included"]),
            }
            if path.stem == "asml-q3":
                record["missing_archived_citations"] = sorted(archive[stance] - selected)
            result[f"{path.stem}/{stance}"] = record
    return result


def retrieval(model, folder):
    original = {}
    with (HERE.parent / f"{model}.jsonl").open() as stream:
        for row in map(json.loads, stream):
            if row["profile"] == V2:
                original[row["case"], row["gold"]] = row
    reduced = {}
    with (folder / f"{model}.jsonl").open() as stream:
        for row in map(json.loads, stream):
            key = row["case"], tuple(row["labels"]), row["gold"]
            assert key not in reduced
            reduced[key] = row
    cases = dict(documents())
    counts = {s: Counter() for s in STANCE_LABELS}
    for case, labels, sides in panels():
        for i, doc in enumerate(cases[case]):
            prior = original[case, i]
            assert prior["excerpt"] in doc["quote"]
            old = prior["scores"].index(max(prior["scores"])) == i
            omitted = i not in labels
            correct = False
            if not omitted:
                if len(labels) == len(cases[case]):
                    correct = old
                else:
                    row = reduced.pop((case, labels, i))
                    scores = row["scores"]
                    assert row["sides"] == sides and len(scores) == len(labels) and all(map(isfinite, scores))
                    correct = labels[scores.index(max(scores))] == i
            for side in sides:
                counts[side].update(total=1, v2=old, v3=correct, omitted=omitted,
                                    lost_by_omission=old and omitted, lost_while_visible=old and not omitted and not correct,
                                    gained=correct and not old)
    assert not reduced
    return counts


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=HERE)
    args = parser.parse_args()
    cases = prompts()
    result = dict(cases=cases, costs=costs(cases), coverage=coverage(cases),
                  retrieval={model: retrieval(model, args.folder) for model in MODELS})
    print(json.dumps(result, indent=2, ensure_ascii=False))
