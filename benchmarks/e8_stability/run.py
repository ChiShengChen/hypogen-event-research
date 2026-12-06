"""Seal and execute anonymous E8 shortlist comparisons with three separate CLI passes."""

import argparse
import json
from pathlib import Path
import signal
import sys
from datetime import datetime, timezone
from threading import Event
from time import monotonic
from typing import Literal
from zipfile import ZipFile

from pydantic import Field

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e5 as e5
from benchmarks import hypothesis_improvement_e6_main as judging
from benchmarks import hypothesis_improvement_live as live
from benchmarks import hypothesis_selector as p1
from benchmarks import objective_selector_trial as p1_trial
from benchmarks.hypothesis_improvement_e2_eval import CardJudgment
from benchmarks.v9_equal import digest, journal, make_request
from research_app.schema import Nonempty, Schema


OUT = Path(__file__).resolve().parent
DOCS = e5.DOCS / "e8-confirmation"
PHASES = ("select", "judge-a", "judge-b")
BATCH_SIZE = 4
SPACING = 152
MODELS = {"select": "gpt-6.2-astra", "judge-a": "gpt-6.2-sol", "judge-b": "gpt-6.2-sol"}
INTENSITY = Literal[0, 1, 2]


class Quality(Schema):
    E: INTENSITY
    M: INTENSITY
    A: INTENSITY
    P: INTENSITY
    F: INTENSITY
    U: INTENSITY


class SelectorGrade(CardJudgment):
    scores: Quality
    goal_aligned: bool
    actionable_next_step: bool
    mechanism_family: Nonempty
    major_error_flags: list[str]


class SelectorGrades(Schema):
    cards: list[SelectorGrade]


def inputs():
    baseline = e1.read(DOCS / "selection.json")
    with ZipFile(DOCS / "e8-replay.zip") as archive:
        original = json.loads(archive.read("manifest.json"))
        cases = json.loads(archive.read("cases.json"))
    with ZipFile(DOCS / "e8-reviewer-a.zip") as archive:
        cards = json.loads(archive.read("cards.json"))
    if digest(original) != baseline["manifest_sha256"] or digest(cases) != original["cases_sha256"]:
        raise ValueError("E8 manifest or dataset mismatch")
    full_cards = {}
    for ident, raw in baseline["cases"].items():
        alias = raw["alias"]
        full_cards[alias] = cards[alias] | {"task": cards[alias]["task"] | {"positive": cases[ident]["positive"]}}
    if digest(full_cards) != baseline["cards_sha256"]:
        raise ValueError("E8 anonymous card hash mismatch")
    return baseline, full_cards


def packet(baseline, cards, phase):
    packed = {}
    for row in baseline["cases"].values():
        alias = row["alias"]
        eligible = {item["id"] for pool in row["eligible"].values() for item in pool}
        notes = {code for method in row["methods"].values() for code in method["note_ids"]}
        task = cards[alias]["task"]
        if phase == "select":
            task = {field: value for field, value in task.items() if field not in {"reference", "positive"}}
        eligible = eligible if phase == "select" else eligible | notes
        packed[alias] = {"case": alias, "task": task, "cards": [
            {"code": code, "hypothesis": text} for code, text in sorted(cards[alias]["candidates"].items())
            if code in eligible]}
    return packed


def schema_for(phase):
    return SelectorGrades if phase == "select" else judging.Assessment


def rubric(phase):
    short_reason = (
        " Give a specific Traditional Chinese reason of about 25 to 55 characters per card. "
        "Use only this packet's evidence and supplied citation IDs. Return only the schema answer. "
        "Some cases have no cards; return no entries for those cases."
    )
    if phase != "select":
        return judging.RUBRIC + short_reason
    rules = (ROOT / "docs/experiments/objective-selector/review-rubric.md").read_text()
    excerpt = rules[rules.index("| 軸"):rules.index("## 固定的派生定義")]
    return (
        "You assign source-blind selection labels under the P1 rubric below. "
        "Assess each anonymous candidate on its own and use only its event, research objective, "
        "point-in-time evidence and claim index. Use exact case and candidate IDs. Assign an identical "
        "mechanism family string to equivalent mechanisms within a case. Fill only requested schema fields "
        "(reason is rationale); assess six 0, 1, or 2 quality axes, alignment and next step separately. "
        "Return every card once.\n" + excerpt + short_reason
    )


def make_batches(baseline, cards):
    result = {}
    for phase in PHASES:
        packed = packet(baseline, cards, phase)
        order = sorted(packed)
        for start in range(0, len(order), BATCH_SIZE):
            group = [packed[alias] for alias in order[start:start + BATCH_SIZE]]
            if phase == "judge-b":
                group = [row | {"cards": list(reversed(row["cards"]))} for row in reversed(group)]
            request = make_request(schema_for(phase), rubric(phase), {"cases": group})
            key = f"{phase}-{start // BATCH_SIZE + 1:02d}"
            result[key] = {"phase": phase, "request_sha256": digest(request), "request": request,
                           "cases": [row["case"] for row in group],
                           "cards": [[row["case"], card["code"]] for row in group for card in row["cards"]]}
    return result


