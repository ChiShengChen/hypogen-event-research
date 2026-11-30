"""Export a self-contained HTML review page for a saved Hypogen QA batch."""

import argparse
from base64 import b64encode
import json
import os
import re
from pathlib import Path
from urllib.parse import quote
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BATCH = ROOT / "output" / "hypothesis-qa-100"
DEFAULT_E1_PILOT = ROOT / "docs" / "experiments" / "hypothesis-improvement" / "e1-pilot"
TEMPLATE = Path(__file__).with_suffix(".html")
DEPTH_AXES = ("focus", "discrimination", "verification", "update")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def local_link(path, batch):
    return quote(os.path.relpath(path, batch)) if path.is_file() else None


def depth_review(review):
    scores = [review[axis] for axis in DEPTH_AXES]
    if any(type(score) is not int or not 0 <= score <= 2 for score in scores):
        raise ValueError(f"Invalid depth score for {review['id']}")
    return review | {"total": sum(scores)}


def include_depth_scores(path, rounds, link_to):
    context_path = path.parent / "packets" / "a.json"
    context_by_id = {}
    if context_path.is_file():
        for case in read_json(context_path)["generated"]:
            context = {key: value for key, value in case.items() if key != "questions"}
            context_by_id.update((question["id"], context) for question in case["questions"])
    by_id = {row["id"]: row for row in rounds}
    seen = set()
    bank_ids = set()
    generated = []
    for row in read_json(path):
        row_id = row["id"]
        if row_id in seen:
            raise ValueError(f"Duplicate depth row {row_id}")
        seen.add(row_id)
        scores = {
            "primary": depth_review(row["primary_review"]),
            "repeats": [depth_review(item) for item in row["repeat_reviews"]],
        }
        if row["set"] == "bank":
            bank_ids.add(row_id)
            original = by_id.get(row_id)
            if not original or any(original[key] != row[key] for key in ("issuer", "question")):
                raise ValueError(f"Depth row {row_id} does not match the QA batch")
            original["depth"] = scores
        else:
            if row["set"] != "generated" or row["action"] not in {"ask", "wait", "stop"} or row_id in by_id:
                raise ValueError(f"Unexpected generated depth row {row_id}")
            trace = path.parent / row["trace"]
            generated.append({
                key: row[key] for key in ("id", "issuer", "arm", "action", "question")
            } | {
                "depth": scores,
                "rationale": row.get("rationale"),
                "context": context_by_id.get(row_id, {}),
                "path": link_to(trace),
                "proposal": read_json(trace).get("proposal") if trace.is_file() else None,
            })
    if bank_ids != by_id.keys():
        raise ValueError("Depth scores do not cover the QA batch")
    return {
        "generated": generated,
        "report": link_to(path.parent / "report.md"),
        "csv": link_to(path.parent / "scores.csv"),
    }


def include_e1(pilot, link_to, standalone):
    results = read_json(pilot / "e1-results.json")
    execution = read_json(pilot / "e1-execution.json")
    replay = pilot / "e1-replay.zip"
    if replay.is_file():
        with ZipFile(replay) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            cases = json.loads(archive.read("cases.json"))
    else:
        manifest = read_json(pilot / "manifest.json")
        cases = read_json(pilot / "cases.json")
    if (results["seal_id"] != manifest["seal_id"] or cases.keys() != results["cases"].keys()
            or results["model"] != execution["model"]):
        raise ValueError("E1 report does not match the sealed cases")

    rows = []
    for case_id, result in results["cases"].items():
        case = cases[case_id]
        trials = [trial for trial in execution["generation_ledger"] if trial["case_id"] == case_id]
        candidates = [candidate for trial in trials for candidate in (trial["raw_candidates"] or [])]
        candidate_ids = {candidate["candidate_id"] for candidate in candidates}
        methods = result["methods"]
        for method in methods.values():
            if not set(method["selected_ids"]) <= candidate_ids:
                raise ValueError(f"E1 selection refers to a missing candidate in {case_id}")
        general, targeted = (methods[name] for name in ("generic_rank", "target_bridge"))
        comparison = "incomplete"
        if general["status"] == targeted["status"] == "completed":
            comparison = "same" if set(general["display_sha256"]) == set(targeted["display_sha256"]) else "different"
        rows.append({
            "id": case_id, "issuer": case["issuer"], "question": case["research_question"],
            "mode": "positive" if case["positive"] else "negative", "context": case["context"],
            "raw": result["raw"], "admitted": result["admitted"], "eligible_pool": result["eligible_pool"],
            "comparison": comparison, "paired": all(m["status"] == "completed" for m in methods.values()),
            "methods": {name: {key: method.get(key) for key in ("status", "selected_ids", "failure_reason")}
                        for name, method in methods.items()},
            "candidates": candidates, "quality": results["blind_quality"][case_id],
            "trials": [{key: trial.get(key) for key in ("replicate", "status", "gap", "elapsed_seconds", "failure_reason")}
                       for trial in sorted(trials, key=lambda trial: trial["replicate"])],
        })
    blind = pilot / "e1-blind-review.zip"
    return {
        "rows": rows, "model": execution["model"], "human": results["human_review"],
        "generation": execution["generation"], "selection": execution["selection"],
        "planned_selection_trials": execution["planned_selection_trials"],
        "report": link_to(pilot / "e1-report.md"), "execution": link_to(pilot / "e1-execution.json"),
        "blind": ("data:application/zip;base64," + b64encode(blind.read_bytes()).decode("ascii")
                  if standalone else link_to(blind)),
    }


