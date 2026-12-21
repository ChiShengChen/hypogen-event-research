import json
import tempfile
from pathlib import Path
from unittest import TestCase
from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v18 import forecast, project, parse, anchor
from research_app.news_v18_api import PATH, Request, forecast as endpoint
from research.news_v18.trial import packet, read
from research.news_v18.score import interval, energy, independent, mechanism, assessment

A = [[25, 55, 40, 32, "折扣"], [50, 55, 45, 30, "穩定"], [25, 57, 50, 27, "組合"]]


def payload():
    rows = read("releases.json")["BIO"]["rows"][:9]
    return dict(
        sector="實驗室設備",
        quarters=[
            [100 * r[k] / rows[-1]["sales"] for k in ("sales", "cost", "metric")]
            for r in rows
        ],
        replies=[json.dumps(A)] * 2,
    )


class Joint(TestCase):
    def setUp(self):
        self.f = packet(read("releases.json")["BIO"], 8)

    def test_no_future(self):
        r = read("releases.json")["BIO"]
        r["rows"][9:] = []
        self.assertEqual(packet(r, 8), self.f)
        self.assertEqual(
            endpoint(Request(**payload()))["prior"], project(anchor(self.f))
        )

    def test_prior(self):
        a = anchor(self.f)
        self.assertEqual(len(a), 6)
        self.assertAlmostEqual(sum(x[0] for x in a), 1)
        self.assertLess(a[-2][1], min(x[1] for x in a[:4]))
        self.assertGreater(a[-1][1], max(x[1] for x in a[:4]))

    def test_identities(self):
        d = forecast(self.f, [A, A])
        self.assertAlmostEqual(sum(x[0] for x in d["atoms"]), 1)
        for (w, y, c, i), (_, m) in zip(d["atoms"], d["distribution"]["margin"]):
            self.assertAlmostEqual(y * (1 - m / 100), c)
        self.assertAlmostEqual(parse(A)[1][1], 100)

    def test_reject(self):
        for x in [
            None,
            [],
            A[::-1],
            [[25, 55, 40, False, "a"], *A[1:]],
            [[25, 55, 100, 6, "a"], *A[1:]],
            [[25, 55, 40, 0, "a"], *A[1:]],
        ]:
            d = forecast(self.f, [x, A])
            self.assertEqual(d["invalid"], [True, False])
            self.assertAlmostEqual(sum(w for w, *_ in d["ai"]), 1)

    def test_product(self):
        z = [(0.5, (1, 2)), (0.5, (2, 1))]
        self.assertAlmostEqual(energy(z, (1, 2)), 2**0.5 / 4)
        for j in range(2):
            self.assertEqual(sum(p for p, x in independent(z) if x[j] == 1), 0.5)

    def test_interval(self):
        self.assertEqual(interval([(0.5, 1), (0.5, 3)], 5)["score"], 22)

    def test_all_invalid(self):
        ans = {k: [None, None] for k in ("native", "v16", "v17", "v18")}
        d, _, bad, _, old, new = assessment(self.f, ans, "2025-05-01", [[], []], [])
        self.assertTrue(all(all(v) for v in bad.values()))
        self.assertAlmostEqual(
            sum(p * x for p, x in d["v18"]), sum(p * x for p, x in d["prior"])
        )
        self.assertNotIn("v17_energy", mechanism(self.f, new, old, 105, 55, 40))

    def test_core(self):
        from research_app.api import app

        with TestClient(app) as c:
            res = c.post(PATH, json=payload())
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["forecast"]["invalid"], [False, False])
            self.assertEqual(
                c.post(PATH, json=dict(**payload(), future=33)).status_code, 422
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

    def test_strict_settlement(self):
        x = {
            "native": [None, None],
            "v16": [None, None],
            "v17": [None, None],
            "v18": [A, A],
        }
        d, _, _, finite, old, new = assessment(self.f, x, "2025-05-01", [[], []], [])
        from research_app import news_v17 as prev
        from research_app import news_v16 as finite_engine

        h = [prev.settle(old, 110, "2025-05-01")]
        b = [[finite_engine.settle(z, "2025-05-01", 110)] for z in finite]
        for cut, n in (("2025-05-01", 0), ("2025-05-02", 1)):
            _, _, _, v, w, _ = assessment(self.f, x, cut, b, h)
            self.assertTrue(all(y["selection"]["n"] == n for y in v + [w]))

    def test_issuer_disjointness(self):
        firms = read("releases.json")
        self.assertEqual(len(firms), 20)
        self.assertFalse(set(firms).intersection(read("../news_v17/releases.json")))
        for v in (14, 15):
            ids = read(f"../news_v{v}/releases.json")
            self.assertFalse(
                any(
                    str(cik).zfill(10) in f["url"]
                    for cik in ids
                    for f in firms.values()
                )
            )
        for i in range(8, 13):
            self.assertLess(
                max(f["rows"][i]["date"] for f in firms.values()),
                min(f["rows"][i + 1]["date"] for f in firms.values()),
            )
            for f in firms.values():
                for r in f["rows"]:
                    if r["fp"] == "FY":
                        self.assertEqual(
                            r["sales"], r["annual_sales"] - r["prior_sales"]
                        )
                        self.assertLess(r["prior_date"], r["date"])
                    self.assertEqual(r["cost"] + r["gp"], r["sales"])
