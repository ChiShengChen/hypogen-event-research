"""Saved-report integration tests use fabricated inputs, not trial responses."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from research_app.goal_completeness import build_goal_spec
from research_app.goal_completeness_cli import apply, prepare, request_from_report
from research_app.observation_contract_cli import read_json
from tests.test_observation_contract_cli import example_report, response_for as base_response_for


QUESTION = "How could this equipment order affect issuer revenue? Separate delivery from revenue recognition."


def example_goal_spec():
    return build_goal_spec(QUESTION, "Example Equipment", "2025-12-31", [
        {"id": "G1", "question_quote": "affect issuer revenue"},
        {"id": "G2", "question_quote": "Separate delivery from revenue recognition"},
    ])


def response_for(request):
    revision = base_response_for(request["base_request"])
    check = None
    if request["method"] == "goal_revision":
        card = {**request["base_request"]["parent_candidate"], **revision["patch"]}
        check = {
            "requirements": [
                {"requirement_id": ident, "before": "partial", "after": "partial",
                 "gap": "Realized revenue and its timing remain undisclosed.",
                 "next_check": "Inspect any later issuer disclosure about the same delivery; availability is unknown.",
                 "card_quotes": [{"field": field, "quote": card[field]}]}
                for ident, field in (("G1", "financial_effect"), ("G2", "mechanism"))
            ],
            "preserved_contribution": "Retain the conditional delivery-to-revenue link.",
            "remaining_limitations": "Neither delivery nor realized revenue is established by this input.",
        }
    return {"request_sha256": request["request_sha256"], "revision": revision, "goal_check": check}


class GoalCompletenessCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.report_path = self.root / "report.json"
        self.spec_path = self.root / "goals.json"
        self.request_path = self.root / "request.json"
        self.response_path = self.root / "response.json"
        self.artifact_path = self.root / "revision.json"
        self.report, self.spec = example_report(), example_goal_spec()
        self.write(self.report_path, self.report)
        self.write(self.spec_path, self.spec)

    def write(self, path, value):
        path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def make_request(self):
        request = prepare(self.report_path, "hypothesis-fixture-equipment", self.spec_path,
                          "plain_revision", self.request_path)
        self.write(self.response_path, response_for(request))
        return request

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "research_app.goal_completeness_cli", *args],
                              cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)

    def test_real_cli_roundtrip_keeps_report_spec_and_parent(self):
        report_bytes, spec_bytes = self.report_path.read_bytes(), self.spec_path.read_bytes()
        result = self.run_cli("prepare", "--report", str(self.report_path),
                              "--candidate-id", "hypothesis-fixture-equipment", "--goal-spec", str(self.spec_path),
                              "--method", "plain_revision", "--out", str(self.request_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        request = read_json(self.request_path)
        self.write(self.response_path, response_for(request))
        result = self.run_cli("apply", "--report", str(self.report_path), "--request", str(self.request_path),
                              "--response", str(self.response_path), "--out", str(self.artifact_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        artifact = read_json(self.artifact_path)
        parent = self.report["hypothesis_shortlist"]["candidates"][0]
        self.assertEqual(self.report_path.read_bytes(), report_bytes)
        self.assertEqual(self.spec_path.read_bytes(), spec_bytes)
        self.assertEqual(artifact["original_candidate"], parent)
        self.assertEqual(artifact["revised_candidate"]["id"], parent["id"])
        self.assertNotEqual(artifact["id"], parent["id"])
        self.assertEqual(artifact["request_sha256"], request["request_sha256"])
        self.assertEqual(json.loads(result.stdout)["revision_id"], artifact["id"])

    def test_apply_rejects_report_drift(self):
        self.make_request()
        changes = (
            lambda report: report["hypothesis_shortlist"]["candidates"][0].update(mechanism="A different claim."),
            lambda report: report["evidence"][0].update(quote="A different disclosure."),
            lambda report: report.update(target="Another issuer"),
            lambda report: report.update(horizon="2026-12-31"),
        )
        for change in changes:
            with self.subTest(change=change):
                report = deepcopy(self.report)
                change(report)
                self.write(self.report_path, report)
                with self.assertRaises(ValueError):
                    apply(self.report_path, self.request_path, self.response_path, self.artifact_path)
                self.assertFalse(self.artifact_path.exists())

    def test_cli_goal_revision_validates_and_preserves_the_goal_check(self):
        result = self.run_cli("prepare", "--report", str(self.report_path),
                              "--candidate-id", "hypothesis-fixture-equipment", "--goal-spec", str(self.spec_path),
                              "--method", "goal_revision", "--out", str(self.request_path))
        self.assertEqual(result.returncode, 0, result.stderr)
        response = response_for(read_json(self.request_path))
        bad_response = deepcopy(response)
        bad_response["goal_check"] = None
        self.write(self.response_path, bad_response)
        rejected = self.run_cli("apply", "--report", str(self.report_path), "--request", str(self.request_path),
                                "--response", str(self.response_path), "--out", str(self.artifact_path))
        self.assertEqual(rejected.returncode, 2)
        self.assertFalse(self.artifact_path.exists())
        self.write(self.response_path, response)
        accepted = self.run_cli("apply", "--report", str(self.report_path), "--request", str(self.request_path),
                                "--response", str(self.response_path), "--out", str(self.artifact_path))
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        artifact = read_json(self.artifact_path)
        self.assertEqual(artifact["goal_check"], response["goal_check"])
        self.assertEqual(artifact["method"], "goal_revision")
        self.assertFalse(artifact["validation"]["semantic_verified"])

    def test_apply_rejects_request_or_goal_tampering(self):
        original = self.make_request()
        changes = (
            lambda request: request.update(instructions="Replace the original task."),
            lambda request: request["goal_spec"]["requirements"][0].update(question_quote="invented requirement"),
            lambda request: request["base_request"]["bounds"].update(max_revised_card_characters=100000),
            lambda request: request.update(version=True),
        )
        for change in changes:
            with self.subTest(change=change):
                request = deepcopy(original)
                change(request)
                self.write(self.request_path, request)
                with self.assertRaises(ValueError):
                    apply(self.report_path, self.request_path, self.response_path, self.artifact_path)
                self.assertFalse(self.artifact_path.exists())

    def test_goal_spec_rejects_wrong_scope_missing_question_and_non_object(self):
        wrong_target, wrong_horizon = deepcopy(self.spec), deepcopy(self.spec)
        wrong_target["research_target"] = "Another issuer"
        wrong_horizon["horizon"] = "2026-12-31"
        for spec in (wrong_target, wrong_horizon, {}, [], None):
            with self.subTest(spec=spec):
                with self.assertRaises(ValueError):
                    request_from_report(self.report, "hypothesis-fixture-equipment", spec, "plain_revision")

    def test_literal_shortlist_and_unique_known_ids_required(self):
        missing = deepcopy(self.report)
        del missing["hypothesis_shortlist"]
        duplicate = deepcopy(self.report)
        duplicate["hypothesis_shortlist"]["candidates"] *= 2
        for report, candidate_id in ((missing, "hypothesis-fixture-equipment"),
                                     (duplicate, "hypothesis-fixture-equipment"),
                                     (self.report, "not-a-parent")):
            with self.subTest(candidate_id=candidate_id):
                with self.assertRaises(ValueError):
                    request_from_report(report, candidate_id, self.spec, "plain_revision")

    def test_existing_inputs_and_outputs_cannot_be_overwritten(self):
        self.make_request()
        before = {p: p.read_bytes() for p in (self.report_path, self.spec_path, self.request_path, self.response_path)}
        for destination in before:
            with self.subTest(destination=destination):
                with self.assertRaises(FileExistsError):
                    apply(self.report_path, self.request_path, self.response_path, destination)
        with self.assertRaises(FileExistsError):
            prepare(self.report_path, "hypothesis-fixture-equipment", self.spec_path,
                    "plain_revision", self.request_path)
        self.assertEqual({p: p.read_bytes() for p in before}, before)

    def test_cli_requires_explicit_method(self):
        result = self.run_cli("prepare", "--report", str(self.report_path),
                              "--candidate-id", "hypothesis-fixture-equipment", "--goal-spec", str(self.spec_path),
                              "--out", str(self.request_path))
        self.assertEqual(result.returncode, 2)
        self.assertIn("--method", result.stderr)
        self.assertFalse(self.request_path.exists())

    def test_cli_rejects_invalid_json_without_creating_output(self):
        for value in ('{"research_question":"A","research_question":"B"}', '{"version":NaN}'):
            with self.subTest(value=value):
                self.spec_path.write_text(value, encoding="utf-8")
                result = self.run_cli("prepare", "--report", str(self.report_path),
                                      "--candidate-id", "hypothesis-fixture-equipment", "--goal-spec", str(self.spec_path),
                                      "--method", "plain_revision", "--out", str(self.request_path))
                self.assertEqual(result.returncode, 2)
                self.assertFalse(self.request_path.exists())


if __name__ == "__main__":
    unittest.main()
