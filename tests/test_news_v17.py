import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v14 import mix
from research_app.news_v17 import (
    assemble,
    choose,
    decode,
    forecast,
    reliability,
    settle,
)
from research_app.news_v17_api import PATH, Request, forecast as endpoint
from research.news_v17.trial import packet, read
from research.news_v16.score import loss

A = [[20, 49, 40, "降價"], [60, 48, 52, "平穩"], [20, 56, 55, "成長"]]
B = [[10, 47, 40, "壓力"], [50, 51, 50, "持平"], [40, 55, 56, "擴張"]]


def example():
    return packet(read("releases.json")["QCOM"], 9)


def payload():
    return dict(**example(), as_of="2025-11-04", replies=[json.dumps(A), json.dumps(B)])


class V17(TestCase):
    def test_continuous(self):
        d = decode(A)
        self.assertEqual(d["sales"][1], (0.6, 100.0))
        for (_, y), (_, c), (_, m) in zip(d["sales"], d["cost"], d["margin"]):
            self.assertAlmostEqual(y * (1 - m / 100), c)

    def test_invalid(self):
        for r in [
            A[::-1],
            A[:2],
            [[True, 40, 40, "x"], *A[1:]],
            [[20, 0, 40, "x"], *A[1:]],
            [[20, 41, 100, "x"], *A[1:]],
            [[20, 41, float("nan"), "x"], *A[1:]],
            [[20, 49, 40, ""], *A[1:]],
        ]:
            with self.assertRaises(ValueError):
                decode(r)

    def test_fallback(self):
        x = assemble(example(), [A, None])
        self.assertEqual(x["ai"], mix(decode(A)["sales"], x["stat"], 0.5))
        r = assemble(example(), [None, None])
        self.assertAlmostEqual(loss(r["ai"], 125), loss(r["stat"], 125))

    def test_quadratic(self):
        f = forecast(example(), [A, B], "2025-11-04", [])
        for y in [30, 80, 92, 100, 150]:
            r = settle(f, y, "2026-02-04")
            for j in range(21):
                w = j / 20
                actual = loss(f["stat"], y) - loss(mix(f["stat"], f["ai"], w), y)
                self.assertAlmostEqual(actual, w * (r["a"] - w * r["b"]))

    def test_weight(self):
        k = "stable-weak"
        r = dict(key=k, published="2025-05-05", a=-1, b=0.5)
        self.assertEqual(choose(k, "2025-05-05", [r] * 20)["weight"], 0.5)
        self.assertEqual(choose(k, "2025-05-06", [r] * 20)["weight"], 0)
        good = dict(r, a=2)
        self.assertEqual(choose(k, "2025-05-06", [good] * 20)["weight"], 1)
        self.assertGreater(
            choose(k, "2025-05-06", [good] * 10 + [dict(r, key="shift-weak")] * 10)[
                "weight"
            ],
            0.5,
        )

    def test_no_lookahead(self):
        d = read("releases.json")["ENPH"]
        orig = packet(d, 9)
        d["rows"][10]["sales"] = 99999
        self.assertEqual(orig, packet(d, 9))
        before = reliability(orig)["validation"]
        orig["history"][-1][-1] += 50
        self.assertEqual(before, reliability(orig)["validation"])

    def test_docu(self):
        d = read("releases.json")["DOCU"]["rows"]
        self.assertEqual(
            [(r["lo"], r["hi"]) for r in d[6:10]],
            [(745, 749), (777, 781), (804, 808), (825, 829)],
        )
        self.assertEqual(
            packet(read("releases.json")["QCOM"], 8)["history"][0][-1], 58.08008
        )

    def test_mask(self):
        a = endpoint(Request(**payload()))
        b = endpoint(Request(**payload(), masked_replies=["bad", "bad"]))
        self.assertEqual(a["forecast"], b["forecast"])
        full = json.loads(a["prompt"].splitlines()[-1])
        hidden = json.loads(a["masked_prompt"].splitlines()[-1])
        full["歷史"][-1][-1] = None
        self.assertEqual(full, hidden)

    def test_core(self):
        from research_app.api import app

        with TestClient(app) as client:
            r = client.post(PATH, json=payload())
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["forecast"]["selection"]["weight"], 0.5)
            bad = dict(
                **payload(),
                records=[dict(published="2025-11-04", key="shift-weak", a=1, b=0.5)]
            )
            self.assertEqual(client.post(PATH, json=bad).status_code, 422)

    def test_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            initialize(root)
            keys = json.loads((root / "onboarding.json").read_text())
            cfg = Settings.model_validate_json((root / "settings.json").read_text())
            with TestClient(
                create_app(cfg, root / "db"), base_url="http://localhost"
            ) as client:
                for role, status in [("reader", 403), ("analyst", 200)]:
                    r = client.post(
                        PATH,
                        json=payload(),
                        headers={"Authorization": "Bearer " + keys[role]},
                    )
                    self.assertEqual(r.status_code, status)
                self.assertEqual(r.headers["cache-control"], "no-store")

    def test_repeat_distances(self):
        from research.news_v17.diagnostics import distance, contrast, quantile

        a, b = [(1, 1)], [(1, 3)]
        self.assertEqual(distance(a, b), 2)
        self.assertEqual(distance(a, [(0.5, 1), (0.5, 3)]), 0.5)
        self.assertEqual(contrast([a, a], [b, b])["excess"], 2)
        self.assertEqual(contrast([a, b], [a, b])["excess"], -1)
        self.assertEqual(quantile([(0.8, 5), (0.2, 1)], 0.1), 1)
