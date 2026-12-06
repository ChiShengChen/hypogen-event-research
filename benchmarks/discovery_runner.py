"""Offline handoff runner. No network calls; external execution must be recorded."""
import argparse
import hashlib
import json
from pathlib import Path
from benchmarks.hypothesis_discovery_v1 import ARMS, score

METHODS = {
    "direct": "Use your strongest direct reasoning to discover valuable hypotheses.",
    "reflection": "Draft hypotheses, critique assumptions and revise within the same budget.",
    "diverse": "Explore distinct mechanisms, deduplicate and rank within the same budget.",
    "hypogen": "Map causal variables and independent antecedents, explore competing paths, select complementary hypotheses and a discriminating observation within the same budget.",
}
COMMON = "Return exactly three distinct hypotheses with claim, mechanism, assumptions, prediction, falsifier and research value; one next question with feasible source, timing, alternative observations and update rules. Do not invent facts. Label conjecture."

def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()

def prepare(dataset, limits):
    cases = dataset["cases"]
    if len(cases) != 6 or len({c["id"] for c in cases}) != 6:
        raise ValueError("six unique cases required")
    if dataset.get("role") != "development":
        raise ValueError("development only")
    for c in cases:
        for k in ("event", "goal", "cutoff", "horizon", "evidence"):
            if not c.get(k):
                raise ValueError("missing case field: " + k)
    if not limits.get("requested_model") or not limits.get("max_output_tokens"):
        raise ValueError("explicit resource limits required")
    return {a: {"cases": cases, "limits": limits, "instruction": COMMON + " " + METHODS[a],
                "dataset_sha256": hashlib.sha256(canonical(dataset)).hexdigest()} for a in ARMS}

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    prep = sub.add_parser("prepare")
    prep.add_argument("dataset", type=Path)
    prep.add_argument("limits", type=Path)
    prep.add_argument("output", type=Path)
    s = sub.add_parser("score")
    s.add_argument("dataset", type=Path)
    s.add_argument("ratings", type=Path)
    audit = sub.add_parser("report", help="score joined ratings and include axis and diversity totals")
    audit.add_argument("dataset", type=Path)
    audit.add_argument("ratings", type=Path)
    args = p.parse_args()
    dataset = json.loads(args.dataset.read_text())
    if args.cmd == "prepare":
        packets = prepare(dataset, json.loads(args.limits.read_text()))
        args.output.mkdir(parents=True, exist_ok=False)
        for arm, packet in packets.items():
            (args.output / (arm + ".json")).write_bytes(canonical(packet))
    else:
        from benchmarks.discovery_review import report

        evaluate = report if args.cmd == "report" else score
        print(json.dumps(evaluate(json.loads(args.ratings.read_text()), [c["id"] for c in dataset["cases"]]), indent=2))

if __name__ == "__main__":
    main()
