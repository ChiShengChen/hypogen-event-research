import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v9 import PATH, Request, forecast, shock


def packet():
    books = []
    for link in ["https://www.twse.com.tw/abc", "https://news.cnyes.com/123"]:
        stamp = {"url": link, "published": "2026-05-12"}
        books.append(
            {
                "code": "1234",
                "period": "2026Q1",
                "observed": [link],
                "sales": dict(number=1000, **stamp),
                "cogs": dict(number=600, **stamp),
                "exposure": dict(
                    number=25,
                    component="航空燃油",
                    unit="percent",
                    basis="cogs",
                    period="2026Q1",
                    scope="consolidated",
                    **stamp,
                ),
            }
        )
    actor = {
        "name": "測試",
        "code": "1234",
        "url": link,
        "role": "旅客運輸",
        "path": "燃油變便宜",
        "rival": "票價折讓",
        "test": "核對附加費",
        "books": books,
    }
    return {
        "question": "航空燃油跌20%，誰受惠",
        "mechanism": "input_price",
        "factor": "油價",
        "change": -20,
        "segment": "航空燃油",
        "as_of": "2026-12-21",
        "candidates": [actor],
        "observed": [link],
    }


def score(d):
    return forecast(Request.model_validate(d))["cards"][0]


class Hypotheses(TestCase):
    def test_cost_and_threshold(self):
        c = score(packet())
        self.assertEqual(c["target"], "2027Q1")
        self.assertEqual(c["event_m"], 430)
        self.assertEqual(c["cost_m"]["event"], 570)
        self.assertEqual(c["offset_sales_pct"], 3)
        self.assertEqual(c["transmission"][2]["range_m"], [415, 415])
        self.assertEqual(c["gross_margin_pct"]["event"], 43)
        self.assertEqual(c["baseline_m"], 400)

    def test_conflicts(self):
        for field, value in (
            ("number", 21),
            ("period", "2025Q4"),
            ("published", "2027-02-21"),
            ("scope", "parent"),
            ("component", "代工"),
            ("basis", "revenue"),
        ):
            d = packet()
            d["candidates"][0]["books"][0]["exposure"][field] = value
            self.assertNotIn("event_m", score(d), field)
        d = packet()
        d["candidates"][0]["books"] *= 2
        d["candidates"][0]["books"] = d["candidates"][0]["books"][::2]
        self.assertNotIn("event_m", score(d))

    def test_strict_inputs(self):
        for key, val in (("code", "2345"), ("observed", [])):
            d = packet()
            d["candidates"][0]["books"][0][key] = val
            with self.assertRaises(ValueError):
                score(d)
        for x in ({"change": 20}, {"question": "跌 3%"}, {"event_m": 4}):
            with self.assertRaises(ValueError):
                score(dict(packet(), **x))
        self.assertIsNone(shock("沒有漲5%", 5))
        self.assertIsNone(shock("跌5%後漲10%", 10))
        self.assertEqual(shock("減少 １０％", -10), -10)

    def test_parent_line(self):
        d = dict(
            packet(),
            mechanism="sale_price",
            segment="運費",
            factor="運費",
            question="運費下跌20%",
        )
        for b in d["candidates"][0]["books"]:
            b["exposure"].update(
                number=500,
                scope="parent",
                unit="million",
                basis="revenue",
                component="運費收入",
            )
        c = score(d)
        self.assertEqual(c["scope"], "parent")
        self.assertEqual(c["baseline_m"], 500)
        self.assertEqual(c["event_m"], 400)
        self.assertNotIn("share_pct", c)
        self.assertAlmostEqual(c["offset_pct"], 25)

    def test_nested_bounds(self):
        d = dict(
            packet(),
            mechanism="volume",
            segment="新產品設備",
            factor="出貨量",
            question="出貨量減少20%",
        )
        for b in d["candidates"][0]["books"]:
            e = b["exposure"]
            e.update(
                number=40,
                high=80,
                basis="revenue",
                component="新產品設備",
                within={
                    "low": 50,
                    "high": 100,
                    "url": e["url"],
                    "published": e["published"],
                    "parent": "設備",
                },
            )
        c = score(d)
        self.assertEqual(c["status"], "interval")
        self.assertNotIn("event_m", c)
        self.assertEqual(c["event_range_m"], [840, 960])
        self.assertEqual(c["transmission"][2]["range_m"], [920, 980])
        e["within"]["published"] = "2027-03-12"
        self.assertEqual(score(d)["status"], "needs_evidence")
        e["within"]["low"] = 101
        with self.assertRaises(ValueError):
            score(d)

    def test_unsized(self):
        c = score(dict(packet(), change=None, question="油價會跌嗎？"))
        self.assertEqual(c["unit_sensitivity_m"], [1.5, 1.5])
        self.assertNotIn("event_m", c)
        self.assertEqual(c["status"], "needs_evidence")

    def test_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "desk"
            initialize(folder)
            keys = json.loads((folder / "onboarding.json").read_text())
            cfg = Settings.model_validate_json((folder / "settings.json").read_text())
            with TestClient(
                create_app(cfg, folder / "db"), base_url="http://localhost"
            ) as client:
                for role, status in (("reader", 403), ("analyst", 200)):
                    headers = {"Authorization": "Bearer " + keys[role]}
                    res = client.post(PATH, json=packet(), headers=headers)
                    self.assertEqual(res.status_code, status, res.text[:120])
                self.assertEqual(res.headers["cache-control"], "no-store")
                self.assertEqual(res.json()["cards"][0], score(packet()))
                d = packet()
                d["observed"].append("https://bad.example/unknown")
                self.assertEqual(
                    client.post(PATH, json=d, headers=headers).status_code, 422
                )
