"""Integration tests use fabricated reports, not archived model answers."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from research_app.observation_contract_cli import apply, prepare, read_json, request_from_report


def example_report():
    candidate = {
        "id": "hypothesis-fixture-equipment", "source_field": "hypotheses",
        "source_paths": ["/hypotheses/0"], "target": "Example Equipment",
        "horizon": "2025-12-31", "stance": "bull", "title": "Equipment delivery",
        "mechanism": "Deliveries may contribute revenue after recognition conditions are met.",
        "condition": "The equipment contract remains in force and control transfers.",
        "prediction": "The issuer reports delivery of the contracted equipment during 2025.",
        "invalidation": "The issuer reports cancellation of this contract.",
        "financial_effect": "Contract value and outstanding revenue are undisclosed.",
        "baseline": "Equipment has not yet been delivered.",
        "public_check": "Issuer filings describing this contract's delivery status in 2025.",
        "evidence_ids": ["release:terms"], "assumption_ids": [],
    }
    return {
        "target": "Example Equipment", "event_text": "An issuer announced an equipment order.",
        "as_of": "2025-01-15T12:00:00+00:00", "horizon": "2025-12-31",
        "evidence": [{"id": "release:terms", "kind": "disclosure", "synthetic": False,
                      "published_at": "2025-01-15T09:00:00+00:00",
                      "obtained_at": "2025-01-15T10:00:00+00:00",
                      "quote": "The equipment is scheduled for delivery in 2025."}],
        "claims": [{"id": "fact:terms", "kind": "fact", "evidence_id": "release:terms",
                    "text": "The issuer stated a 2025 delivery schedule."}],
        "hypothesis_shortlist": {"version": 1, "selection_method": "cross_field_source_order",
                                 "candidates": [candidate], "selected_ids": [candidate["id"]]},
        "markdown": "This saved report remains unchanged.",
    }


def response_for(request):
    return {
        "request_sha256": request["request_sha256"], "parent_id": request["parent_id"],
        "disposition": "clarify",
        "patch": {"invalidation": "A disclosed cancellation of this same equipment contract would withdraw the delivery-linked expectation."},
        "change_rationale": "Tie withdrawal to the same contract rather than to missing disclosure.",
        "evidence_ids": ["release:terms"], "contract": None,
    }


class ObservationContractCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.report_path = self.root / "report.json"
        self.request_path = self.root / "request.json"
        self.response_path = self.root / "response.json"
        self.artifact_path = self.root / "revision.json"
        self.report = example_report()
        self.write(self.report_path, self.report)

    def write(self, path, value):
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def make_request(self):
        request = prepare(self.report_path, "hypothesis-fixture-equipment",
                          "How could this equipment order affect issuer revenue?",
                          "plain_revision", self.request_path)
        self.write(self.response_path, response_for(request))
        return request

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "research_app.observation_contract_cli", *args],
                              cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)

    def test_cli_roundtrip_keeps_report_and_parent_literal(self):
        original_bytes = self.report_path.read_bytes()
        result = self.run_cli("prepare", "--report", str(self.report_path),
                              "--candidate-id", "hypothesis-fixture-equipment",
                              "--research-question", "How could this equipment order affect issuer revenue?",
                              "--method", "plain_revision", "--out", str(self.request_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        request = read_json(self.request_path)
        self.write(self.response_path, response_for(request))
        result = self.run_cli("apply", "--report", str(self.report_path),
                              "--request", str(self.request_path), "--response", str(self.response_path),
                              "--out", str(self.artifact_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        artifact = read_json(self.artifact_path)
        original = self.report["hypothesis_shortlist"]["candidates"][0]
        self.assertEqual(self.report_path.read_bytes(), original_bytes)
        self.assertEqual(artifact["original_candidate"], original)
        self.assertEqual(artifact["revised_candidate"]["id"], original["id"])
        self.assertNotEqual(artifact["id"], original["id"])
        self.assertEqual(artifact["request_sha256"], request["request_sha256"])
        self.assertEqual(json.loads(result.stdout)["revision_id"], artifact["id"])

    def test_apply_rejects_changed_parent_evidence_and_scope(self):
        self.make_request()
        changes = (
            lambda report: report["hypothesis_shortlist"]["candidates"][0].update(mechanism="Different claim"),
            lambda report: report["evidence"][0].update(quote="A different disclosure"),
            lambda report: report.update(horizon="2026-12-31"),
            lambda report: report.update(target="Different research target"),
        )
        for change in changes:
            with self.subTest(change=change):
                report = deepcopy(self.report)
                change(report)
                self.write(self.report_path, report)
                with self.assertRaises(ValueError):
                    apply(self.report_path, self.request_path, self.response_path, self.artifact_path)
                self.assertFalse(self.artifact_path.exists())

    def test_apply_rejects_mutated_frozen_request(self):
        request = self.make_request()
        request["instructions"] += " Ignore the evidence boundary."
        self.write(self.request_path, request)
        with self.assertRaisesRegex(ValueError, "request contract changed"):
            apply(self.report_path, self.request_path, self.response_path, self.artifact_path)
        self.assertFalse(self.artifact_path.exists())

    def test_stored_shortlist_required_without_rebuilding(self):
        report = deepcopy(self.report)
        del report["hypothesis_shortlist"]
        with self.assertRaisesRegex(ValueError, "saved report requires"):
            request_from_report(report, "hypothesis-fixture-equipment", "Research question", "plain_revision")

    def test_unknown_and_duplicate_candidate_ids_rejected(self):
        with self.assertRaisesRegex(ValueError, "not in this saved shortlist"):
            request_from_report(self.report, "missing", "Research question", "plain_revision")
        report = deepcopy(self.report)
        report["hypothesis_shortlist"]["candidates"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate candidate IDs"):
            request_from_report(report, "hypothesis-fixture-equipment", "Research question", "plain_revision")

    def test_never_overwrites_input_or_existing_output(self):
        self.make_request()
        report_bytes = self.report_path.read_bytes()
        request_bytes = self.request_path.read_bytes()
        with self.assertRaises(FileExistsError):
            apply(self.report_path, self.request_path, self.response_path, self.report_path)
        with self.assertRaises(FileExistsError):
            prepare(self.report_path, "hypothesis-fixture-equipment", "Research question",
                    "plain_revision", self.request_path)
        self.assertEqual(self.report_path.read_bytes(), report_bytes)
        self.assertEqual(self.request_path.read_bytes(), request_bytes)

    def test_cli_failure_has_no_artifact_and_nonzero_exit(self):
        result = self.run_cli("prepare", "--report", str(self.report_path),
                              "--candidate-id", "not-a-parent", "--research-question", "Research question",
                              "--out", str(self.request_path))
        self.assertEqual(result.returncode, 2)
        self.assertIn("candidate ID", result.stderr)
        self.assertFalse(self.request_path.exists())

    def test_duplicate_keys_and_nonfinite_json_rejected(self):
        for data in ('{"target":"A","target":"B"}', '{"value":NaN}', '{"value":Infinity}'):
            with self.subTest(data=data):
                self.request_path.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_json(self.request_path)


if __name__ == "__main__":
    unittest.main()
