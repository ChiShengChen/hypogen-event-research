"""Tests run offline from published token receipts, without third-party model code."""

from pathlib import Path
from itertools import combinations
import csv, json, unittest
import numpy as np
from tasks import (
    cases,
    GRID,
    INNER,
    OUTER,
    BOOK,
    RULES,
    values,
    prompt,
    info,
    OUT,
    MODELS,
    SLOTS,
    INP,
    GEN,
)
from score import assess, select, orders, MAIN, paired_intervals
from receipts import replay
from decode_text import unpack


def read(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


class Construction(unittest.TestCase):
    def test_full_grid(self):
        self.assertEqual((len(INNER), len(OUTER)), (81, 208))
        self.assertEqual(len(set(GRID)), 289)
        self.assertTrue(all(max(abs(a), abs(b)) > 4 for a, b in OUTER))
        funcs = np.asarray([values(e) for _, e in RULES])
        self.assertEqual(funcs.shape, (36, 289))
        self.assertTrue(np.isfinite(funcs).all())
        self.assertEqual(
            min((a != b).sum() for a, b in combinations(funcs[:, 81:], 2)), 96
        )

    def test_tasks(self):
        self.assertEqual(len(cases()), 72)
        for t in cases():
            tr = t["tr"]
            self.assertEqual(len(set(tr)), 8)
            self.assertTrue(all(0 <= i < 81 for i in tr))
            y = values(t["expr"])[tr]
            self.assertGreater(np.ptp(y), 0)
            self.assertEqual(sum(np.array_equal(values(e)[tr], y) for _, e in RULES), 1)
            self.assertEqual(assess(t, t["expr"])["exact"], 1)
            self.assertEqual(assess(t, t["expr"])["sse"], 0.0)
            self.assertEqual(assess(t, "not_a_formula")["point"], 0)

    def test_safe_interpreter(self):
        for e in [
            "",
            "x.__class__",
            "print(x)",
            'open("unused")',
            "[x]",
            "(lambda: 1)()",
            "x ** 9999",
            '"x" * 123456',
            "min(1, x, key=y)",
            "2 ** (2 ** 30)",
        ]:
            self.assertFalse(np.isfinite(values(e)).any(), e)
        self.assertTrue(np.array_equal(values("abs(x-y)"), values("max(x,y)-min(x,y)")))
        self.assertTrue(np.array_equal(values("x if x<y else y"), values("min(x,y)")))
        self.assertTrue(np.array_equal(values("math.floor(x/2)"), values("x//2")))
        self.assertEqual(np.isnan(values("1/x")).sum(), 17)
        self.assertEqual(assess(cases()[0], "y+x")["exact"], 1)

    def test_fields(self):
        for t in cases():
            for draft in ["x*y", "invalid", t["expr"]]:
                disp, ss, v = info(t, draft)
                y = values(t["expr"])[t["tr"]]
                pred = values(draft)[t["tr"]] if draft != "invalid" else np.zeros(8)
                self.assertTrue(np.array_equal(v["T"], y))
                self.assertTrue(np.array_equal(v["G"], np.clip(y - pred, -99, 99)))
                self.assertTrue(np.array_equal(np.roll(v["G"], t["shift"]), v["P"]))
                self.assertEqual(float(ss), ((y - pred) ** 2).sum())
                shown = prompt(t, "D")[0]
                self.assertEqual(shown, prompt(t, "F1", draft)[0])
                self.assertNotIn("draft", shown)
                self.assertNotIn(t["expr"], shown)
                for c in "FCGPT":
                    self.assertEqual(
                        prompt(t, c + "1", draft), prompt(t, c + "2", draft)
                    )
            t2 = {**t, "group": "ignored", "rule": -123}
            self.assertEqual(prompt(t2, "D"), prompt(t, "D"))

    def test_selector(self):
        a = {s: dict(sse=1.0) for s in SLOTS}
        for p in MAIN:
            for option in orders()[p]:
                self.assertEqual(len(option), 3)
                self.assertEqual(select(a, option), "D")
        a["D"]["sse"] = np.inf
        self.assertEqual(select(a, ("D", "G1", "T2")), "G1")
        self.assertEqual(len(orders()["GT"]), 8)
        self.assertEqual(len(set(orders()["GT"])), 8)

    def test_stopping(self):
        r = dict(output=[3, 8, 9], pieces=["2078", "0a", "2b79"], eos=7)
        self.assertEqual(unpack(r)["answer"], "x")
        self.assertEqual(unpack(r)["used"], 1)
        r.update(eos=8)
        self.assertEqual(unpack(r)["stop"], "eos")
        self.assertEqual(unpack(r)["answer"], "x")

    def test_operator_change(self):
        from repair import edits

        self.assertEqual(len(edits("x+y")), 12)
        self.assertEqual(len(edits("abs(x+y)")), 14)
        self.assertEqual(len(edits("x*y+x")), 23)
        self.assertIn("x + y + 1", edits("x*y+1"))
        self.assertIn("abs(x * y)", edits("abs(x-y)"))
        self.assertIn("min(x, y)", edits("x-y"))
        self.assertNotIn("y - x", edits("x-y"))
        self.assertEqual(edits("x"), ["x"])

    def test_solver(self):
        for row, t in zip(read("symbolic"), cases(), strict=True):
            r = assess(t, row["expr"])
            self.assertEqual(float(row["sse"]), r["sse"])
            self.assertEqual(int(row["exact"]), r["exact"])


class Archived(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = replay()

    def test_budget(self):
        self.assertEqual(len(self.d), 1584)
        self.assertEqual(len({r["seed"] for r in self.d.values()}), 1584)
        for model in MODELS:
            for t in cases():
                for m in MAIN:
                    for group in orders()[m]:
                        self.assertEqual(
                            sum(
                                len(self.d[model, t["idx"], s]["input"]) for s in group
                            ),
                            624,
                        )
                        self.assertEqual(
                            sum(
                                len(self.d[model, t["idx"], s]["output"]) for s in group
                            ),
                            72,
                        )

    def test_independent_selection(self):
        proposals = read("policies")
        for row in proposals:
            p = row["policy"]
            if p not in MAIN:
                continue
            i = int(row["task"])
            t = cases()[i]
            y = values(t["expr"])
            q = [j for j in range(len(y)) if j not in t["tr"]]
            exact = oracle = 0
            for order in orders()[p]:
                best = float("inf")
                hit = ever = False
                for s in order:
                    v = values(self.d[row["model"], i, s]["answer"])
                    if not np.isfinite(v[t["tr"]]).all():
                        continue
                    err = sum((v[j] - y[j]) ** 2 for j in t["tr"])
                    ok = all(abs(v[j] - y[j]) <= 1e-9 for j in q)
                    ever = ever or ok
                    if err < best:
                        best = err
                        hit = ok
                exact += int(hit)
                oracle += int(ever)
            self.assertEqual(exact / len(orders()[p]), float(row["exact"]))
            self.assertEqual(oracle / len(orders()[p]), float(row["oracle"]))

    def test_resampling(self):
        x = {p: np.full((2, 72), np.nan) for p in MAIN}
        for r in read("policies"):
            if r["policy"] in MAIN:
                x[r["policy"]][list(MODELS).index(r["model"]), int(r["task"])] = float(
                    r["exact"]
                )
        for obs, expected in zip(read("contrasts"), paired_intervals(x), strict=True):
            self.assertEqual(obs["model"], expected["model"])
            for k in ["pp", "lo", "hi", "wins", "ties", "losses"]:
                self.assertAlmostEqual(float(obs[k]), expected[k])

    def test_repair(self):
        from repair import edits, neighborhood, choose

        rows = read("repairs")
        self.assertEqual(len(rows), 144)
        for row in rows:
            t = cases()[int(row["task"])]
            e = self.d[row["model"], t["idx"], "D"]["answer"]
            self.assertEqual(e, row["draft"])
            vals = choose(neighborhood(e, t), t)
            self.assertEqual(vals["winner"], row["winner"])
            self.assertEqual(vals["exact"], int(row["exact"]))
            if np.isfinite(values(e)[t["tr"]]).all():
                self.assertLessEqual(
                    assess(t, row["winner"])["sse"], assess(t, e)["sse"] + 1e-9
                )

    def test_controls(self):
        summary = {(r["model"], r["policy"]): r for r in read("summary")}
        for r in read("transfer"):
            s = summary[r["model"], r["policy"]]
            self.assertAlmostEqual(float(r["own"]), float(s["exact"]))
            self.assertAlmostEqual(float(r["own_coverage"]), float(s["oracle"]))
            self.assertLessEqual(
                float(r["reassigned_coverage"]), float(r["uniform_ceiling"]) + 1e-10
            )
        for r in read("truncation"):
            if r["limit"] == "24":
                self.assertAlmostEqual(
                    float(r["exact"]), float(summary[r["model"], r["policy"]]["exact"])
                )


if __name__ == "__main__":
    unittest.main()
