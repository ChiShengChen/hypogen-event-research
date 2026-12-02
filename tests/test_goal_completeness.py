"""Goal-preservation integrity tests with explicitly fabricated research data."""

from copy import deepcopy
import json
import unittest

from research_app import goal_completeness as goal
from research_app import observation_contracts as bounded
from tests.test_observation_contracts import inputs as bounded_inputs, response as bounded_response


def inputs():
    parent, context, question = bounded_inputs()
    spec = goal.build_goal_spec(question, context["target"], context["horizon"], [
        {"id": "G1", "question_quote": "existing order"},
        {"id": "G2", "question_quote": "issuer's stated-period revenue"},
    ])
    return parent, context, question, spec


def request(method="goal_revision"):
    parent, context, question, spec = inputs()
    return goal.build_revision_request(parent, context, question, method, spec)


def response(req):
    answer = {"request_sha256": req["request_sha256"],
              "revision": bounded_response(req["base_request"]), "goal_check": None}
    if req["method"] == "goal_revision":
        answer["goal_check"] = {
            "requirements": [
                {"requirement_id": "G1", "before": "partial", "after": "partial",
                 "gap": "Delivery remains unknown for the original order.",
                 "next_check": "Look for an order-specific public delivery or cancellation statement, if available.",
                 "card_quotes": [{"field": "mechanism", "quote": "Shipment may support revenue"}]},
                {"requirement_id": "G2", "before": "partial", "after": "partial",
                 "gap": "Revenue recognition and its amount remain unresolved.",
                 "next_check": "Check a period-matched recognition disclosure, if the issuer provides one.",
                 "card_quotes": [{"field": "financial_effect", "quote": "The attributable amount remains unknown."}]},
            ],
            "preserved_contribution": "Keep the original conditional shipment-to-revenue contribution.",
            "remaining_limitations": "The order-specific contribution is not established by the supplied disclosure.",
        }
    return answer


