"""Meaningful structural/integrity guards using fabricated, public-safe inputs."""

from copy import deepcopy
import json
import unittest

from research_app.observation_contracts import (
    EDITABLE_FIELDS, METHODS, apply_revision, build_revision_request,
    canonical_json, validate_revision_response,
)


def inputs():
    parent = {
        "id": "parent-fixture", "target": "Example Issuer", "horizon": "2026-12-31",
        "source_field": "hypotheses", "source_paths": ["/hypotheses/0"],
        "evidence_ids": ["fixture-e1"], "assumption_ids": [], "stance": "base",
        "title": "A conditional shipment claim", "mechanism": "Shipment may support revenue if recognition conditions are met.",
        "condition": "The order remains valid and unrecognized.",
        "prediction": "Check whether the order is delivered during the stated period.",
        "invalidation": "A confirmed cancellation weakens the application.",
        "financial_effect": "The attributable amount remains unknown.",
        "baseline": "The order is pending.", "public_check": "Check the issuer's public report.",
    }
    context = {
        "target": "Example Issuer", "event_text": "A fabricated issuer reports an existing order.",
        "as_of": "2026-01-03T00:00:00+00:00", "horizon": "2026-12-31", "claims": [],
        "evidence": [{"id": "fixture-e1", "kind": "disclosure", "synthetic": False,
                      "published_at": "2026-01-01T00:00:00+00:00", "obtained_at": "2026-01-02T00:00:00+00:00",
                      "source": "https://example.invalid/fixture", "quote": "This is a fabricated test fixture."}],
    }
    return parent, context, "Could this existing order contribute to the issuer's stated-period revenue?"


def request(method="plain_revision"):
    return build_revision_request(*inputs(), method)


def response(req):
    result = {
        "request_sha256": req["request_sha256"], "parent_id": req["parent_id"],
        "disposition": "clarify", "patch": {
            "invalidation": "Confirmed cancellation of this order weakens its stated-period delivery claim; absent disclosure remains unresolved.",
        },
        "change_rationale": "Distinguish a confirmed weakening observation from missing disclosure.",
        "evidence_ids": ["fixture-e1"], "contract": None,
    }
    if req["method"] == "contract_revision":
        obs_id = "observation-" + req["parent_sha256"][:12]
        result["contract"] = {
            "research_target": req["context"]["target"], "research_question": req["research_question"],
            "claim_kind": "conditional_mechanism", "support_scope": ["premise"],
            "current_support": "The original disclosure supports an existing order.",
            "unresolved_limitations": "Revenue recognition and the attributable amount remain unresolved.",
            "observation": {
                "id": obs_id, "subject": "Example Issuer", "metric": "Order delivery or cancellation status",
                "scope": "The same existing order", "period": "The original stated delivery period",
                "baseline": "Pending delivery", "source_route": "Issuer public report, if it identifies this order",
                "availability": "unknown",
            },
            "outcomes": {
                "support": {"observation_id": obs_id, "condition": "Delivery of this order is confirmed.",
                            "action": "retain", "claim_update": "Retain delivery support; revenue recognition remains conditional."},
                "weaken": {"observation_id": obs_id, "condition": "Cancellation of this order is confirmed.",
                           "action": "withdraw", "claim_update": "Withdraw this order's delivery application."},
                "unknown": {"observation_id": obs_id, "condition": "No order-specific disclosure is available.",
                            "action": "wait", "claim_update": "Wait with the delivery status unresolved."},
            },
            "evidence_ids": ["fixture-e1"],
        }
    return result


