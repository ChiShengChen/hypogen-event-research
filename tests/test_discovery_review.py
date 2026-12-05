import unittest

from benchmarks.discovery_review import blind_maps, blind_packet, report
from benchmarks.hypothesis_discovery_v1 import ARMS, Q, D


class ReviewTests(unittest.TestCase):
    def test_blind_join_preserves_answers(self):
        cases = [{"id": "a"}, {"id": "b"}]
        maps = blind_maps(["a", "b"], (31, 32))
        outputs = {arm: {c["id"]: arm + c["id"] for c in cases} for arm in ARMS}
        for mapping in maps:
            for row in blind_packet(cases, outputs, mapping):
                i = row["case"]["id"]
                for label, value in row["responses"].items():
                    self.assertEqual(value, mapping[i][label] + i)
        with self.assertRaises(ValueError):
            blind_packet(cases, outputs, {})

    def test_diversity_preserves_gate(self):
        rows = [dict(case="a", arm=a, review=r, delivered=True, major_error=False, distinct=2,
                     **{axis: 1 for axis in Q + D}) for a in ARMS for r in (1, 2)]
        result = report(rows, ["a"])
        self.assertFalse(result["pilot_gate"])
        self.assertEqual(result["totals"]["hypogen"][2]["distinct"], 2)
        rows[0]["distinct"] = 4
        with self.assertRaises(ValueError):
            report(rows, ["a"])
