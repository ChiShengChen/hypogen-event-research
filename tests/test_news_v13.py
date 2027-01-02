import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v13 import PATH, Request, forecast
from research.news_v13.replay import replay


def filings():
    return [
        dict(date=f"2025-0{i}-01", sales=100, dc=60, cost=40, opex=20,
             profit=40, net=30, inventory=50, receivables=45, guide=100)
        for i in range(1, 8)
    ]


class Generated(TestCase):
    def test_flat(self):
        r = forecast(Request(filings=filings()))
        self.assertAlmostEqual(r["mean"], 100)
        self.assertEqual(sum(x[0] for x in r["raw"]), 100)
        self.assertEqual([x[1:3] for x in r["raw"]], [[60, 40]] * 2)
        self.assertEqual(sorted(sum(r["source_dates"], [])), [f["date"] for f in filings()[1:]])

    def test_small_volatile_sample(self):
        data = filings()[:5]
        data[0]["guide"] = 50
        data[1]["guide"] = 200
        r = forecast(Request(filings=data))
        self.assertEqual(len(r["raw"]), 4)
        self.assertEqual(r["mean"], 112.5)
        self.assertEqual([v["sales"] for v in r["empirical"]], [200, 50, 100, 100])

    def test_no_future(self):
        data = filings()
        original = replay(data)["cases"]
        data[-1].update(sales=120, profit=60)
        updated = replay(data)["cases"]
        self.assertEqual(original[0], updated[0])
        self.assertEqual(original[-1]["paths"], updated[-1]["paths"])
        self.assertNotEqual(original[-1]["scores"], updated[-1]["scores"])

    def test_validation(self):
        for kw in [dict(filings=filings()[::-1]), dict(filings=filings(), scenarios=[])]:
            with self.assertRaises(ValueError):
                Request(**kw)

    def test_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            initialize(root)
            keys = json.loads((root / "onboarding.json").read_text())
            cfg = Settings.model_validate_json((root / "settings.json").read_text())
            with TestClient(create_app(cfg, root / "db"), base_url="http://localhost") as client:
                for role, status in [("reader", 403), ("analyst", 200)]:
                    res = client.post(PATH, json={"filings": filings()},
                                      headers={"Authorization": "Bearer " + keys[role]})
                    self.assertEqual(res.status_code, status)
                self.assertEqual(res.json(), forecast(Request(filings=filings())))
                self.assertEqual(res.headers["cache-control"], "no-store")