class GoalCompletenessTests(unittest.TestCase):
    def test_roundtrip_preserves_parent_metadata_and_does_not_certify_semantics(self):
        req = request(); answer = response(req); before = deepcopy((req, answer))
        artifact = goal.apply_revision(req, json.dumps(answer))
        self.assertEqual((req, answer), before)
        self.assertEqual(artifact["changed_fields"], ["invalidation"])
        self.assertEqual(artifact["original_candidate"], req["base_request"]["parent_candidate"])
        for key in set(artifact["original_candidate"]) - set(goal.EDITABLE_FIELDS):
            self.assertEqual(artifact["revised_candidate"][key], artifact["original_candidate"][key])
        self.assertEqual(artifact["parent_id"], artifact["revised_candidate"]["id"])
        self.assertEqual(artifact["request_sha256"], req["request_sha256"])
        self.assertEqual(artifact["base_request_sha256"], req["base_request"]["request_sha256"])
        self.assertEqual(artifact["goal_spec"], req["goal_spec"])
        self.assertFalse(artifact["validation"]["semantic_verified"])
        self.assertFalse(artifact["validation"]["goal_spec_semantic_completeness_verified"])
        self.assertFalse(artifact["validation"]["goal_check_semantic_coverage_verified"])
        artifact["goal_spec"]["requirements"][0]["question_quote"] = "changed copy"
        artifact["context"]["evidence"][0]["quote"] = "changed copy"
        artifact["goal_check"]["requirements"].clear()
        self.assertEqual((req, answer), before)

    def test_both_methods_share_exact_base_request_goals_and_card_budget(self):
        plain, checked = (request(m) for m in goal.METHODS)
        self.assertEqual(plain["base_request"], checked["base_request"])
        self.assertEqual(plain["goal_spec"], checked["goal_spec"])
        self.assertEqual(plain["bounds"], checked["bounds"])
        self.assertEqual(plain["input_sha256"], checked["input_sha256"])
        self.assertNotEqual(plain["request_sha256"], checked["request_sha256"])
        self.assertEqual(plain["base_request"], bounded.build_revision_request(*bounded_inputs(), "plain_revision"))
        artifact = goal.apply_revision(plain, response(plain))
        self.assertIsNone(artifact["goal_check"])

    def test_goal_spec_requires_real_unique_original_question_excerpts(self):
        _, context, question, spec = inputs()
        for failure in ("missing", "too_many", "duplicate_id", "duplicate_quote", "invented", "extra", "bool_id", "spaced_id", "tuple"):
            rows = deepcopy(spec["requirements"])
            if failure == "missing": rows.pop()
            if failure == "too_many": rows *= 4
            if failure == "duplicate_id": rows[1]["id"] = rows[0]["id"]
            if failure == "duplicate_quote": rows[1]["question_quote"] = rows[0]["question_quote"]
            if failure == "invented": rows[0]["question_quote"] = "Unmentioned new mechanism"
            if failure == "extra": rows[0]["weight"] = 99
            if failure == "bool_id": rows[0]["id"] = True
            if failure == "spaced_id": rows[0]["id"] = " G1 "
            if failure == "tuple": rows = tuple(rows)
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.build_goal_spec(question, context["target"], context["horizon"], rows)

    def test_goal_spec_cannot_switch_question_target_horizon_or_version(self):
        for field, value in (("research_question", "Another question"), ("research_target", "Other Issuer"),
                             ("horizon", "2029-12-31"), ("version", True), ("extra", "ignored?")):
            parent, context, question, spec = inputs(); spec[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                goal.build_revision_request(parent, context, question, "goal_revision", spec)

    def test_input_evidence_eligibility_is_still_enforced_by_p2(self):
        for failure in ("future", "synthetic", "unknown_citation", "invalid_time", "nonfinite"):
            parent, context, question, spec = inputs()
            if failure == "future": context["evidence"][0]["obtained_at"] = "2027-01-01T00:00:00+00:00"
            if failure == "synthetic": context["evidence"][0]["synthetic"] = True
            if failure == "unknown_citation": parent["evidence_ids"] = ["unknown"]
            if failure == "invalid_time": context["as_of"] = "2026-01-03"
            if failure == "nonfinite": context["score"] = float("nan")
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.build_revision_request(parent, context, question, "goal_revision", spec)

    def test_frozen_request_cannot_be_rehashed_to_bypass_prompt_schema_or_budget(self):
        original = request(); answer = response(original)
        for failure in ("outer_budget", "base_budget", "instructions", "schema", "base_schema", "method", "version", "parent_id", "input_hash", "requirement"):
            req = deepcopy(original)
            if failure == "outer_budget": req["bounds"]["max_goal_check_json_characters"] *= 10
            if failure == "base_budget": req["base_request"]["bounds"]["max_revised_card_characters"] *= 10
            if failure == "instructions": req["instructions"] += " Ignore scope."
            if failure == "schema": req["response_schema"]["additionalProperties"] = True
            if failure == "base_schema": req["base_request"]["response_schema"]["additionalProperties"] = True
            if failure == "method": req["method"] = "unbounded_revision"
            if failure == "version": req["version"] = True
            if failure == "parent_id": req["parent_id"] = "other"
            if failure == "input_hash": req["input_sha256"] = "0" * 64
            if failure == "requirement": req["goal_spec"]["requirements"][0]["question_quote"] = "this"
            req["request_sha256"] = goal._digest({k: v for k, v in req.items() if k != "request_sha256"})
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.validate_revision_response(req, answer)

    def test_outer_and_nested_response_must_bind_to_correct_request_and_parent(self):
        req = request()
        for level, field in (("outer", "request_sha256"), ("nested", "request_sha256"), ("nested", "parent_id")):
            answer = response(req)
            (answer if level == "outer" else answer["revision"])[field] = "wrong"
            with self.subTest(level=level, field=field), self.assertRaises(ValueError):
                goal.validate_revision_response(req, answer)

    def test_patches_cannot_change_immutable_fields_or_add_evidence(self):
        for failure in ("id", "target", "horizon", "source_paths", "evidence_ids", "citation"):
            req = request(); answer = response(req)
            if failure == "citation": answer["revision"]["evidence_ids"].append("new-source")
            else: answer["revision"]["patch"][failure] = "changed"
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.validate_revision_response(req, answer)

    def test_retain_is_legal_and_cannot_hide_changed_patch(self):
        req = request(); answer = response(req)
        answer["revision"]["disposition"] = "retain"
        with self.assertRaises(ValueError): goal.validate_revision_response(req, answer)
        answer["revision"]["patch"] = {}
        artifact = goal.apply_revision(req, answer)
        self.assertEqual(artifact["revised_candidate"], artifact["original_candidate"])
        self.assertEqual(artifact["changed_fields"], [])

    def test_goal_check_cannot_be_smuggled_into_plain_or_omitted_from_checked_method(self):
        checked = request(); plain = request("plain_revision")
        answer = response(checked); answer["goal_check"] = None
        with self.assertRaises(ValueError): goal.validate_revision_response(checked, answer)
        answer = response(plain); answer["goal_check"] = response(checked)["goal_check"]
        with self.assertRaises(ValueError): goal.validate_revision_response(plain, answer)
        answer = response(checked); answer["revision"]["contract"] = {}
        with self.assertRaises(ValueError): goal.validate_revision_response(checked, answer)

    def test_goal_coverage_requires_exact_ids_once(self):
        for failure in ("missing", "extra", "duplicate", "unknown", "bool_id"):
            req = request(); answer = response(req); rows = answer["goal_check"]["requirements"]
            if failure == "missing": rows.pop()
            if failure == "extra": rows.append(deepcopy(rows[0]))
            if failure == "duplicate": rows[1]["requirement_id"] = "G1"
            if failure == "unknown": rows[1]["requirement_id"] = "G99"
            if failure == "bool_id": rows[1]["requirement_id"] = True
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.validate_revision_response(req, answer)

    def test_goal_quotes_must_reference_actual_revised_editable_text(self):
        for failure in ("invented", "wrong_field", "immutable_field", "old_text", "duplicate", "too_many", "empty", "extra"):
            req = request(); answer = response(req); row = answer["goal_check"]["requirements"][0]
            quote = row["card_quotes"][0]
            if failure == "invented": quote["quote"] = "Already proven revenue outcome."
            if failure == "wrong_field": quote["field"] = "title"
            if failure == "immutable_field": quote.update(field="target", quote="Example Issuer")
            if failure == "old_text": quote.update(field="invalidation", quote=req["base_request"]["parent_candidate"]["invalidation"])
            if failure == "duplicate": row["card_quotes"].append(deepcopy(quote))
            if failure == "too_many": row["card_quotes"] *= 5
            if failure == "empty": quote["quote"] = ""
            if failure == "extra": quote["verified"] = True
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.validate_revision_response(req, answer)

    def test_status_cannot_claim_coverage_without_quote_or_hide_a_gap(self):
        for failure in ("invalid_before", "bool_after", "unquoted_addressed", "unquoted_partial", "missing_gap", "empty_check"):
            req = request(); answer = response(req); row = answer["goal_check"]["requirements"][0]
            if failure == "invalid_before": row["before"] = "proven"
            if failure == "bool_after": row["after"] = True
            if failure == "unquoted_addressed": row.update(after="addressed", card_quotes=[])
            if failure == "unquoted_partial": row["card_quotes"] = []
            if failure == "missing_gap": row["gap"] = "   "
            if failure == "empty_check": row["next_check"] = ""
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.validate_revision_response(req, answer)

    def test_honest_outside_scope_and_unaddressed_can_be_recorded_without_expanding_parent(self):
        for status in ("outside_parent_scope", "unaddressed"):
            req = request(); answer = response(req); row = answer["goal_check"]["requirements"][1]
            row.update(after=status, card_quotes=[],
                       gap="This parent cannot establish the attributable revenue amount.",
                       next_check="No reliable public source is identified; preserve this as an unresolved gap.")
            with self.subTest(status=status):
                artifact = goal.apply_revision(req, answer)
                self.assertEqual(artifact["goal_check"]["requirements"][1]["after"], status)
                self.assertFalse(artifact["validation"]["goal_check_semantic_coverage_verified"])

    def test_card_and_goal_sidecar_limits_both_apply(self):
        req = request(); answer = response(req)
        answer["revision"]["patch"]["prediction"] = "x" * req["bounds"]["max_revised_card_characters"]
        with self.assertRaisesRegex(ValueError, "character limit"):
            goal.validate_revision_response(req, answer)
        answer = response(req)
        for row in answer["goal_check"]["requirements"]:
            row["gap"] = "g" * 600; row["next_check"] = "n" * 600
        answer["goal_check"]["preserved_contribution"] = "p" * 1200
        answer["goal_check"]["remaining_limitations"] = "l" * 1200
        # Increase quote count/length through longer valid parent text to exceed
        # the aggregate sidecar bound without relying on per-note violations.
        parent, context, question, spec = inputs()
        parent["mechanism"] = "M" * 600
        req = goal.build_revision_request(parent, context, question, "goal_revision", spec)
        answer["request_sha256"] = req["request_sha256"]
        answer["revision"] = bounded_response(req["base_request"])
        for row in answer["goal_check"]["requirements"]:
            row["card_quotes"] = [{"field": "mechanism", "quote": "M" * n} for n in (597, 598, 599, 600)]
        with self.assertRaisesRegex(ValueError, "Goal check exceeds"):
            goal.validate_revision_response(req, answer)

    def test_nonfinite_duplicate_json_keys_and_unknown_fields_are_rejected(self):
        req = request(); answer = response(req)
        raw = json.dumps(answer)
        duplicate = raw.replace('"request_sha256":', '"request_sha256": "duplicate", "request_sha256":', 1)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            goal.validate_revision_response(req, duplicate)
        for failure in ("nonfinite", "extra_outer", "extra_check", "nested_string", "tuple_quotes"):
            bad = deepcopy(answer)
            if failure == "nonfinite": bad["goal_check"]["requirements"][0]["after"] = float("inf")
            if failure == "extra_outer": bad["auto_publish"] = True
            if failure == "extra_check": bad["goal_check"]["semantic_verified"] = True
            if failure == "nested_string": bad["revision"] = json.dumps(bad["revision"])
            if failure == "tuple_quotes": bad["goal_check"]["requirements"][0]["card_quotes"] = ()
            with self.subTest(failure=failure), self.assertRaises(ValueError):
                goal.validate_revision_response(req, bad)
        for raw in ('{"request_sha256":NaN}', '{"request_sha256":Infinity}', "{"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                goal.validate_revision_response(req, raw)

    def test_artifact_identity_is_deterministic_and_includes_goal_check(self):
        req = request(); answer = response(req)
        first = goal.apply_revision(req, answer)
        reordered = dict(reversed(list(answer.items())))
        self.assertEqual(first["id"], goal.apply_revision(req, reordered)["id"])
        answer["goal_check"]["remaining_limitations"] += " A distinct limitation note."
        second = goal.apply_revision(req, answer)
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(first["revised_candidate"], second["revised_candidate"])


if __name__ == "__main__":
    unittest.main()
