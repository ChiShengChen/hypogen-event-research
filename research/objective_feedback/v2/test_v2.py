"""Offline integrity, design and mathematical regression tests for the archived run."""

import csv
import itertools
import json
import unittest
import numpy as np
import torch
from trial import OUT, cases, records, replay, decode, SLOTS, ORDER
import language
from metrics import common, rss, alternatives, grammar, utility
from lm_score import collect, packet_inference
from numeric import (
    SEEDS,
    load,
    checksum,
    SETS,
    REGIMES,
    external,
    predict,
    synth,
    SLOTS_N,
)
from coupling import transforms, context, score_pool
from descent import local, RULES, TABLE


def table(name):
    with (OUT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)

    def test_new_packets(self):
        seen = {x.tobytes() for pkt in language.cases() for x, _, _ in pkt}
        for packet in cases():
            self.assertEqual(sum(k == "product" for k, *_ in packet), 4)
            for kind, x, z, y, h in packet:
                self.assertNotIn(x.tobytes(), seen)
                seen.add(x.tobytes())
                self.assertEqual(abs(h).sum(), 3)
                self.assertTrue((abs(y - z @ h) <= 1).all())
                self.assertTrue(
                    np.array_equal(
                        z, x if kind == "linear" else x * np.roll(x, -1, axis=1)
                    )
                )
        self.assertEqual(len(seen), 48 + 96)

    def test_receipts(self):
        self.assertEqual(len(records()), 72)
        for p, packet in replay().items():
            self.assertEqual(["D"] + ORDER[p], list(packet))
            self.assertEqual(sorted(SLOTS), sorted(ORDER[p]))
            for k in "GT":
                self.assertEqual(packet[k + "1"]["prompt"], packet[k + "2"]["prompt"])
            times = [rec["utc"] for rec in packet.values()]
            self.assertEqual(times, sorted(times))

    def test_crossover(self):
        import zipfile
        from cross import schedule, ARCHIVE

        self.assertEqual(len(set(schedule())), 8)
        original = replay()
        with zipfile.ZipFile(ARCHIVE) as z:
            self.assertEqual(len(records()) + len(z.namelist()), 80)
            for i in schedule():
                rec = json.loads(z.read(f"cross{i:02}.json"))
                ref = original[i]["D"]
                self.assertEqual(rec["status"], "ok")
                self.assertEqual(rec["tool_events"], 0)
                self.assertNotEqual(rec["model"], ref["model"])
                self.assertEqual(rec["prompt"], ref["prompt"])
                self.assertEqual(rec["schema"], ref["schema"])
                self.assertEqual(rec["effort"], ref["effort"])
        rows = table("cross")
        self.assertEqual(len(rows), 16)
        for p in schedule():
            self.assertEqual(
                set(r["round"] for r in rows if int(r["packet"]) == p),
                {"original", "cross"},
            )

    def test_scalar_replay(self):
        # Recompute with plain loops, dot products, strict earliest-wins ties.
        ids, z, h, props, _ = collect()
        report = {
            (int(r["packet"]), r["task"], r["policy"]): r
            for r in table("lm_policy_rows")
        }
        arms = {
            "GG": [("G1", "G2")],
            "TT": [("T1", "T2")],
            "GT": list(itertools.product(("G1", "G2"), ("T1", "T2"))),
        }
        for i, row in enumerate(ids):
            for label, pairs in arms.items():
                stat = []
                for a, b in pairs:
                    for order in [("D", a, b), ("D", b, a)]:
                        pool = [props[k][i] for k in order if props[k][i].any()]
                        if not pool:
                            stat.append([0, 0])
                            continue
                        winner = min(
                            pool,
                            key=lambda v: sum((z[i, :, :12] @ v - z[i, :, 12]) ** 2),
                        )
                        stat.append(
                            [
                                np.array_equal(winner, h[i]),
                                any(np.array_equal(v, h[i]) for v in pool),
                            ]
                        )
                q = report[row["packet"], row["task"], label]
                self.assertEqual(
                    np.mean(stat, 0).tolist(),
                    [float(q["selected"]), float(q["oracle"])],
                )
        self.assertTrue(all(len(v) == 3 for v in alternatives(props)["GT"]))

    def test_signed_decomposition(self):
        labels = ["D", "G1", "G2", "T1", "T2"]
        hits = np.array(list(itertools.product((0, 1), repeat=5)), float)
        d, g1, g2, t1, t2 = hits.T
        a, b = grammar()[:2]
        x = np.zeros((32, 12, 13))
        props = {
            label: np.where(hits[:, i, None], a, b) for i, label in enumerate(labels)
        }
        r = common(x, props, np.tile(a, (32, 1)))
        gap = r["GT"]["oracle"] - (r["GG"]["oracle"] + r["TT"]["oracle"]) / 2
        self.assertTrue(
            np.allclose(
                gap, (1 - d) * ((g1 * g2 + t1 * t2) / 2 - (g1 + g2) * (t1 + t2) / 4)
            )
        )
        self.assertTrue(np.array_equal(r["GT"]["selected"], d))
        for p, q in [(0, 1), (0.2, 0.5), (0.7, 0.7), (0.91, 0.34)]:
            prob = np.array([0, p, p, q, q])
            weights = np.prod(np.where(hits, prob, 1 - prob), axis=1)
            self.assertAlmostEqual(weights @ gap, (p - q) ** 2 / 2)

    def test_invalid(self):
        h = decode(dict(a="+A", b="-B", c="-A"))
        self.assertFalse(h.any())
        self.assertTrue(np.isinf(rss(np.zeros((1, 12, 13)), h[None])[0]))
        props = {k: h[None] for k in ["D"] + SLOTS}
        v = common(np.zeros((1, 12, 13)), props, RULES[:1])["GT"]
        self.assertEqual(
            [v[k][0] for k in ("selected", "oracle", "risk", "unique")], [0, 0, 12, 0]
        )

    def test_contrasts(self):
        for r in table("lm_contrasts"):
            values = np.array(
                [
                    float(t[r["left"]]) - float(t[r["right"]])
                    for t in table("lm_packets")
                ]
            )
            ans = packet_inference(values, 0.025 if r["left"] == "GT" else 0.05)
            for key, val in ans.items():
                self.assertAlmostEqual(float(r[key]), val)

    def test_local_search(self):
        self.assertEqual(TABLE.shape, (1760, 58))
        self.assertTrue((np.diff(TABLE[:, 1:], axis=1) > 0).all())
        _, z, h, props, _ = collect()
        a, b = local(z, props["D"])
        for X, s, u, w in zip(z, props["D"], a, b):
            for v in (u, w):
                if not s.any():
                    s = v
                    continue
                losses = ((X[:, :12] @ RULES.T - X[:, 12:]) ** 2).sum(0)
                allowed = (RULES * s == 1).sum(1) >= 2
                self.assertEqual(
                    sum((X[:, :12] @ v - X[:, 12]) ** 2), min(losses[allowed])
                )
                s = v

    def test_weights_and_replay(self):
        nets = [load(i) for i in SEEDS]
        expected = [checksum(n) for n in nets]
        for name in ["audit", "pair_audit"]:
            j = json.loads((OUT / (name + ".json")).read_text())
            self.assertTrue(j["unchanged"] and expected == j["hashes"])
            self.assertLess(max(j["gram_max"].values()), 1e-10)
        z, h = synth("normal")
        with torch.inference_mode():
            pool, drift = predict(z, nets, 26121531)
        self.assertTrue(np.array_equal(pool, np.load(OUT / "normal.npz")["proposals"]))
        self.assertEqual(expected, [checksum(n) for n in nets])

    def test_external_splits(self):
        for name in SETS:
            _, x, y, ids, te = external(name)
            self.assertFalse(set(ids.flat).intersection(te))
            self.assertEqual(len(set(ids.flat)), ids.size)
            r = np.load(OUT / (name + ".npz"))
            self.assertTrue(
                np.array_equal(ids, r["ids"]) and np.array_equal(te, r["te"])
            )

    def test_dependence(self):
        t = transforms()
        W = t["H"][1]
        self.assertTrue(np.allclose(abs(W), 12 ** (-0.5)))
        for c, matrices in t.items():
            for A in matrices:
                self.assertTrue(np.allclose(A @ A.T, np.eye(12)))
                if c != "H":
                    u = np.array([1, -1] * 6)
                    self.assertTrue(np.allclose(A @ u, u))
        for r in table("sphere"):
            self.assertLess(abs(float(r["predicted"]) - float(r["observed"])), 0.01)
        for r in table("pair_contrasts"):
            self.assertAlmostEqual(
                float(r["selected_pp"]),
                float(r["second_on_initial_miss_pp"])
                - float(r["both_pp"])
                - float(r["miss_pp"]),
            )
        for r in table("pair_scores"):
            if r["policy"] == "repeat":
                self.assertEqual(float(r["new_hit"]), 0.0)
                self.assertEqual(float(r["duplicate"]), 100.0)


if __name__ == "__main__":
    unittest.main()
