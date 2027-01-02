import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v11 import PATH, Request, crps, forecast


def sample():
    return dict(
        history=[[70, 30, 101]] * 5,
        scenarios=[
            [20, 60, 30, "價格", "降價"],
            [50, 70, 30, "其他", "不變"],
            [30, 80, 30, "需求", "追加"],
        ],
    )


class Distribution(TestCase):
    def test_crps(self):
        self.assertAlmostEqual(crps([(0.1, 60), (0.8, 64), (0.1, 68)], 64.5), 0.48)
        self.assertEqual(crps([(1, 60)], 64), 4)
        self.assertAlmostEqual(crps([(0.45, 60), (0.1, 64), (0.45, 68)], 64.5), 1.67)

    def test_accounting(self):
        out = forecast(Request.model_validate(sample()))
        self.assertEqual(out["mean"], 101)
        self.assertEqual(out["above"], 0.3)
        self.assertEqual(out["implicit_core"], 71)

    def test_bad(self):
        for v in (0, 21, True, 20.5):
            d = sample()
            d["scenarios"][0][0] = v
            with self.assertRaises(ValueError):
                Request.model_validate(d)
        for bad in (-1, float("inf"), "12"):
            d = sample()
            d["scenarios"][0][1] = bad
            with self.assertRaises(ValueError):
                Request.model_validate(d)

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
