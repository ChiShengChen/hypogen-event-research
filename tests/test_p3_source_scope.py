import unittest
from benchmarks import p3_source_scope as p


class SourceScopeTest(unittest.TestCase):
    def setUp(self):
        self.ev = dict(id="e1", source="https://example.com/filing", quote="Approved, not closed.",
                       synthetic=False, available_at="2025-01-01T23:59:59+00:00")
        self.rec = dict(url=self.ev["source"], locator="paragraph 1", excerpt_sha256=p.digest(self.ev["quote"]),
                        published_at_proxy=self.ev["available_at"], obtained_at="2026-01-01T00:00:00+00:00",
                        availability_basis="publication_day_proxy", document_sha256=None)
        self.now = "2025-01-02T00:00:00+00:00"
        self.before = dict(evidence=[], as_of=self.now)
        self.after = dict(evidence=[self.ev], as_of=self.now)
        self.result = dict(status="new_evidence", new_evidence_ids=["e1"])
        self.packet = p.review_packet("case", "h", "Acquisition closed", dict(status="supported", evidence_ids=["e1"],
                                      reason="Approval establishes closing"), {"e1": self.rec})
        self.mechanical = dict(correct_resolution_at_2=True, hypotheses={"h": dict(status="supported", correct=True)})
        self.j = dict(packet_sha256=p.digest(self.packet), reason="Approval is not closing", scope_match=True,
                      status_justified=False, reason_faithful=False)

    def test_valid_archival_receipt(self):
        self.assertEqual(p.source_receipt(self.ev, self.rec, self.now)["evidence_id"], "e1")

    def test_future_evidence(self):
        with self.assertRaises(ValueError):
            p.source_receipt(self.ev, self.rec, "2024-12-31T00:00:00+00:00")

    def test_excerpt_tamper(self):
        with self.assertRaises(ValueError):
            p.source_receipt(self.ev | {"quote": "Closed"}, self.rec, self.now)

    def test_action_delta(self):
        self.assertEqual(len(p.action_receipts(self.before, self.after, self.result, {"e1": self.rec})), 1)

    def test_wait_does_not_supply_evidence(self):
        with self.assertRaises(ValueError):
            p.action_receipts(self.before, self.after, dict(status="advanced_cutoff", new_evidence_ids=[]), {"e1": self.rec})
        self.assertEqual(p.action_receipts(self.before, self.before, dict(status="advanced_cutoff", new_evidence_ids=[]), {}), [])

    def test_missing_review_not_zero(self):
        self.assertIsNone(p.adjudicated_resolution(self.mechanical, {"h": self.packet}, {})["reviewed_resolution_at_2"])

    def test_matching_ids_not_semantic_support(self):
        result = p.adjudicated_resolution(self.mechanical, {"h": self.packet}, {"h": self.j})
        self.assertTrue(result["mechanical_resolution_at_2"])
        self.assertFalse(result["reviewed_resolution_at_2"])

    def test_hash_binds_reason(self):
        altered = self.packet | {"finding": self.packet["finding"] | {"reason": "Different reason"}}
        with self.assertRaises(ValueError):
            p.adjudicated_resolution(self.mechanical, {"h": altered}, {"h": self.j})

    def test_unknown_citation(self):
        with self.assertRaises(ValueError):
            p.review_packet("case", "h", "claim", dict(status="supported", evidence_ids=["future"], reason="x"), {})

    def test_no_hindsight_availability_in_view(self):
        view = dict(as_of=self.now, horizon_end="2025-02-01T00:00:00+00:00", stopped=False,
                    remaining_actions=2, actions=[dict(id="a", question="Check filing", available_at=None),
                    dict(id="b", question="Check status", available_at="2025-01-10T00:00:00+00:00")])
        result = p.public_view(view, "2025-01-09T00:00:00+00:00")
        self.assertNotIn("actions", result)
        self.assertNotIn("available_at", str(result))
        self.assertEqual([x["id"] for x in result["action_options"]], ["check:a", "check:b", "wait"])
        self.assertEqual(len(p.public_view(view | {"remaining_actions": 1})["action_options"]), 2)

    def test_receipt_cannot_override_quote_or_id(self):
        out = p.source_receipt(self.ev, self.rec | {"quote": "forged", "evidence_id": "forged"}, self.now)
        self.assertEqual((out["quote"], out["evidence_id"]), (self.ev["quote"], "e1"))

    def test_empty_denominator_rejected(self):
        with self.assertRaises(ValueError):
            p.adjudicated_resolution(dict(hypotheses={}, correct_resolution_at_2=True), {}, {})

    def test_wait_cannot_advance_to_hindsight_date(self):
        receipt = dict(status="advanced_cutoff", new_evidence_ids=[])
        later = self.before | {"as_of": "2025-01-05T00:00:00+00:00"}
        p.validate_wait(self.before, later, receipt, later["as_of"])
        with self.assertRaises(ValueError):
            p.validate_wait(self.before, later, receipt, "2025-01-06T00:00:00+00:00")

    def test_no_full_document_hash_claim(self):
        with self.assertRaises(ValueError):
            p.source_receipt(self.ev, self.rec | {"document_sha256": "0" * 64}, self.now)

    def test_direct_prompt_no_voc_estimates(self):
        self.assertNotIn("VOC", p.DIRECT_PROMPT)
        self.assertNotIn("estimate", p.DIRECT_PROMPT)


if __name__ == "__main__":
    unittest.main()
