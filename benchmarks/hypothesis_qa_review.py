"""Export a self-contained HTML review page for a saved Hypogen QA batch."""

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import quote


DEFAULT_BATCH = Path(__file__).resolve().parents[1] / "output" / "hypothesis-qa-100"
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


def build_review(batch, depth_scores=None, *, output=None, standalone=False):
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
    parser.add_argument("--output", type=Path, help="Write review HTML to this path")
    parser.add_argument("--standalone", action="store_true", help="Omit links to local batch and depth score files")
    args = parser.parse_args()
    print(build_review(args.batch.resolve(), args.depth_scores, output=args.output, standalone=args.standalone))


if __name__ == "__main__":
    main()
