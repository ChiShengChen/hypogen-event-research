import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v12 import PATH, Request, calibrate, forecast, prepare


def sample():
    return dict(
        filings=[
            dict(
                date=f"2025-0{i}-01",
                sales=100,
                dc=75,
                cost=40,
                opex=20,
                profit=40,
                net=30,
                inventory=50,
                receivables=45,
                guide=101,
            )
            for i in range(1, 7)
        ],
        scenarios=[[30, 65, 25, "需求", "訂單縮減"], [70, 85, 25, "供給", "交付加速"]],
    )


class Adaptive(TestCase):
    def test_forecast(self):
        x = sample()
        x["past"] = {x["filings"][-2]["date"]: x["scenarios"]}
        r = forecast(Request.model_validate(x))
        self.assertAlmostEqual(r["mean"], 104)
        self.assertAlmostEqual(r["gap"], 3)
        self.assertAlmostEqual(r["above"], 0.7)
        self.assertEqual(r["calibration"]["n"], 1)
        self.assertIsNone(r["trace"]["E"]["receipt"])
        self.assertEqual(len(r["trace"]["F"]), 3)

    def test_bad(self):
        for change in [
            dict(date="2025-01-01"),
            dict(net=float("inf")),
            dict(dc=101),
            dict(cost=60),
        ]:
            d = sample()
            d["filings"][-1].update(change)
            with self.assertRaises(ValueError):
                Request.model_validate(d)
        x = sample()
        for date in ["2025-06-01", "2025-07-01", "2025-01-01"]:
            with self.assertRaises(ValueError):
                Request(**x, past={date: x["scenarios"]})
        with self.assertRaises(ValueError):
            Request(**dict(x, scenarios=x["scenarios"][::-1]))

    def test_selection(self):
        rows = sample()["filings"]
        before = prepare(rows)
        rows[-1]["inventory"] *= 2
        self.assertEqual(prepare(rows)["E"]["value"], before["E"]["value"])

    def test_weights(self):
        rows = sample()["scenarios"]
        self.assertEqual(calibrate(rows, [(rows, 110)] * 3)[1]["temperature"], 1)
        result, fit = calibrate(rows, [(rows, 110)] * 10)
        self.assertGreater(fit["temperature"], 1)
        self.assertAlmostEqual(sum(x[0] for x in result), 100)
        self.assertEqual(rows[0][0], 30)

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
                    res = client.post(
                        PATH,
                        json=sample(),
                        headers={"Authorization": "Bearer " + keys[role]},
                    )
                    self.assertEqual(res.status_code, status)
                self.assertEqual(res.json(), forecast(Request.model_validate(sample())))
                self.assertEqual(res.headers["cache-control"], "no-store")
