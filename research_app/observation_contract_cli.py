"""Opt-in preparation and application of bounded hypothesis revisions.

This command uses an already saved report and never calls a model, changes the
report, or replaces its shortlist. Responses are supplied explicitly and saved
as separate revision artifacts. Validation establishes structural consistency,
not semantic correctness or evidence support.
"""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from .observation_contracts import apply_revision, build_revision_request


CONTEXT_FIELDS = ("target", "event_text", "as_of", "horizon", "evidence", "claims")


def read_json(path):
    """Reject duplicate keys and non-finite values instead of silently repairing."""
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid_number(value):
        raise ValueError(f"non-finite JSON number: {value}")

    return json.loads(Path(path).read_text(encoding="utf-8"),
                      object_pairs_hook=unique_object, parse_constant=invalid_number)


def write_new_json(path, value):
    """Create a new artifact; never overwrite a report or a prior experiment."""
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         indent=2, allow_nan=False) + "\n"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(payload)


def request_from_report(report, candidate_id, research_question, method):
    """Use the stored literal shortlist, without recomputing old report versions."""
    if not isinstance(report, dict):
        raise ValueError("saved report must be a JSON object")
    shortlist = report.get("hypothesis_shortlist")
    if not isinstance(shortlist, dict) or not isinstance(shortlist.get("candidates"), list):
        raise ValueError("saved report requires hypothesis_shortlist.candidates; export its saved version")
    candidates = shortlist["candidates"]
    if any(not isinstance(card, dict) or not isinstance(card.get("id"), str)
           or not card["id"].strip() for card in candidates):
        raise ValueError("stored shortlist contains malformed candidate IDs")
    ids = [card["id"] for card in candidates]
    if len(ids) != len(set(ids)):
        raise ValueError("stored shortlist contains duplicate candidate IDs")
    matches = [card for card in candidates if card["id"] == candidate_id]
    if not matches:
        raise ValueError("candidate ID is not in this saved shortlist")
    missing = [key for key in CONTEXT_FIELDS if key not in report]
    if missing:
        raise ValueError(f"saved report is missing context fields: {', '.join(missing)}")
    context = {key: deepcopy(report[key]) for key in CONTEXT_FIELDS}
    return build_revision_request(deepcopy(matches[0]), context, research_question, method)


def prepare(report_path, candidate_id, research_question, method, output_path):
    request = request_from_report(read_json(report_path), candidate_id, research_question, method)
    write_new_json(output_path, request)
    return request


def apply(report_path, request_path, response_path, output_path):
    request = read_json(request_path)
    if not isinstance(request, dict):
        raise ValueError("revision request must be a JSON object")
    for key in ("parent_id", "research_question", "method"):
        if not isinstance(request.get(key), str) or not request[key].strip():
            raise ValueError(f"revision request requires {key}")
    current = request_from_report(read_json(report_path), request["parent_id"],
                                  request["research_question"], request["method"])
    if current != request:
        raise ValueError("saved parent, evidence, scope, or request contract changed; prepare a new request")
    artifact = apply_revision(request, read_json(response_path))
    write_new_json(output_path, artifact)
    return artifact


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    make = subparsers.add_parser("prepare", help="prepare one request from a saved shortlist candidate")
    make.add_argument("--report", type=Path, required=True)
    make.add_argument("--candidate-id", required=True)
    make.add_argument("--research-question", required=True)
    make.add_argument("--method", choices=("plain_revision", "contract_revision"),
                      default="contract_revision")
    make.add_argument("--out", type=Path, required=True)
    accept = subparsers.add_parser("apply", help="validate an external answer and create a sidecar artifact")
    accept.add_argument("--report", type=Path, required=True)
    accept.add_argument("--request", type=Path, required=True)
    accept.add_argument("--response", type=Path, required=True)
    accept.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            result = prepare(args.report, args.candidate_id, args.research_question, args.method, args.out)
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