def seal():
    baseline, cards = inputs()
    batches = make_batches(baseline, cards)
    files = {name: e1.file_hash(Path(module.__file__)) for name, module in
             (("selector", p1), ("live", live), ("e7_judge", judging))}
    manifest = {
        "created_at": journal.now(), "scope": "E8 new issuer historical packets; model-only evaluation",
        "baseline_sha256": digest(baseline), "request_sha256": digest(batches),
        "candidate_counts": {phase: sum(len(row["cards"]) for row in batches.values() if row["phase"] == phase)
                             for phase in PHASES},
        "e8_generation_calls_added": 0, "review_calls_planned": len(batches),
        "max_repair_calls_per_malformed_batch": 1,
        "model_by_pass": MODELS, "reasoning_effort": "medium", "spacing_seconds": SPACING,
        "p1_policies": ["quality_top3", "diverse_quality"], "p1_card_penalty": 0.05,
        "primary_value": ["all_assigned_supported_principal_hit_at_3", "all_assigned_negative_success",
                          "major_error_cases", "unsupported_attribution_negative_cases"],
        "secondary": ["cards_delivered", "valid_cards", "mean_shared_span_risk", "set_jaccard",
                      "retained_shortlist_after_remove_one_span", "retained_principal_after_remove_one_span"],
        "perturbation": "remove one of the three archived paragraph spans; discard candidates requiring it; "
                        "rerun the same ranking with fixed original candidate text, notes and quality labels; no generation or regrading",
        "source_code_hashes": files | {"runner": e1.file_hash(Path(__file__))},
    }
    journal.atomic(OUT / "requests.json", batches)
    journal.atomic(OUT / "manifest.json", manifest)
    print(json.dumps({k: manifest[k] for k in ("review_calls_planned", "candidate_counts")}, ensure_ascii=False))


def sealed():
    manifest = e1.read(OUT / "manifest.json")
    batches = e1.read(OUT / "requests.json")
    baseline, cards = inputs()
    modules = (("selector", p1), ("live", live), ("e7_judge", judging))
    current_hashes = {name: e1.file_hash(Path(module.__file__)) for name, module in modules}
    if (manifest["request_sha256"] != digest(batches) or manifest["baseline_sha256"] != digest(baseline)
            or manifest["source_code_hashes"] != current_hashes | {"runner": e1.file_hash(Path(__file__))}):
        raise ValueError("Frozen stability test inputs or source changed")
    return manifest, batches, baseline, cards


def labels(batch, phase, response, cards):
    marked = schema_for(phase).model_validate(response).model_dump()["cards"]
    pairs = {(row["case"], row["code"]): row for row in marked}
    expected = {tuple(row) for row in batch["cards"]}
    if len(marked) != len(expected) or pairs.keys() != expected:
        raise ValueError(f"review coverage mismatch: missing={sorted(expected - pairs.keys())}, extras={sorted(pairs.keys() - expected)}")
    for (alias, code), row in pairs.items():
        visible = {span["id"] for span in cards[alias]["task"]["evidence"]}
        if set(row["evidence_ids"]) - visible:
            raise ValueError(f"{alias} {code} uses evidence outside of the frozen packet")
        if phase == "select" and set(row["major_error_flags"]) - p1_trial.FLAGS:
            raise ValueError(f"{alias} {code} unknown selector error flag")
    return pairs


def run(stop):
    manifest, batches, _, _ = sealed()
    traces = OUT / "attempts"
    traces.mkdir(exist_ok=True)
    latest = max((datetime.fromisoformat(row["started_at"]) for path in (traces / "calls").glob("*.json")
                  if (row := e1.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    pacing = {"spacing": SPACING,
              "next_start": monotonic() + max(0, SPACING - (datetime.now(timezone.utc) - latest).total_seconds())}
    capacity = Event()
    results = {}
    for phase in PHASES:
        jobs = [(key, "review", batch["request"] | {"request_sha256": batch["request_sha256"]},
                 {"request_sha256": batch["request_sha256"]})
                for key, batch in batches.items() if batch["phase"] == phase]
        settings = {"model": manifest["model_by_pass"][phase], "per_call_timeout_seconds": 240}
        states, _ = live.dispatch(traces, jobs, settings, 1, stop, capacity, True, (traces,), pacing)
        results[phase] = live.rollup(states)
        journal.atomic(OUT / "execution.json", results)
        if capacity.is_set() or stop.is_set():
            break
    print(json.dumps(results, ensure_ascii=False), flush=True)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("phase", choices=("seal", "run"))
    phase = args.parse_args().phase
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(OUT):
        if phase == "seal":
            if (OUT / "manifest.json").exists():
                raise ValueError("stability test already sealed")
            seal()
        else:
            run(stop)


if __name__ == "__main__":
    main()
