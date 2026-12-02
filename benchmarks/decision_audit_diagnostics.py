"""Post-run diagnostics; does not modify prompts, dispatch, or the primary score."""

import argparse
from collections import Counter
import json
from pathlib import Path

from benchmarks import decision_audit_paired as audit
from benchmarks import v9_equal as runner


def diagnose(root):
    groups = audit.read(root / "cases.json")
    cases = {row["id"]: row for rows in groups.values() for row in rows}
    output = {"scope": "post-run diagnostics, not a new selection criterion", "arms": {}, "cases": {}}
    for arm in audit.ARMS:
        counts = Counter()
        details = {}
        for track in groups:
            for ident, row in audit.read(root / f"{track}-{arm}-results.json").items():
                reference = cases[ident]["reference"]
                known = set(cases[ident]["initial_evidence_ids"])
                rounds = []
                for turn, step in enumerate(row["steps"]):
                    findings = step["conclusions"]
                    inspected = inspect_findings(findings, reference, known)
                    rounds.append({"turn": turn, "known_evidence_ids": sorted(known), "findings": inspected})
                    for item in inspected:
                        counts["intermediate_unknown_refs"] += len(item["unknown_refs"])
                        counts["premature_resolution"] += item["resolved_before_required_evidence"]
                    known = {item["id"] for item in step["after"]["evidence"]}
                final = inspect_findings(row["final"]["conclusions"], reference, known)
                for item in final:
                    counts["hypotheses"] += 1
                    counts["status_correct"] += item["status_correct"]
                    counts["required_refs_covered"] += item["required_refs_covered"]
                    counts["final_unknown_refs"] += len(item["unknown_refs"])
                rounds.append({"turn": 2, "known_evidence_ids": sorted(known), "findings": final})
                details[ident] = {"rounds": rounds, "final_reasons": row["final"]["conclusions"],
                                  "actions": [{"kind": step["kind"], "action_id": step["action_id"],
                                               "receipt": step["receipt"]["status"]} for step in row["steps"]]}
        output["arms"][arm] = dict(counts)
        output["cases"][arm] = details
    common = set(output["cases"]["before"]) & set(output["cases"]["after"])
    output["same_action_path"] = sorted(key for key in common if output["cases"]["before"][key]["actions"]
                                       == output["cases"]["after"][key]["actions"])
    runner.journal.atomic(root / "diagnostics.json", output)
    return output


def inspect_findings(findings, reference, known):
    rows = []
    for finding in findings:
        ident = finding["hypothesis_id"]
        expected = reference[ident]
        cited, required = set(finding["evidence_ids"]), set(expected["evidence_ids"])
        rows.append({"hypothesis_id": ident, "status": finding["status"],
                     "reference_status": expected["status"],
                     "status_correct": finding["status"] == expected["status"],
                     "required_refs_covered": required <= cited,
                     "unknown_refs": sorted(cited - known),
                     "resolved_before_required_evidence": finding["status"] != "unresolved" and not required <= known})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    result = diagnose(args.root)
    print(json.dumps({"arms": result["arms"], "same_action_path": result["same_action_path"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
