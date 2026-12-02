"""Prepare and apply opt-in goal-completeness revisions of saved hypotheses.

A frozen goal specification is supplied explicitly. This command selects the
literal saved candidate, creates a request, or validates an externally supplied
response. It makes no model calls and never replaces the original report.
Structural checks and quoted passages do not establish semantic correctness.
"""

import argparse
import json
from pathlib import Path

from .goal_completeness import METHODS, apply_revision, build_revision_request
from .observation_contract_cli import (
    read_json, request_from_report as base_request_from_report, write_new_json,
)
from .observation_contracts import canonical_json


def request_from_report(report, candidate_id, goal_spec, method):
    """Bind a goal specification to the saved literal parent and cutoff context."""
    if type(goal_spec) is not dict:
        raise ValueError("goal_spec must be a JSON object")
    question = goal_spec.get("research_question")
    if type(question) is not str or not question.strip():
        raise ValueError("goal_spec requires a nonempty research_question")
    # Reuse the original saved-shortlist selector and six-field context. It
    # validates source eligibility without regenerating a shortlist or card.
    base = base_request_from_report(report, candidate_id, question, "plain_revision")
    return build_revision_request(base["parent_candidate"], base["context"],
                                  question, method, goal_spec)


def prepare(report_path, candidate_id, goal_spec_path, method, output_path):
    request = request_from_report(read_json(report_path), candidate_id,
                                  read_json(goal_spec_path), method)
    write_new_json(output_path, request)
    return request


def apply(report_path, request_path, response_path, output_path):
    request = read_json(request_path)
    if type(request) is not dict:
        raise ValueError("revision request must be a JSON object")
    for key in ("parent_id", "method"):
        if type(request.get(key)) is not str or not request[key].strip():
            raise ValueError(f"revision request requires {key}")
    current = request_from_report(read_json(report_path), request["parent_id"],
                                  request.get("goal_spec"), request["method"])
    if canonical_json(current) != canonical_json(request):
        raise ValueError("saved parent, evidence, scope, goal or request changed; prepare a new request")
    artifact = apply_revision(request, read_json(response_path))
    write_new_json(output_path, artifact)
    return artifact


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    make = subparsers.add_parser("prepare", help="prepare one request using a frozen goal specification")
    make.add_argument("--report", type=Path, required=True)
    make.add_argument("--candidate-id", required=True)
    make.add_argument("--goal-spec", type=Path, required=True)
    make.add_argument("--method", choices=METHODS, required=True)
    make.add_argument("--out", type=Path, required=True)
    accept = subparsers.add_parser("apply", help="validate an external response and save a separate revision")
    accept.add_argument("--report", type=Path, required=True)
    accept.add_argument("--request", type=Path, required=True)
    accept.add_argument("--response", type=Path, required=True)
    accept.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare(args.report, args.candidate_id, args.goal_spec, args.method, args.out)
        else:
            result = apply(args.report, args.request, args.response, args.out)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(json.dumps({"command": args.command, "output": str(args.out),
                      "parent_id": result["parent_id"], "request_sha256": result["request_sha256"],
                      **({"revision_id": result["id"]} if args.command == "apply" else {})},
                     ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
