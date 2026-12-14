"""Offline invariant and regression tests for V4."""

import unittest, json
import numpy as np
from collections import Counter
from tasks import *
from packets import build
from challenge import challenges, hard
from receipts import replay
from analyze import hosted, score, native, contrasts
from diagnose import changes, witnesses
from decode_text import unpack


class Controls(unittest.TestCase):
    def test_all_targets_distinct(self):
        self.assertEqual(
            len({values(t["expr"]).tobytes() for t in cases() + hard()}), 48
        )
        a = np.stack([values(t["expr"]) for t in cases() + hard()])
        self.assertEqual(len(np.unique(a, axis=0)), 48)

    def test_locked_files(self):
        for name, expected in [
            ("tasks", cases()),
            ("packets", build()),
            ("stress", dict(tasks=hard(), packets=challenges())),
        ]:
            self.assertEqual(json.loads((OUT / (name + ".json")).read_text()), expected)

    def test_disjoint_development(self):
        for model in MODELS:
            dev = json.loads((OUT / f"dev_{model}.json").read_text())
            self.assertEqual(len(dev["rows"]), 18)
            for row in dev["rows"]:
                self.assertEqual((len(row["input"]), len(row["output"])), (200, 24))
                self.assertEqual(unpack(row)["answer"], row["answer"])
                task = dev["tasks"][row["task"] - 100]
                self.assertEqual(
                    prompt(task, row["slot"], None, model), (row["left"], row["right"])
                )
            for d in dev["tasks"]:
                self.assertFalse(
                    any(
                        np.array_equal(values(d["expr"]), values(t["expr"]))
                        for t in cases() + hard()
                    )
                )

    def test_reflected_targets(self):
        for t in cases():
            a = values(t["expr"])
            b = values(cases()[t["idx"] ^ 1]["expr"])
            np.testing.assert_array_equal(a + b, 2 * values(t["anchor"]))
            self.assertEqual(t["tr"], cases()[t["idx"] ^ 1]["tr"])
            self.assertEqual(
                sum(
                    np.array_equal(values(q["expr"])[t["tr"]], a[t["tr"]])
                    for q in cases()
                ),
                1,
            )

    def test_sign_flip(self):
        for t in cases() + hard():
            h, c, r = feedback(t, "G", None)
            u, b, p = feedback(t, "P", None)
            self.assertTrue(float(c) == float(b) == sum(j * j for j in r) > 0)
            self.assertEqual(h, u)
            self.assertEqual(sorted(r), sorted(p))
            self.assertEqual(r, [-z for z in p])
            np.testing.assert_array_equal((values(t["expr"]) - values(h))[t["tr"]], r)

    def test_support(self):
        for t in cases() + hard():
            n = 12 if t["group"] == "stress" else 8
            self.assertTrue(len(set(t["tr"])) == n and max(t["tr"]) < 81)
            self.assertEqual(score(t, t["expr"], "F")["n_test"], 289 - n)

    def test_counterpart(self):
        for i, t in enumerate(cases()):
            row = score(t, cases()[i ^ 1]["expr"], "P")
            self.assertEqual((row["exact"], row["opposite"]), (0, 1))

    def test_residual_reassembly(self):
        for t in cases():
            w = PAIRS[t["pair"]][1]
            if t["idx"] % 2:
                w = f"-({w})"
            self.assertEqual(score(t, w, "R")["exact"], 1)

    def test_packets(self):
        for packs, ts in [(build(), cases()), (challenges(), hard())]:
            for p in packs:
                self.assertEqual(len({ts[i]["pair"] for i, _ in p["keys"]}), 12)
                self.assertEqual(Counter(s for i, s in p["keys"]), Counter("FCGP" * 3))
            self.assertEqual(len(hosted(packs, ts)), len(ts) * 4)

    def test_budget(self):
        d = replay()
        self.assertEqual(len(d), 360)
        checks = json.loads((OUT / "token_check.json").read_text())
        for m in MODELS:
            self.assertEqual(checks[m]["input_ids"], 180 * 152)
            self.assertEqual(checks[m]["generated_ids"], 180 * 24)
            for i in range(36):
                self.assertEqual(d[m, i, "G"]["pad"], d[m, i, "P"]["pad"])
                self.assertEqual(len({d[m, i, s]["seed"] for s in SLOTS}), 1)

    def test_safety(self):
        for expr in [
            "x.__class__",
            "sum([x])",
            'open("any")',
            "1/0",
            "x**9999999",
            "x,y",
            "math.inf",
            "",
        ]:
            self.assertTrue(np.isnan(values(expr)).all())

    def test_parser(self):
        self.assertEqual(
            unpack(dict(pieces=["79200a78", "2b79"], output=[1, 2], eos=3))["answer"],
            "y",
        )

    def test_equivalence(self):
        np.testing.assert_array_equal(values("2*max(x,-y)"), values("abs(x+y)+x-y"))

    def test_witness(self):
        for r in witnesses():
            j = GRID.index((r["x"], r["y"]))
            self.assertNotIn(j, hard()[r["task"]]["tr"])
            self.assertNotEqual(values(r["alternative"])[j], values(r["target"])[j])

    def test_choice(self):
        from query import choose

        mat = np.array([[0, 1, 2], [0, 2, 2], [0, 3, 1]])
        self.assertEqual(choose(mat, [0, 1, 2]), 1)
        self.assertEqual(choose(mat[::-1], [2, 0, 1]), 1)

    def test_queries(self):
        from query import study

        rows = study()
        self.assertEqual(sum(r["ask"] for r in rows), 3)
        self.assertEqual(sum(r["active_removed"] for r in rows), 7)
        for r in rows:
            if not r["ask"]:
                self.assertEqual(r["active_exact"], r["none_exact"])
                continue
            j = INNER.index((r["query_x"], r["query_y"]))
            self.assertNotIn(j, hard()[r["task"]]["tr"])
            self.assertLess(j, 81)

    def test_bounds(self):
        for r in changes():
            self.assertLessEqual(abs(r["point_gap"]), r["changed_fraction"] + 1e-12)
            self.assertLessEqual(abs(r["exact_gap"]), r["changed"])

    def test_bootstrap(self):
        rows = native()
        p = [x for x in contrasts(rows) if x["primary"]]
        self.assertEqual(len(p), 2)
        self.assertTrue(all(r["tie"] + r["win"] + r["loss"] == 18 for r in p))


if __name__ == "__main__":
    unittest.main()
