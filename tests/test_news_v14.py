import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient

from research.news_v14.score import integral
from research.news_v14.trial import packet
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v11 import crps
from research_app.news_v14 import hybrid, verify
from research_app.news_v14_api import PATH, Request, forecast

H = [[100, 99, 101]] * 5
ROWS = [[20, 96, "a"], [60, 100, "平均3.99"], [20, 104, "b"]]
RAW = json.dumps(ROWS)


class HybridTest(TestCase):
    def test_checks(self):
        for bad in [[], ROWS[::-1], [[True, 96, "x"], *ROWS[1:]],
                    [[19, 96, "x"], *ROWS[1:]], [[20, float("nan"), "x"], *ROWS[1:]],
                    [[20, 96, ""], *ROWS[1:]]]:
            with self.assertRaises(ValueError):
                verify(bad)
            result = hybrid(H, json.dumps(bad))
            self.assertEqual(result["hybrid"], result["native"])
            self.assertEqual(result["native"], [(1,100)])

    def test_calibration(self):
        result = forecast(Request(history=H, reply=RAW))
        self.assertTrue(result["arithmetic"]["checks"][0]["review"])
        self.assertEqual(result["counts"], [0,4,0])
        self.assertEqual(result["calibrated"], [(.1,96),(.8,100),(.1,104)])
        self.assertAlmostEqual(sum(p for p,x in result["hybrid"]), 1)

    def test_regret_bound(self):
        h = [[98,97,100],[91,92,95],[105,101,102],[102,100,103],H[-1]]
        result = hybrid(h, RAW)
        best = result["search"][result["selected"]]
        self.assertEqual(best["worst"], min(x["worst"] for x in result["search"]))
        def regret(y):
            return integral(result["hybrid"],y) - min(
                integral(result[k],y) for k in ("native","calibrated","empirical"))
        self.assertAlmostEqual(regret(best["witness"]),best["worst"])
        for y in range(50,151):
            self.assertLessEqual(regret(y),best["worst"] + 1e-9)
            self.assertAlmostEqual(integral(result["hybrid"],y),crps(result["hybrid"],y))

    def test_window(self):
        rows = [dict(sales=10+i, lo=11+i, hi=12+i) for i in range(7)]
        initial = packet(rows[:6])
        rows[-1]["sales"] = 999
        rows[0]["lo"] = 700
        self.assertEqual(initial,packet(rows[:6]))
        self.assertEqual(initial[-1][0],100)

    def test_bad_input(self):
        for h in [H[:-1],H[:-1]+[[99,99,101]],H[:-1]+[[100,105,100]]]:
            with self.assertRaises(ValueError):
                Request(history=h,reply=RAW)

    def test_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            initialize(root)
            keys = json.loads((root / "onboarding.json").read_text())
            cfg = Settings.model_validate_json((root / "settings.json").read_text())
            with TestClient(create_app(cfg, root / "db"), base_url="http://localhost") as client:
                for role, status in [("reader",403), ("analyst",200)]:
                    res = client.post(PATH,json=dict(history=H,reply=RAW),
                                      headers={"Authorization":"Bearer "+keys[role]})
                    self.assertEqual(res.status_code,status)
                self.assertEqual(res.headers["cache-control"],"no-store")
                self.assertEqual(res.json()["counts"],[0,4,0])
