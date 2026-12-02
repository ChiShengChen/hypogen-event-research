"""Guards against reusing another request and reporting unobserved costs as zero."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from benchmarks import decision_audit_paired as audit
from benchmarks import v9_equal as runner


class DecisionAuditReplayTests(unittest.TestCase):
    def test_agent_answer_requires_matching_dispatch_and_resume_is_immutable(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            job = runner.queue_job(root, "synthetic", "before-r0")
            request = {"schema": {}, "prompt": "Only the visible data."}
            transform = lambda _arm, _case, response: {"response": response}
            pending = audit.file_attempt(root, job, request, transform)
            self.assertEqual(pending["status"], "awaiting_external_response")
            self.assertFalse(list((root / "calls").glob("*.json")))
            runner.journal.atomic(job / "answer.json", {"cases": []})
            with self.assertRaisesRegex(ValueError, "dispatch receipt"):
                audit.file_attempt(root, job, request, transform)
            runner.journal.atomic(job / "agent.json", {
                "agent_id": "test-worker", "request_sha256": runner.digest(request)})
            completed = audit.file_attempt(root, job, request, transform)
            self.assertEqual(completed["status"], "completed")
            self.assertEqual(audit.file_attempt(root, job, request, transform), completed)
            with self.assertRaisesRegex(ValueError, "request changed"):
                audit.file_attempt(root, job, request | {"prompt": "Different data"}, transform)

    def test_incomplete_run_preserves_missing_cost_and_has_no_winning_gate(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "calls").mkdir()
            runner.journal.atomic(root / "protocol.json", {"transport": "test"})
            runner.journal.atomic(root / "calls" / "synthetic-before-r0.json", {
                "case": "synthetic", "call": "before-r0", "status": "interrupted",
                "elapsed_seconds": None, "usage": None})
            summary = audit.report(root)
            self.assertEqual(summary["metrics"]["before"]["complete_pairs"], 0)
            self.assertEqual(summary["metrics"]["before"]["missing_latency_count"], 1)
            self.assertIsNone(summary["metrics"]["before"]["summed_observed_call_seconds"])
            self.assertIsNone(summary["metrics"]["before"]["usage"])
            self.assertFalse(summary["exploratory_gate_met"])


if __name__ == "__main__":
    unittest.main()
