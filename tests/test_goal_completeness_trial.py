"""P2b integrity and analysis checks; all source/review data are fabricated."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks import goal_completeness_trial as trial
from tests.test_observation_contracts import inputs, response as base_response
from research_app.goal_completeness import build_goal_spec


def fixture_spec(question, context):
    return build_goal_spec(question, context["target"], context["horizon"], [
        {"id": "G1", "question_quote": "existing order"},
        {"id": "G2", "question_quote": "stated-period revenue"}])


def response(req):
    revision = base_response(req["base_request"])
    check = None
    if req["method"] == "goal_revision":
        check = {"requirements": [{"requirement_id": g["id"], "before": "partial", "after": "partial",
                    "gap": "Fabricated fixture gap remains unresolved.",
                    "next_check": "Check the same stated-period issuer disclosure, if available.",
                    "card_quotes": [{"field": "invalidation", "quote": revision["patch"]["invalidation"]}]}
                    for g in req["goal_spec"]["requirements"]],
                 "preserved_contribution": "Keep the conditional existing-order contribution.",
                 "remaining_limitations": "Fabricated test, not experimental evidence."}
    return {"request_sha256": req["request_sha256"], "revision": revision, "goal_check": check}


def rating(ident, score=2):
    return {"candidate_id": ident, "scores": {a: score for a in trial.AXES},
            "goal_alignment": 2, "goal_coverage": {"G1": score, "G2": score}, "actionable_next_step": True, "claim_kind": "conditional_mechanism",
            "support_scope": ["premise"], "major_error_flags": [],
            "rationale": "Fabricated independent review fixture, not an experimental observation.",
            "evidence_ids": ["fixture-e1"]}


def evaluation_answer(packet):
    return {"request_sha256": packet["request_sha256"], "limitations": "Fabricated fixture only.",
            "cases": [{"case_id": c["case_id"], "assessments": [rating(x["candidate_id"]) for x in c["candidates"]]}
                      for c in packet["cases"]]}


class EvaluationValidationTests(unittest.TestCase):
    def setUp(self):
        self.packet = {"request_sha256": "fixture-hash", "cases": [{"case_id": "C01",
            "context": {"evidence": [{"id": "fixture-e1"}]}, "goal_spec": {"requirements": [{"id": "G1"}, {"id": "G2"}]}, "candidates": [{"candidate_id": "P01"}, {"candidate_id": "P02"}]}]}

    def test_complete_review_is_not_mutated(self):
        answer = evaluation_answer(self.packet)
        before = deepcopy(answer)
        self.assertEqual(set(trial.validate_evaluation(self.packet, answer)), {"C01"})
        self.assertEqual(answer, before)

    def test_missing_duplicate_unknown_and_wrong_hash_fail(self):
        for mode in ("missing", "duplicate", "unknown", "hash", "extra-field"):
            with self.subTest(mode=mode):
                answer = evaluation_answer(self.packet)
                rows = answer["cases"][0]["assessments"]
                if mode == "missing": rows.pop()
                if mode == "duplicate": rows[1] = deepcopy(rows[0])
                if mode == "unknown": rows[0]["candidate_id"] = "unknown"
                if mode == "hash": answer["request_sha256"] = "other"
                if mode == "extra-field": rows[0]["contract"] = {}
                with self.assertRaises(ValueError): trial.validate_evaluation(self.packet, answer)

    def test_semantic_label_types_and_evidence_are_strict(self):
        alterations = [
            ("goal_alignment", True), ("goal_alignment", 2.0), ("actionable_next_step", 1),
            ("claim_kind", "proven"), ("support_scope", []), ("support_scope", ["premise", "unresolved"]),
            ("support_scope", ["premise", "premise"]), ("major_error_flags", ["unregistered_flag"]),
            ("evidence_ids", ["unknown-evidence"]), ("rationale", " "),
            ("goal_coverage", {"G1": 2}), ("goal_coverage", {"G1": 2, "G2": True}),
            ("goal_coverage", {"G1": 2, "G2": 2, "G3": 2}), ("goal_coverage", {"G1": 2, "G2": 2.0}),
        ]
        for key, value in alterations:
            with self.subTest(key=key, value=value):
                answer = evaluation_answer(self.packet)
                answer["cases"][0]["assessments"][0][key] = value
                with self.assertRaises(ValueError): trial.validate_evaluation(self.packet, answer)
        for value in (True, 1.0, -1, 3):
            answer = evaluation_answer(self.packet)
            answer["cases"][0]["assessments"][0]["scores"]["F"] = value
            with self.assertRaises(ValueError): trial.validate_evaluation(self.packet, answer)


class AggregateTests(unittest.TestCase):
    def card(self, ident):
        return {"id": ident, **{k: "fixture" for k in trial.FIELDS}}

    def test_empty_case_is_na_and_remains_in_coverage(self):
        empty = trial.case_stats([], [])
        full = trial.case_stats([rating("a")], [self.card("a")])
        result = trial.aggregate([full, empty])
        self.assertIsNone(empty["F_plus_U"])
        self.assertEqual((result["fixed_cases"], result["scored_cases"], result["empty_cases"]), (2, 1, 1))
        self.assertEqual(result["F_plus_U"], 4)

    def test_quality_is_case_equal_and_support_is_not_mechanism_truth(self):
        high = trial.case_stats([rating("a"), rating("b")], [self.card("a"), self.card("b")])
        low = trial.case_stats([rating("c", 1)], [self.card("c")])
        result = trial.aggregate([high, low])
        self.assertEqual(result["quality_total"], 9)
        self.assertEqual(result["F_plus_U"], 3)
        self.assertEqual(result["goal_coverage"], 1.5)
        self.assertEqual(result["support_scopes"], {"premise": 3})
        self.assertEqual(result["goal_aligned_outcome_support"], 0)

    def test_statistics_reject_incomplete_parent_coverage(self):
        with self.assertRaises(ValueError): trial.case_stats([], [self.card("a")])

    def test_paired_comparison_excludes_only_explicit_empty_quality(self):
        high = trial.case_stats([rating("a")], [self.card("a")])
        low = trial.case_stats([rating("a", 1)], [self.card("a")])
        empty = trial.case_stats([], [])
        stages = ["evaluation1", "evaluation2"]
        scores = {"T1": {"H": {s: high for s in stages}, "A": {s: low for s in stages}},
                  "T2": {"H": {s: high for s in stages}, "A": {s: empty for s in stages}}}
        result = trial.comparison(scores, "H", "A", stages)
        self.assertEqual(result["paired_case_ids"], ["T1"])
        self.assertEqual(result["empty_right"], ["T2"])
        self.assertEqual(result["F_plus_U_delta"], 2)


class PilotGateTests(unittest.TestCase):
    def primary(self):
        return {"goal_coverage_delta": 0.1, "axis_deltas": {"U": 0.1, "F": 0}, "goal_alignment_delta": 0}

    def changes(self):
        return {s: {"newly_flagged_candidates": 0, "added_flag_categories": {}} for s in ("evaluation1", "evaluation2")}

    def test_gate_requires_both_improvements_and_all_guards(self):
        self.assertTrue(trial.pilot_gate(self.primary(), self.changes(), complete_delivery=True)["promising_on_this_pilot"])
        for field, value in (("goal_coverage_delta", 0), ("goal_coverage_delta", None), ("goal_alignment_delta", -0.1)):
            primary = self.primary(); primary[field] = value
            self.assertFalse(trial.pilot_gate(primary, self.changes(), complete_delivery=True)["promising_on_this_pilot"])
        for axis, value in (("U", 0), ("U", -0.1), ("F", -0.1)):
            primary = self.primary(); primary["axis_deltas"][axis] = value
            self.assertFalse(trial.pilot_gate(primary, self.changes(), complete_delivery=True)["promising_on_this_pilot"])
        self.assertFalse(trial.pilot_gate(self.primary(), self.changes(), complete_delivery=False)["promising_on_this_pilot"])

    def test_either_round_new_major_error_or_category_blocks_gate(self):
        for stage in ("evaluation1", "evaluation2"):
            for field, value in (("newly_flagged_candidates", 1), ("added_flag_categories", {"target_drift": 1})):
                changes = self.changes(); changes[stage][field] = value
                self.assertFalse(trial.pilot_gate(self.primary(), changes, complete_delivery=True)["promising_on_this_pilot"])



class SealedWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base = Path(self.temp.name)
        self.repo, self.source, self.out = (base / k for k in ("repo", "source", "out"))
        self.repo.mkdir(); self.source.mkdir()
        parent, context, question = inputs()
        cases, goals = {}, {}
        for cid, counts in (("T1", {"hypogen": 2, "astra": 1}), ("T2", {"hypogen": 1, "astra": 0})):
            cases[cid] = {"research_question": question, "context": context, "issuer": "Fixture Issuer", "positive": cid == "T1", "arms": {}}
            goals[cid] = fixture_spec(question, context)
            for arm, count in counts.items():
                cards = [{**deepcopy(parent), "id": f"{cid}-{arm}-{i}"} for i in range(count)]
                cases[cid]["arms"][arm] = cards
        for name, data in (("revision-seal.json", {"fixture": True}), ("source-snapshot.json", {"cases": cases})):
            trial.write_once(self.source / name, data)
        self.goals = base / "input-goals.json"
        trial.write_once(self.goals, goals)
        protocol = trial.read(trial.REPO / trial.DOCS / "protocol.json")
        protocol.update(case_ids=["T1", "T2"], batches=[["T1"], ["T2"]], positive_case_ids=["T1"],
                        expected_parents={"hypogen": 3, "astra": 1},
                        expected_parents_by_case={"T1": {"hypogen": 2, "astra": 1}, "T2": {"hypogen": 1, "astra": 0}},
                        expected_revision_count=8, expected_version_count=12, expected_evaluation_assessments=24)
        protocol["source_revision_seal_sha256"] = trial.file_hash(self.source / "revision-seal.json")
        protocol["source_snapshot_sha256"] = trial.file_hash(self.source / "source-snapshot.json")
        protocol["source_goal_specs_sha256"] = trial.file_hash(self.goals)
        trial.write_once(self.repo / trial.DOCS / "protocol.json", protocol)
        (self.repo / trial.DOCS / "review-rubric.md").write_text("Fabricated review instructions only.")
        (self.repo / "sealed-method.txt").write_text("Unchanged method fixture")
        for patcher in (patch.object(trial, "REPO", self.repo), patch.object(trial, "SEALED_FILES", ["sealed-method.txt"]),
                        patch.object(trial.p2, "load_revision_seal", return_value={"fixture": True}),
                        patch.object(trial.subprocess, "check_output", return_value="fixture-base\n")):
            patcher.start(); self.addCleanup(patcher.stop)

    def prepare(self):
        return trial.prepare(self.source, self.goals, self.out)

    def answer_revisions(self):
        seal = trial.load_revision_seal(self.out)
        for request_id in seal["requests"]:
            trial.dispatch(self.out, request_id, "/fixture/reviser")
            packet = trial.read(self.out / "requests" / f"{request_id}.json")
            answer = {"request_sha256": packet["request_sha256"], "limitations": "Fabricated revisions only.",
                      "responses": [{"item_id": item["item_id"], "response": response(item["request"])} for item in packet["items"]]}
            for item, row in zip(packet["items"], answer["responses"]):
                row["response"]["revision"]["patch"]["baseline"] = item["request"]["base_request"]["parent_candidate"]["baseline"]
            trial.write_once(self.out / "responses" / f"{request_id}.json", answer)

    def answer_evaluations(self):
        seal = trial.load_evaluation_seal(self.out)
        for request_id in seal["requests"]:
            trial.dispatch(self.out, request_id, "/fixture/evaluator")
            packet = trial.read(self.out / "requests" / f"{request_id}.json")
            trial.write_once(self.out / "responses" / f"{request_id}.json", evaluation_answer(packet))

    def test_changed_original_parent_or_shared_goals_rejected_before_prepare(self):
        for path in (self.source / "source-snapshot.json", self.goals):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaisesRegex(ValueError, "Prerecorded P2b input changed"):
                    self.prepare()
                path.write_bytes(original)

    def test_goal_spec_wrong_context_rejected_even_when_input_hash_is_updated(self):
        goals = trial.read(self.goals)
        goals["T1"]["research_target"] = "Another target"
        self.goals.write_text(json.dumps(goals))
        pp = self.repo / trial.DOCS / "protocol.json"
        protocol = trial.read(pp); protocol["source_goal_specs_sha256"] = trial.file_hash(self.goals)
        pp.write_text(json.dumps(protocol))
        with self.assertRaisesRegex(ValueError, "does not match"):
            self.prepare()


    def test_all_revision_requests_are_frozen_before_dispatch(self):
        result = self.prepare()
        self.assertEqual(result["revision_requests"], 4)
        self.assertFalse((self.out / "evaluation-seal.json").exists())
        self.assertFalse((self.out / "dispatch").exists())
        with self.assertRaises(FileNotFoundError): trial.freeze_evaluation(self.out)

    def test_method_snapshot_request_and_mapping_tampering_are_detected(self):
        self.prepare()
        paths = [self.repo / "sealed-method.txt", self.out / "source-snapshot.json",
                 self.out / "requests/plain_revision-b1.json", self.out / "private/plain_revision-map.json", self.out / "goal-specs.json"]
        for path in paths:
            with self.subTest(path=path):
                original = path.read_bytes(); path.write_bytes(original + b" ")
                with self.assertRaises(ValueError): trial.load_revision_seal(self.out)
                path.write_bytes(original)

    def test_dispatch_model_mismatch_is_rejected(self):
        self.prepare(); self.answer_revisions()
        path = self.out / "dispatch/plain_revision-b1.json"
        receipt = trial.read(path); receipt["requested_model"] = "unrecorded-model"
        path.write_text(json.dumps(receipt))
        with self.assertRaisesRegex(ValueError, "Dispatch identity"):
            trial.ingest_revisions(self.out)

    def test_partial_revision_answer_does_not_become_original_fallback(self):
        self.prepare(); self.answer_revisions()
        path = self.out / "responses/plain_revision-b1.json"
        answer = trial.read(path); answer["responses"].pop()
        path.write_text(json.dumps(answer))
        with self.assertRaisesRegex(ValueError, "coverage mismatch"):
            trial.ingest_revisions(self.out)
        self.assertFalse((self.out / "accepted/revisions.json").exists())

    def test_evaluation_projection_hides_goal_checks_method_and_pairing(self):
        self.prepare(); self.answer_revisions(); trial.freeze_evaluation(self.out)
        seal = trial.load_evaluation_seal(self.out)
        self.assertEqual(len(seal["requests"]), 4)
        self.assertFalse(any((self.out / "responses").glob("evaluation*.json")))
        for request_id in seal["requests"]:
            packet = trial.read(self.out / "requests" / f"{request_id}.json")
            for case in packet["cases"]:
                self.assertEqual(case["goal_spec"]["requirements"], trial.read(self.goals)["T1"]["requirements"])
                for card in case["candidates"]:
                    self.assertEqual(set(card), set(trial.FIELDS) | {"candidate_id", "target", "horizon", "evidence_ids"})

    def test_full_report_replay_is_byte_identical_and_originals_unchanged(self):
        self.prepare()
        snapshot = (self.out / "source-snapshot.json").read_bytes()
        self.answer_revisions(); trial.freeze_evaluation(self.out); self.answer_evaluations()
        trial.report(self.out)
        paths = [self.out / "summary-public.json", *sorted((self.out / "accepted").glob("*.json"))]
        before = {p: p.read_bytes() for p in paths}
        trial.report(self.out)
        self.assertEqual(before, {p: p.read_bytes() for p in paths})
        self.assertEqual(snapshot, (self.out / "source-snapshot.json").read_bytes())
        result = trial.read(self.out / "summary-public.json")
        self.assertEqual(result["aggregates"]["astra/original"]["evaluation1"]["empty_cases"], 1)
        self.assertEqual(result["comparisons"][0]["paired_n"], 2)
        self.assertEqual(result["comparisons"][0]["F_plus_U_delta"], 0)
        self.assertEqual(result["comparisons"][0]["goal_coverage_delta"], 0)
        self.assertFalse(result["pilot_gate"]["promising_on_this_pilot"])
        self.assertEqual(result["revision_summaries"]["hypogen/plain_revision"]["goal_check_characters"], 0)
        self.assertGreater(result["revision_summaries"]["hypogen/goal_revision"]["goal_check_characters"], 0)
        public = (self.out / "summary-public.json").read_text()
        for raw_text in ("stated-period revenue", "Fabricated fixture gap", "question_quote", "candidate_id", "goal_check\""):
            self.assertNotIn(raw_text, public)
        self.assertEqual(result["revision_summaries"]["hypogen/plain_revision"]["edited_fields"], {"invalidation": 3})

    def test_changed_raw_answer_is_rejected_after_acceptance(self):
        self.prepare(); self.answer_revisions(); trial.freeze_evaluation(self.out)
        path = self.out / "responses/plain_revision-b1.json"
        answer = trial.read(path); answer["limitations"] += " changed after acceptance"
        path.write_text(json.dumps(answer))
        with self.assertRaisesRegex(ValueError, "Refusing to overwrite"):
            trial.ingest_revisions(self.out)

    def test_changed_accepted_revisions_cannot_feed_evaluation(self):
        self.prepare(); self.answer_revisions(); trial.freeze_evaluation(self.out)
        path = self.out / "accepted/revisions.json"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaisesRegex(ValueError, "Evaluation inputs changed"):
            trial.load_evaluation_seal(self.out)


if __name__ == "__main__":
    unittest.main()
