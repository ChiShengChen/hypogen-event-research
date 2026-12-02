"""Behavioral guards for experimental selection, not semantic truth tests."""

from copy import deepcopy
import json
import unittest

from benchmarks.hypothesis_selector import AXES, POLICIES, select_candidates


def candidates(*ids):
    return [{"id": ident, "literal": {"mechanism": f"Unchanged text for {ident}"}} for ident in ids]


def assessment(ident, family="g1", scores=(2, 2, 2, 2, 2, 2), **changes):
    return {
        "candidate_id": ident, "scores": dict(scores) if isinstance(scores, dict) else dict(zip(AXES, scores)),
        "goal_aligned": True, "actionable_next_step": True,
        "mechanism_family": family, "major_error_flags": [], **changes,
    }


class HypothesisSelectorTests(unittest.TestCase):
    def test_source_order_reproduces_baseline_and_reports_gate_violations(self):
        pool = candidates("a", "b", "c", "d")
        labels = [
            assessment("a", scores=(2, 2, 2, 2, 0, 2)),
            assessment("b", goal_aligned=False), assessment("c"), assessment("d", "g2"),
        ]
        result = select_candidates(pool, labels, "source_order")
        self.assertEqual(result["selected_ids"], ["a", "b", "c"])
        self.assertEqual(result["selected_gate_violations"], ["a", "b"])
        self.assertEqual(result["eligible_ids"], ["c", "d"])
        self.assertAlmostEqual(result["objective"], 0.85)

    def test_low_falsifiability_cannot_be_compensated_by_other_high_scores(self):
        pool = candidates("bad", "usable")
        labels = [
            assessment("bad", scores=(2, 2, 2, 2, 0, 2)),
            assessment("usable", "g2", scores=(1, 1, 1, 1, 1, 1)),
        ]
        for policy in POLICIES - {"source_order"}:
            with self.subTest(policy=policy):
                result = select_candidates(pool, labels, policy)
                self.assertEqual(result["selected_ids"], ["usable"])
                self.assertEqual(result["rejections"], [
                    {"candidate_id": "bad", "reasons": ["score_below_minimum:F"]},
                ])

    def test_each_gate_condition_is_required_and_reasons_are_preserved(self):
        pool = candidates("off_goal", "no_action", "error", "low_u", "valid")
        labels = [
            assessment("off_goal", goal_aligned=False),
            assessment("no_action", actionable_next_step=False),
            assessment("error", major_error_flags=["unsupported_causation"]),
            assessment("low_u", scores=(2, 2, 2, 2, 2, 0)),
            assessment("valid"),
        ]
        result = select_candidates(pool, labels, "gate_source_order")
        self.assertEqual(result["selected_ids"], ["valid"])
        self.assertEqual([row["reasons"] for row in result["rejections"]], [
            ["goal_not_aligned"], ["no_actionable_next_step"], ["major_error_flags"],
            ["score_below_minimum:U"],
        ])

    def test_quality_sort_and_gate_source_order_have_distinct_behavior(self):
        pool = candidates("a", "b", "c", "d")
        labels = [
            assessment("a", scores=(1, 1, 1, 1, 1, 1)),
            assessment("b", scores=(2, 2, 2, 2, 2, 1)),
            assessment("c"), assessment("d", scores=(2, 2, 2, 2, 2, 1)),
        ]
        self.assertEqual(select_candidates(pool, labels, "gate_source_order")["selected_ids"], ["a", "b", "c"])
        self.assertEqual(select_candidates(pool, labels, "quality_top3")["selected_ids"], ["c", "b", "d"])

    def test_diversity_has_known_exact_optimum_and_does_not_double_count_family(self):
        pool = candidates("a", "duplicate", "different", "third")
        labels = [
            assessment("a", "g1"),
            assessment("duplicate", "g1", scores=(2, 2, 2, 2, 2, 1)),
            assessment("different", "g2", scores=(2, 2, 2, 2, 1, 1)),
            assessment("third", "g3", scores=(2, 2, 2, 1, 1, 1)),
        ]
        result = select_candidates(pool, labels, "diverse_quality")
        self.assertEqual(result["selected_ids"], ["a", "different", "third"])
        self.assertAlmostEqual(result["objective_components"]["mechanism_utility"], 31 / 12)
        self.assertAlmostEqual(result["objective_components"]["card_cost"], 0.15)
        self.assertAlmostEqual(result["objective"], 31 / 12 - 0.15)
        self.assertEqual(select_candidates(pool, labels, "quality_top3")["selected_ids"], ["a", "duplicate", "different"])

    def test_zero_penalty_tie_prefers_fewer_cards_and_then_source_index(self):
        pool = candidates("first", "second", "other")
        labels = [assessment("first"), assessment("second"), assessment("other", "g2")]
        result = select_candidates(pool, labels, "diverse_quality", card_penalty=0)
        self.assertEqual(result["selected_ids"], ["first", "other"])
        self.assertEqual(result["objective"], 2)
        self.assertEqual(select_candidates(pool, labels, "diverse_quality", max_selected=1, card_penalty=0)["selected_ids"], ["first"])

    def test_penalty_can_make_empty_set_optimal_including_exact_tie(self):
        pool, labels = candidates("a"), [assessment("a")]
        for penalty in (1, 1.5):
            with self.subTest(penalty=penalty):
                result = select_candidates(pool, labels, "diverse_quality", card_penalty=penalty)
                self.assertEqual(result["selected_ids"], [])
                self.assertEqual(result["objective"], 0)

    def test_no_eligible_candidates_empty_pool_and_zero_capacity_are_valid(self):
        for policy in POLICIES - {"source_order"}:
            with self.subTest(policy=policy):
                result = select_candidates(candidates("a"), [assessment("a", goal_aligned=False)], policy)
                self.assertEqual(result["selected_ids"], [])
                self.assertEqual(result["objective"], 0)
        for policy in POLICIES:
            self.assertEqual(select_candidates([], [], policy)["selected_ids"], [])
            self.assertEqual(select_candidates(candidates("a"), [assessment("a")], policy, max_selected=0)["selected_ids"], [])

    def test_assessment_coverage_is_required_even_for_source_order(self):
        pool = candidates("a", "b")
        bad_labels = [
            [assessment("a")],
            [assessment("a"), assessment("b"), assessment("unknown")],
            [assessment("a"), assessment("a"), assessment("b")],
        ]
        for labels in bad_labels:
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                select_candidates(pool, labels, "source_order")
        with self.assertRaisesRegex(ValueError, "duplicate candidate"):
            select_candidates(candidates("a", "a"), [assessment("a")], "source_order")

    def test_mapping_labels_are_supported_but_mismatched_identity_is_an_error(self):
        row = assessment("a")
        without_id = {key: value for key, value in row.items() if key != "candidate_id"}
        for labels in ({"a": row}, {"a": without_id}):
            self.assertEqual(select_candidates(candidates("a"), labels, "quality_top3")["selected_ids"], ["a"])
        with self.assertRaisesRegex(ValueError, "mapping key"):
            select_candidates(candidates("a"), {"a": assessment("wrong")}, "source_order")

    def test_invalid_scores_families_and_boolean_fields_are_rejected(self):
        invalid_rows = []
        for value in (True, False, -1, 3, 1.0, float("nan"), float("inf"), "2", None):
            row = assessment("a")
            row["scores"]["F"] = value
            invalid_rows.append(row)
        for changes in (
            {"scores": {"E": 2}}, {"scores": dict(zip(AXES, [2] * 6)) | {"extra": 2}},
            {"goal_aligned": 1}, {"actionable_next_step": "yes"},
            {"mechanism_family": " "}, {"mechanism_family": None},
            {"major_error_flags": "error"}, {"major_error_flags": [""]},
            {"major_error_flags": [False]},
        ):
            invalid_rows.append(assessment("a", **changes))
        for row in invalid_rows:
            with self.subTest(row=row), self.assertRaises(ValueError):
                select_candidates(candidates("a"), [row], "source_order")

    def test_invalid_parameters_and_input_containers_are_rejected(self):
        pool, labels = candidates("a"), [assessment("a")]
        for limit in (True, False, -1, 1.0, float("nan"), float("inf"), "3", None):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                select_candidates(pool, labels, "source_order", max_selected=limit)
        for penalty in (True, False, -0.1, float("nan"), float("inf"), float("-inf"), "0.05", None):
            with self.subTest(penalty=penalty), self.assertRaises(ValueError):
                select_candidates(pool, labels, "source_order", card_penalty=penalty)
        for policy in ("unknown", None, [], 1):
            with self.subTest(policy=policy), self.assertRaises(ValueError):
                select_candidates(pool, labels, policy)
        for bad_pool in (None, "a", {"id": "a"}, [None], [{"id": " "}]):
            with self.subTest(pool=bad_pool), self.assertRaises(ValueError):
                select_candidates(bad_pool, labels, "source_order")
        for bad_labels in (None, "a", [None], [{}], {"a": None}):
            with self.subTest(labels=bad_labels), self.assertRaises(ValueError):
                select_candidates(pool, bad_labels, "source_order")

    def test_extreme_finite_penalty_cannot_emit_nonfinite_json(self):
        pool = candidates("a", "b", "c")
        labels = [assessment(ident, ident) for ident in ("a", "b", "c")]
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            select_candidates(pool, labels, "source_order", card_penalty=1e308)
        self.assertEqual(select_candidates(pool, labels, "diverse_quality", card_penalty=1e308)["selected_ids"], [])

    def test_every_policy_is_deterministic_nonmutating_and_json_serializable(self):
        pool = candidates("a", "b", "c")
        labels = [assessment("a"), assessment("b", "g2"), assessment("c", "g1")]
        original_pool, original_labels = deepcopy(pool), deepcopy(labels)
        for policy in POLICIES:
            with self.subTest(policy=policy):
                result = select_candidates(pool, labels, policy)
                self.assertEqual(result, select_candidates(pool, labels, policy))
                self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
                self.assertEqual(pool, original_pool)
                self.assertEqual(labels, original_labels)


if __name__ == "__main__":
    unittest.main()