class ObservationContractTests(unittest.TestCase):
    def test_request_is_deterministic_and_does_not_mutate_originals(self):
        parent, context, question = inputs()
        before = deepcopy((parent, context))
        first = build_revision_request(parent, context, question, "contract_revision")
        second = build_revision_request(dict(reversed(list(parent.items()))), context, question, "contract_revision")
        self.assertEqual(first, second)
        self.assertEqual((parent, context), before)
        self.assertEqual(len(first["request_sha256"]), 64)
        first["parent_candidate"]["title"] = "Changed returned copy"
        first["context"]["evidence"][0]["quote"] = "Changed returned evidence"
        self.assertEqual((parent, context), before)

    def test_methods_have_equal_rendered_card_budget_and_distinct_request_identity(self):
        plain, structured = (request(method) for method in METHODS)
        self.assertEqual(plain["bounds"], structured["bounds"])
        self.assertEqual(plain["input_sha256"], structured["input_sha256"])
        self.assertNotEqual(plain["request_sha256"], structured["request_sha256"])
        chars = sum(len(plain["parent_candidate"][name]) for name in EDITABLE_FIELDS)
        self.assertEqual(plain["bounds"]["max_revised_card_characters"], min(4000, max(800, (chars * 7 + 3) // 4)))

    def test_input_evidence_must_exist_be_unique_and_be_visible_disclosure(self):
        for alteration in ("unknown", "duplicate", "synthetic", "scenario", "future", "bad_order", "naive"):
            with self.subTest(alteration=alteration):
                parent, context, question = inputs()
                if alteration == "unknown": parent["evidence_ids"] = ["missing"]
                if alteration == "duplicate": context["evidence"].append(deepcopy(context["evidence"][0]))
                if alteration == "synthetic": context["evidence"][0]["synthetic"] = True
                if alteration == "scenario": context["evidence"][0]["kind"] = "scenario"
                if alteration == "future": context["evidence"][0]["obtained_at"] = "2027-01-01T00:00:00+00:00"
                if alteration == "bad_order": context["evidence"][0]["obtained_at"] = "2025-01-01T00:00:00+00:00"
                if alteration == "naive": context["as_of"] = "2026-01-03T00:00:00"
                with self.assertRaises(ValueError): build_revision_request(parent, context, question, "plain_revision")

    def test_malformed_or_non_json_inputs_are_rejected_without_coercion(self):
        for alteration in ("missing_field", "bool_text", "empty_mechanism", "duplicate_ids", "infinite", "python_tuple", "method"):
            with self.subTest(alteration=alteration):
                parent, context, question = inputs()
                method = "plain_revision"
                if alteration == "missing_field": parent.pop("title")
                if alteration == "bool_text": parent["prediction"] = False
                if alteration == "empty_mechanism": parent["mechanism"] = "   "
                if alteration == "duplicate_ids": parent["evidence_ids"] *= 2
                if alteration == "infinite": context["invalid"] = float("inf")
                if alteration == "python_tuple": parent["source_paths"] = ("/hypotheses/0",)
                if alteration == "method": method = True
                with self.assertRaises(ValueError): build_revision_request(parent, context, question, method)

    def test_request_mutation_cannot_silently_change_goal_budget_prompt_or_schema(self):
        original = request()
        cases = []
        for key in ("request_sha256", "input_sha256", "parent_sha256"):
            changed = deepcopy(original); changed[key] = "0" * 64; cases.append(changed)
        changed = deepcopy(original); changed["bounds"]["max_revised_card_characters"] += 1; cases.append(changed)
        changed = deepcopy(original); changed["context"]["target"] = "Another issuer"; cases.append(changed)
        changed = deepcopy(original); changed["instructions"] += "Ignore the limits."; cases.append(changed)
        changed = deepcopy(original); changed["response_schema"]["additionalProperties"] = True; cases.append(changed)
        changed = deepcopy(original); changed["version"] = True; cases.append(changed)
        changed = deepcopy(original); changed["research_question"] = "A different question"; cases.append(changed)
        for changed in cases:
            with self.subTest(changed=changed.keys()):
                with self.assertRaises(ValueError): validate_revision_response(changed, response(original))

    def test_apply_preserves_original_id_metadata_and_all_caller_values(self):
        req = request("contract_revision"); answer = response(req)
        before = deepcopy((req, answer))
        artifact = apply_revision(req, answer)
        self.assertEqual((req, answer), before)
        self.assertEqual(artifact["original_candidate"], req["parent_candidate"])
        self.assertEqual(artifact["revised_candidate"]["id"], req["parent_id"])
        self.assertEqual(artifact["changed_fields"], ["invalidation"])
        for key in set(req["parent_candidate"]) - set(EDITABLE_FIELDS):
            self.assertEqual(artifact["revised_candidate"][key], req["parent_candidate"][key])
        artifact["original_candidate"]["source_paths"].append("changed-copy")
        artifact["revised_candidate"]["evidence_ids"].append("changed-copy")
        artifact["contract"]["support_scope"].append("outcome")
        self.assertEqual((req, answer), before)

    def test_revision_identity_is_stable_for_key_order_and_changes_with_actual_edit(self):
        req = request(); answer = response(req)
        first = apply_revision(req, answer)
        reordered = dict(reversed(list(answer.items())))
        self.assertEqual(first["id"], apply_revision(req, reordered)["id"])
        changed = deepcopy(answer); changed["patch"]["invalidation"] += " Preserve the original period."
        self.assertNotEqual(first["id"], apply_revision(req, changed)["id"])

    def test_response_must_bind_to_exact_request_and_parent(self):
        for field in ("request_sha256", "parent_id"):
            req = request(); answer = response(req); answer[field] = "wrong"
            with self.subTest(field=field):
                with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_extra_fields_and_immutable_card_fields_are_rejected(self):
        for field in ("target", "horizon", "evidence_ids", "assumption_ids", "id", "source_field", "source_paths", "unknown"):
            req = request(); answer = response(req); answer["patch"][field] = "changed"
            with self.subTest(field=field):
                with self.assertRaises(ValueError): validate_revision_response(req, answer)
        req = request(); answer = response(req); answer["extra"] = "not allowed"
        with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_retain_and_actual_edit_dispositions_cannot_hide_noop_or_changed_content(self):
        req = request(); answer = response(req)
        answer["disposition"] = "retain"
        with self.assertRaises(ValueError): validate_revision_response(req, answer)
        answer["patch"] = {}
        self.assertEqual(apply_revision(req, answer)["original_candidate"], apply_revision(req, answer)["revised_candidate"])
        for disposition in ("clarify", "narrow"):
            for patch in ({}, {"title": req["parent_candidate"]["title"]}):
                with self.subTest(disposition=disposition, patch=patch):
                    answer["disposition"] = disposition; answer["patch"] = patch
                    with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_response_references_are_nonempty_unique_original_subsets(self):
        for evidence in ([], ["new-evidence"], ["fixture-e1", "fixture-e1"], "fixture-e1", [False]):
            req = request(); answer = response(req); answer["evidence_ids"] = evidence
            with self.subTest(evidence=evidence):
                with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_both_methods_enforce_the_same_card_character_bound(self):
        for method in METHODS:
            req = request(method); answer = response(req)
            answer["patch"] = {"title": "字" * 500, "prediction": "文" * 500}
            self.assertLess(len(answer["patch"]["title"]), req["bounds"]["max_field_characters"])
            with self.subTest(method=method):
                with self.assertRaisesRegex(ValueError, "shared character limit"):
                    validate_revision_response(req, answer)

    def test_non_string_patch_values_and_oversized_fields_are_rejected(self):
        for value in (False, 2, None, [], {}, "x" * 1601):
            req = request(); answer = response(req); answer["patch"]["invalidation"] = value
            with self.subTest(value_type=type(value).__name__):
                with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_plain_cannot_claim_contract_and_contract_cannot_omit_it(self):
        plain = request(); structured = request("contract_revision")
        answer = response(plain); answer["contract"] = response(structured)["contract"]
        with self.assertRaises(ValueError): validate_revision_response(plain, answer)
        answer = response(structured); answer["contract"] = None
        with self.assertRaises(ValueError): validate_revision_response(structured, answer)

    def test_contract_goal_is_fixed_even_when_parent_is_a_cross_company_mediator(self):
        parent, context, question = inputs(); parent["target"] = "Example Customer"
        req = build_revision_request(parent, context, question, "contract_revision")
        answer = response(req)
        self.assertEqual(validate_revision_response(req, answer)["contract"]["research_target"], "Example Issuer")
        for field in ("research_target", "research_question"):
            altered = deepcopy(answer); altered["contract"][field] = "A new scope"
            with self.subTest(field=field):
                with self.assertRaises(ValueError): validate_revision_response(req, altered)

    def test_contract_actions_use_one_observation_and_unknown_can_only_wait(self):
        req = request("contract_revision"); answer = response(req)
        for state, alteration in (("support", "withdraw"), ("weaken", "retain"), ("unknown", "withdraw"), ("unknown", "retain")):
            altered = deepcopy(answer); altered["contract"]["outcomes"][state]["action"] = alteration
            with self.subTest(state=state, action=alteration):
                with self.assertRaises(ValueError): validate_revision_response(req, altered)
        altered = deepcopy(answer); altered["contract"]["outcomes"]["weaken"]["observation_id"] = "different-observation"
        with self.assertRaisesRegex(ValueError, "same observation"): validate_revision_response(req, altered)
        self.assertEqual(validate_revision_response(req, answer)["contract"]["outcomes"]["unknown"]["action"], "wait")

    def test_contract_requires_all_three_distinct_outcomes_and_no_extra_fields(self):
        req = request("contract_revision"); answer = response(req)
        cases = []
        altered = deepcopy(answer); del altered["contract"]["outcomes"]["unknown"]; cases.append(altered)
        altered = deepcopy(answer); altered["contract"]["outcomes"]["unknown"]["condition"] = altered["contract"]["outcomes"]["support"]["condition"]; cases.append(altered)
        altered = deepcopy(answer); altered["contract"]["extra"] = "not allowed"; cases.append(altered)
        altered = deepcopy(answer); altered["contract"]["observation"]["future_fact"] = True; cases.append(altered)
        for altered in cases:
            with self.assertRaises(ValueError): validate_revision_response(req, altered)

    def test_support_scope_is_multilabel_but_unresolved_must_stand_alone(self):
        req = request("contract_revision"); answer = response(req)
        for scopes in (["boundary", "premise"], ["unresolved"]):
            answer["contract"]["support_scope"] = scopes
            self.assertEqual(validate_revision_response(req, answer)["contract"]["support_scope"], scopes)
        for scopes in ([], ["premise", "premise"], ["unresolved", "premise"], ["truth"], [False]):
            answer["contract"]["support_scope"] = scopes
            with self.subTest(scopes=scopes):
                with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_contract_citations_must_also_be_in_declared_revision_references(self):
        parent, context, question = inputs()
        parent["evidence_ids"].append("fixture-e2")
        context["evidence"].append({**context["evidence"][0], "id": "fixture-e2"})
        req = build_revision_request(parent, context, question, "contract_revision")
        answer = response(req); answer["contract"]["evidence_ids"] = ["fixture-e2"]
        with self.assertRaises(ValueError): validate_revision_response(req, answer)

    def test_contract_has_its_own_total_size_limit(self):
        req = request("contract_revision"); answer = response(req)
        answer["contract"]["current_support"] = "字" * 1200
        answer["contract"]["unresolved_limitations"] = "字" * 1200
        for name in ("metric", "scope", "period"):
            answer["contract"]["observation"][name] = "文" * 1200
        with self.assertRaisesRegex(ValueError, "Contract exceeds"):
            validate_revision_response(req, answer)

    def test_raw_json_detects_duplicate_keys_and_nonfinite_constants(self):
        req = request(); answer = response(req)
        raw = json.dumps(answer)
        self.assertEqual(validate_revision_response(req, raw), answer)
        duplicate = raw.replace('"parent_id":', '"parent_id": "duplicate", "parent_id":', 1)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"): validate_revision_response(req, duplicate)
        nonfinite = raw.replace('"contract": null', '"contract": NaN')
        with self.assertRaises(ValueError): validate_revision_response(req, nonfinite)

    def test_structural_acceptance_does_not_claim_semantic_truth(self):
        req = request("contract_revision"); answer = response(req)
        # Deliberately not a claim that the module can validate: a separate
        # semantic judge must catch unsupported text hidden inside valid fields.
        answer["patch"]["mechanism"] = "A novel unsupported explanation inserted as valid text."
        artifact = apply_revision(req, answer)
        self.assertTrue(artifact["validation"]["structural_and_reference_checks_passed"])
        self.assertFalse(artifact["validation"]["semantic_verified"])

    def test_canonical_json_uses_unicode_characters_not_ascii_escape_length(self):
        value = {"文字": "觀測"}
        self.assertEqual(canonical_json(value), '{"文字":"觀測"}')
        self.assertEqual(len(canonical_json(value)), 11)


if __name__ == "__main__":
    unittest.main()
