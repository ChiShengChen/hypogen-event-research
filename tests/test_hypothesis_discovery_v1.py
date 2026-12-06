import unittest
from benchmarks.hypothesis_discovery_v1 import score, Q, D, ARMS

class DiscoveryTests(unittest.TestCase):
    def rows(self):
        return [dict(case="fixture", arm=a, review=r, delivered=True, major_error=False,
                     **{x: 2 if a=="hypogen" else 1 for x in Q+D})
                for a in ARMS for r in (1,2)]
    def test_gain(self):
        self.assertTrue(score(self.rows(), ["fixture"])["pilot_gate"])
    def test_missing(self):
        self.assertFalse(score(self.rows()[:-1], ["fixture"])["complete"])
    def test_error(self):
        rows=self.rows()
        rows[-1]["major_error"]=True
        self.assertFalse(score(rows, ["fixture"])["pilot_gate"])
    def test_duplicate(self):
        rows=self.rows()
        with self.assertRaises(ValueError):
            score(rows+[rows[0]], ["fixture"])
    def test_tie(self):
        rows=self.rows()
        for row in rows:
            row.update({x:2 for x in Q+D})
        self.assertFalse(score(rows, ["fixture"])["pilot_gate"])
