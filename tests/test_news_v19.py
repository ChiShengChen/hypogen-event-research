from unittest import TestCase
from pathlib import Path
import json, tempfile
from random import Random
from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v19 import prior, forecast, shrink
from research_app.news_v19_api import PATH, Request, forecast as endpoint
from research.news_v19.score import cost, selection, loss
from research.news_v19.trial import read, packet, jobs
from research_app.news_v11 import crps

A = [[25, 55, 40, 32, "折扣"], [50, 55, 45, 30, "穩定"], [25, 57, 50, 27, "組合"]]


def payload():
    f = packet(read("releases.json")["ACLS"], 8)
    return dict(
        sector=f["sector"],
        history=[[y, g, c, i] for y, g, _, c, i in f["history"]],
        replies=[json.dumps(A)],
    )


class V19(TestCase):
    def setUp(self):
        self.f = packet(read("releases.json")["ACLS"], 8)

    def test_fresh(self):
        d = read("releases.json")
        self.assertEqual(len(d), 30)
        for v in (17, 18):
            self.assertFalse(set(d).intersection(read(f"../news_v{v}/releases.json")))
        for v in (14, 15):
            self.assertFalse(
                any(
                    t.zfill(10) in r["url"]
                    for t in read(f"../news_v{v}/releases.json")
                    for r in d.values()
                )
            )
        self.assertFalse(set(d).intersection({"NVDA", "AMD"}))
        self.assertEqual(len(set(jobs(read("prompts.json")))), 250)

    def test_no_lookahead(self):
        firm = read("releases.json")["ACLS"]
        firm["rows"][9:] = []
        self.assertEqual(packet(firm, 8), self.f)
        for x in read("releases.json").values():
            for r in x["rows"]:
                self.assertEqual(r["cost"] + r["gp"], r["sales"])
                if r["fp"] == "FY":
                    self.assertLess(r["prior_date"], r["date"])
                    self.assertEqual(r["annual_sales"] - r["prior_sales"], r["sales"])

    def test_product(self):
        x = shrink([(0.5, 100, 50, 1), (0.5, 120, 72, 1)], self.f["history"])
        self.assertAlmostEqual(x["product"][1][1], 50 / 0.6)
        self.assertEqual(len(x["product"]), 4)
        self.assertLessEqual(x["weight"], 0.35)

    def test_output(self):
        for replies in [[], [A], [A, None, A, A]]:
            result = forecast(self.f, replies)
            for k in ("paired", "product", "final"):
                self.assertAlmostEqual(sum(p for p, x in result[k]), 1)
                self.assertAlmostEqual(crps(result[k], 97), loss(result[k], 97))

    def test_scoring(self):
        rng = Random(20)
        for n in (1, 2, 3, 99):
            d = [(1 / n, rng.randrange(50, 150)) for _ in range(n)]
            for y in (1, 75, 101, 220):
                self.assertAlmostEqual(loss(d, y), crps(d, y))
        with self.assertRaises(ArithmeticError):
            loss([(0.8, 2)], 1)

    def test_invalid(self):
        bad = forecast(self.f, [None, A[::-1]])
        self.assertEqual(bad["invalid"], [True, True])
        self.assertAlmostEqual(
            loss(bad["final"], 99), loss(forecast(self.f)["final"], 99)
        )

    def test_cost(self):
        t = {"keys": {"native": "n", "hybrid": "h"}}
        rows = {
            k: dict(
                model=k.split("-")[1],
                usage=dict(
                    input_tokens=1200, cached_input_tokens=200, output_tokens=200
                ),
            )
            for k in jobs(t["keys"].values())
        }
        self.assertAlmostEqual(cost(rows["n-astra-0"]), 4 * cost(rows["n-sol-0"]))
        self.assertEqual(len(selection(t, rows, "token")["sol"]), 1)
        self.assertEqual(len(selection(t, rows, "price")["sol"]), 4)
        self.assertEqual(len(selection(t, rows, "metered")["sol"]), 4)
        rows["n-sol-1"]["usage"]["output_tokens"] = 10000
        self.assertEqual(len(selection(t, rows, "metered")["sol"]), 1)

    def test_tilt(self):
        for g in (80, 120):
            a = prior(dict(history=[[100, g, g, 45, 20]] * 5))
            self.assertEqual(a[-1][0] > a[-2][0], g < 100)

    def test_core(self):
        from research_app.api import app

        with TestClient(app) as client:
            self.assertEqual(client.post(PATH, json=payload()).status_code, 200)
            self.assertEqual(
                client.post(PATH, json=dict(**payload(), future=100)).status_code, 422
            )
        self.assertEqual(
            endpoint(Request(**payload()))["forecast"], forecast(self.f, [A])
        )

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

    def test_signed_margin(self):
        for d in [[(0.4, -2), (0.6, 3)], [(1.0, 5)]]:
            for actual in (-10, -1, 0, 10):
                self.assertAlmostEqual(loss(d, actual), crps(d, actual))