def build_review(batch, depth_scores=None, *, output=None, standalone=False, e1_pilot=None):
    output = output or batch / "review.html"

    def link_to(path):
        return None if standalone else local_link(path, output.parent)

    protocol = read_json(batch / "protocol.json")
    summary = read_json(batch / "summary.json")
    rounds = []
    for round_id, index in summary["rounds"].items():
        if not re.fullmatch(r"qa[0-9]+-r[0-9]+", round_id):
            raise ValueError(f"Unexpected QA round ID: {round_id}")
        round_path = batch / "rounds" / f"{round_id}.json"
        record = read_json(round_path) if round_path.is_file() else {}
        context = record.get("context") or {}
        raw = []
        for name in record.get("model_calls", []):
            if not re.fullmatch(rf"{round_id}-call[0-9]+\.json", name):
                raise ValueError(f"Unexpected model trace name: {name}")
            trace_path = batch / "model-calls" / name
            if trace_path.is_file():
                trace = read_json(trace_path)
                raw.append({
                    "path": link_to(trace_path),
                    "response": trace.get("raw_response"),
                })
        rounds.append({
            "id": round_id,
            "issuer": index["issuer"],
            "round": int(round_id.rsplit("-r", 1)[1]),
            "mode": index["mode"],
            "question": index["question"],
            "status": index["status"],
            "review": index.get("review"),
            "answer": record.get("answer"),
            "elapsed": record.get("elapsed_seconds"),
            "context": {
                key: context[key]
                for key in ("event_text", "as_of", "horizon", "selected_hypothesis", "conditional_inputs")
                if key in context
            },
            "path": link_to(round_path),
            "raw": raw,
        })
    data = {
        "batch": protocol["run_id"],
        "reviewer": protocol["reviewer"],
        "rounds": rounds,
        "archive": link_to(batch / "hypogen-qa-100.zip"),
    }
    if depth_scores is None and batch == DEFAULT_BATCH:
        candidate = batch.with_name("hypothesis-question-depth") / "scores.json"
        if candidate.is_file():
            depth_scores = candidate
    if depth_scores is not None:
        data["depth"] = include_depth_scores(depth_scores, rounds, link_to)
    if e1_pilot is None and batch == DEFAULT_BATCH and DEFAULT_E1_PILOT.is_dir():
        e1_pilot = DEFAULT_E1_PILOT
    if e1_pilot is not None:
        data["e1"] = include_e1(e1_pilot, link_to, standalone)
    # Embedded JSON must never terminate the HTML script data element.
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    temporary = output.with_suffix(".html.tmp")
    temporary.write_text(TEMPLATE.read_text(encoding="utf-8").replace("__QA_DATA__", payload, 1), encoding="utf-8")
    temporary.replace(output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", type=Path, default=DEFAULT_BATCH, help="Directory containing a completed QA batch")
    parser.add_argument("--depth-scores", type=Path, help="Depth evaluation scores.json for this QA batch")
    parser.add_argument("--e1-pilot", type=Path, help="Optional directory containing a sealed E1 pilot and its report")
    parser.add_argument("--output", type=Path, help="Write review HTML to this path")
    parser.add_argument("--standalone", action="store_true", help="Omit links to local batch and depth score files")
    args = parser.parse_args()
    print(build_review(args.batch.resolve(), args.depth_scores, output=args.output, standalone=args.standalone,
                       e1_pilot=args.e1_pilot))


if __name__ == "__main__":
    main()
