"""Integrity and reporting checks using fabricated, temporary review fixtures.

These fixtures are not experiment observations and never enter public scores.
"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import objective_selector_trial as trial


def assessment(candidate_id, family="G1", score=2):
    return {
        "candidate_id": candidate_id,
        "scores": {axis: score for axis in trial.AXES},
        "goal_aligned": True,
        "actionable_next_step": True,
        "mechanism_family": family,
        "supported_mechanism": True,
        "major_error_flags": [],
        "rationale": "Fabricated unit-test evidence and assessment only.",
        "evidence_ids": ["fixture-evidence"],
    }


def answer_for(packet):
    return {
        "request_sha256": packet["request_sha256"],
        "cases": [
            {
                "case_id": case["case_id"],
                "assessments": [assessment(card["candidate_id"]) for card in case["candidates"]],
            }
            for case in packet["cases"]
        ],
        "limitations": "Fabricated unit-test fixture; not a model evaluation.",
    }


class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.packet = {
            "request_sha256": "fixture-request-hash",
            "cases": [{
                "case_id": "C01",
                "context": {"evidence": [{"id": "fixture-evidence"}]},
                "candidates": [{"candidate_id": "P1"}, {"candidate_id": "P2"}],
            }],
        }

    def test_complete_answer_is_accepted_without_mutation(self):
        answer = answer_for(self.packet)
        before = deepcopy(answer)
        self.assertEqual(set(trial.validate_answer(self.packet, answer)), {"C01"})
        self.assertEqual(answer, before)

    def test_missing_candidate_is_rejected(self):
        answer = answer_for(self.packet)
        answer["cases"][0]["assessments"].pop()
        with self.assertRaisesRegex(ValueError, "coverage"):
            trial.validate_answer(self.packet, answer)

    def test_unknown_case_is_rejected(self):
        answer = answer_for(self.packet)
        answer["cases"][0]["case_id"] = "unknown-case"
        with self.assertRaisesRegex(ValueError, "case ID"):
            trial.validate_answer(self.packet, answer)

    def test_wrong_request_hash_is_rejected(self):
        answer = answer_for(self.packet)
        answer["request_sha256"] = "another-request"
        with self.assertRaisesRegex(ValueError, "another request"):
            trial.validate_answer(self.packet, answer)

    def test_unprovided_evidence_is_rejected(self):
        answer = answer_for(self.packet)
        answer["cases"][0]["assessments"][0]["evidence_ids"] = ["outside-evidence"]
        with self.assertRaisesRegex(ValueError, "provided evidence"):
            trial.validate_answer(self.packet, answer)

    def test_unknown_major_error_kind_is_rejected(self):
        answer = answer_for(self.packet)
        answer["cases"][0]["assessments"][0]["major_error_flags"] = ["generic_dislike"]
        with self.assertRaisesRegex(ValueError, "Unknown major-error"):
            trial.validate_answer(self.packet, answer)


class ReportingTests(unittest.TestCase):
    def test_distinct_counts_follow_evaluation_families(self):
        labels = [assessment("a", "same"), assessment("b", "same")]
        same = trial.evaluated_stats(["a", "b"], labels)
        self.assertEqual(same["useful_distinct"], 1)
        self.assertEqual(same["supported_distinct"], 1)
        self.assertEqual(same["redundant_candidates"], 1)
        labels[1]["mechanism_family"] = "different"
        distinct = trial.evaluated_stats(["a", "b"], labels)
        self.assertEqual(distinct["useful_distinct"], 2)
        self.assertEqual(distinct["redundant_candidates"], 0)

    def test_family_formatting_does_not_create_fake_diversity(self):
        labels = [assessment("a", "G1"), assessment("b", " Ｇ１ "), assessment("c", "g1")]
        result = trial.evaluated_stats(["a", "b", "c"], labels)
        self.assertEqual(result["useful_distinct"], 1)
        self.assertEqual(result["supported_distinct"], 1)
        self.assertEqual(result["redundant_candidates"], 2)

    def test_supported_but_unusable_is_not_supported_useful(self):
        weak = assessment("a")
        weak["scores"]["F"] = 0
        result = trial.evaluated_stats(["a"], [weak])
        self.assertEqual(result["supported_distinct"], 1)
        self.assertEqual(result["supported_useful_distinct"], 0)
        self.assertEqual(result["useful_distinct"], 0)

    def test_empty_selection_has_na_quality_and_zero_yield(self):
        result = trial.evaluated_stats([], [assessment("unused")])
        self.assertIsNone(result["quality_total"])
        self.assertTrue(all(value is None for value in result["axes"].values()))
        self.assertEqual(result["selected"], 0)
        self.assertEqual(result["useful_distinct"], 0)

    def test_aggregate_retains_all_cases_and_case_equal_quality(self):
        high = trial.evaluated_stats(["a", "b"], [assessment("a", "g1"), assessment("b", "g2")])
        low = trial.evaluated_stats(["c"], [assessment("c", score=1)])
        empty = trial.evaluated_stats([], [])
        result = trial.aggregate([high, low, empty])
        self.assertEqual(result["cases"], 3)
        self.assertEqual(result["quality_case_n"], 2)
        self.assertEqual(result["quality_total"], 9)
        self.assertEqual(result["empty_cases"], 1)
        self.assertEqual(result["cases_with_useful"], 2)
        self.assertEqual(result["selected"], 3)


class SealedTrialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.repo, self.source, self.out = [self.base / name for name in ("repo", "source", "trial")]
        self.repo.mkdir()
        self.protocol = {
            "study": "Fabricated integrity fixture",
            "case_ids": ["T1", "T2"],
            "positive_case_ids": ["T1"],
            "expected_pool_sizes": {"hypogen": 3, "astra": 1},
            "expected_original_selected": {"hypogen": 3, "astra": 1},
            "arms": ["hypogen", "astra"],
            "policies": ["source_order", "gate_source_order", "quality_top3", "diverse_quality"],
            "max_selected": 3,
            "card_penalty": 0.05,
            "sensitivity_penalties": [0.0, 0.75],
            "requested_reviewer_model": "fixture-model",
            "stages": ["selection", "evaluation1", "evaluation2"],
            "cases_per_batch": 2,
            "shuffle_seed": 17,
            "primary_comparison": ["hypogen/diverse_quality", "hypogen/source_order"],
            "secondary_comparisons": [],
            "scope": "fabricated unit-test data only",
            "adoption_policy": "never deploy a fixture",
            "publication_scope": "none",
        }
        for relative in trial.SEALED_FILES:
            path = self.repo / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture content\n", encoding="utf-8")
        self.write(self.repo / trial.DOCS / "protocol.json", self.protocol)
        cases = {}
        for case_id in self.protocol["case_ids"]:
            context = {
                "target": case_id, "event_text": "Fixture research target",
                "as_of": "2026-01-01T00:00:00+00:00", "horizon": "2026-12-31",
                "evidence": [{"id": "fixture-evidence", "quote": "Fixture only."}], "claims": [],
            }
            cases[case_id] = {"research_question": "Fixture question", "context": context, "positive": case_id == "T1"}
            for arm in self.protocol["arms"]:
                count = 2 if case_id == "T1" and arm == "hypogen" else 1
                if case_id == "T2" and arm == "astra": count = 0
                candidates = [{"id": f"{case_id}-{arm}-{i}", "mechanism": "Fixture mechanism",
                               "source_field": "private-field", "source_paths": ["/private"],
                               "evidence_ids": ["fixture-evidence"]} for i in range(count)]
                self.write(self.source / "results" / "generation" / f"{case_id}-{arm}.json", {
                    "status": "completed", "shortlist": {"candidates": candidates,
                    "selected_ids": [card["id"] for card in candidates[:3]]},
                })
        self.write(self.source / "cases.json", cases)
        self.repo_patch = patch.object(trial, "REPO", self.repo)
        self.repo_patch.start()
        self.addCleanup(self.repo_patch.stop)
        self.git_patch = patch.object(trial.subprocess, "check_output", return_value="fixture-base\n")
        self.git_patch.start()
        self.addCleanup(self.git_patch.stop)

    @staticmethod
    def write(path, value):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")

    def prepare(self):
        return trial.prepare(self.source, self.out)

    def make_review(self, request_id, with_dispatch=True):
        if with_dispatch:
            trial.dispatch(self.out, request_id, "fixture-worker")
        packet = trial.read(self.out / "requests" / f"{request_id}.json")
        self.write(self.out / "responses" / f"{request_id}.json", answer_for(packet))

    def test_write_once_is_idempotent_but_refuses_changed_content(self):
        path = self.base / "immutable.json"
        trial.write_once(path, {"b": 2, "a": 1})
        original = path.read_bytes()
        trial.write_once(path, {"a": 1, "b": 2})
        self.assertEqual(path.read_bytes(), original)
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            trial.write_once(path, {"a": 9, "b": 2})
        self.assertEqual(path.read_bytes(), original)

    def test_prepare_freezes_all_review_requests_before_labels(self):
        result = self.prepare()
        self.assertEqual(result["requests"], 3)
        self.assertEqual(result["pool_sizes"], {"hypogen": 3, "astra": 1})
        seal = trial.load_seal(self.out)
        self.assertEqual(seal["working_base_commit"], "fixture-base")
        self.assertFalse((self.out / "responses").exists())
        for request_id in seal["requests"]:
            packet = trial.read(self.out / "requests" / f"{request_id}.json")
            for case in packet["cases"]:
                for candidate in case["candidates"]:
                    self.assertNotIn("source_field", candidate)
                    self.assertNotIn("source_paths", candidate)
                    self.assertNotIn("arm", candidate)

    def test_prepare_rejects_baseline_selection_drift(self):
        path = self.source / "results" / "generation" / "T1-hypogen.json"
        value = trial.read(path)
        value["shortlist"]["selected_ids"].reverse()
        self.write(path, value)
        with self.assertRaisesRegex(ValueError, "reconstruction differs"):
            self.prepare()

    def test_code_snapshot_request_and_map_tampering_is_detected(self):
        self.prepare()
        paths = [
            self.repo / "benchmarks/hypothesis_selector.py",
            self.out / "source-snapshot.json",
            self.out / "requests/selection-b1.json",
            self.out / "private/selection-map.json",
        ]
        for path in paths:
            with self.subTest(path=path.name):
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    trial.load_seal(self.out)
                path.write_bytes(original)
                trial.load_seal(self.out)

    def test_ingestion_requires_a_dispatch_record(self):
        self.prepare()
        self.make_review("selection-b1", with_dispatch=False)
        with self.assertRaises(FileNotFoundError):
            trial.ingest(self.out, "selection")

    def test_dispatch_metadata_must_match_the_frozen_request(self):
        self.prepare()
        self.make_review("selection-b1")
        path = self.out / "dispatch/selection-b1.json"
        original = trial.read(path)
        bad_fields = {"request_id": "evaluation1-b1", "request_sha256": "other",
                      "requested_model": "different-model", "fork_turns": "all"}
        for field, value in bad_fields.items():
            with self.subTest(field=field):
                changed = deepcopy(original)
                changed[field] = value
                self.write(path, changed)
                with self.assertRaises(ValueError):
                    trial.ingest(self.out, "selection")
        self.write(path, original)
        self.assertEqual(trial.ingest(self.out, "selection")["assessments"], 4)

    def test_report_replays_identically_and_freezes_accepted_answers(self):
        self.prepare()
        for stage in self.protocol["stages"]:
            self.make_review(f"{stage}-b1")
        trial.report(self.out)
        summary_path = self.out / "summary-public.json"
        original = summary_path.read_bytes()
        trial.report(self.out)
        self.assertEqual(summary_path.read_bytes(), original)
        summary = trial.read(summary_path)
        self.assertEqual(summary["case_count"], 2)
        self.assertEqual(summary["aggregates"]["astra/source_order"]["evaluation1"]["cases"], 2)
        self.assertEqual(summary["aggregates"]["astra/source_order"]["evaluation1"]["empty_cases"], 1)
        self.assertIsNone(summary["provider_tokens"])
        self.assertEqual(summary["generation_requests"], 0)
        response_path = self.out / "responses/selection-b1.json"
        changed = trial.read(response_path)
        changed["limitations"] += " Altered after acceptance."
        self.write(response_path, changed)
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            trial.report(self.out)


if __name__ == "__main__":
    unittest.main()
