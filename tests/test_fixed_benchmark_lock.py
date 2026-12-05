import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.fixed_benchmark_lock import BUDGET, GATES, ROLES, verify_lock


class LockTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.lock = {"version": 1, "data_role": "development", "native_commit": "a" * 40,
                     "budget": copy.deepcopy(BUDGET), "gates": copy.deepcopy(GATES), "artifacts": {}}
        for role in ROLES:
            raw = role.encode()
            (self.root / role).write_bytes(raw)
            self.lock["artifacts"][role] = {"path": role, "sha256": hashlib.sha256(raw).hexdigest()}

    def check(self, expected=None):
        raw = json.dumps(self.lock, sort_keys=True).encode()
        return verify_lock(self.root, raw, expected or hashlib.sha256(raw).hexdigest())

    def test_valid_is_mechanical_only(self):
        result = self.check()
        self.assertEqual(result["artifact_count"], 10)
        self.assertFalse(result["semantic_readiness_verified"])

    def test_artifact_mutation(self):
        (self.root / "dataset").write_text("changed")
        with self.assertRaises(ValueError):
            self.check()

    def test_external_lock_digest(self):
        before = self.check()["lock_sha256"]
        self.lock["native_commit"] = "b" * 40
        with self.assertRaises(ValueError):
            self.check(before)

    def test_budget_and_gate_mutations(self):
        for key, value in (("worker_starts", 9), ("cases", True), ("retries", 2.0)):
            with self.subTest(key=key):
                original = self.lock["budget"][key]
                self.lock["budget"][key] = value
                with self.assertRaises(ValueError):
                    self.check()
                self.lock["budget"][key] = original
        self.lock["gates"]["R_at_2_strict_improvement"] = False
        with self.assertRaises(ValueError):
            self.check()

    def test_missing_role(self):
        del self.lock["artifacts"]["reference_adjudication"]
        with self.assertRaises(ValueError):
            self.check()

    def test_alias_and_escape(self):
        original = self.lock["artifacts"]["target_order"]
        self.lock["artifacts"]["target_order"] = self.lock["artifacts"]["dataset"]
        with self.assertRaises(ValueError):
            self.check()
        self.lock["artifacts"]["target_order"] = dict(original, path="../target_order")
        with self.assertRaises(ValueError):
            self.check()

    def test_duplicate_json_key(self):
        raw = b'{"version":1,"version":1}'
        with self.assertRaises(ValueError):
            verify_lock(self.root, raw, hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    unittest.main()
