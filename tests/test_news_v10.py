import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v10 import PATH, Request, forecast, month

URL = "https://www.twse.com.tw/series"


def packet():
    f = dict(
        code="1111",
        name="甲",
        role="客運",
        channel="ticket",
        revenue_weight=0.75,
        basis="上期客運比重",
        sources=[URL],
        sales={
            month(i): 100.0 * 1.12 ** ((i - 2021 * 12) / 12)
            for i in range(2021 * 12, 2026 * 12 + 11)
        },
        consensus=dict(period="2027Q1", amount_m=630.0, observed="2026-12-20", url=URL),
        market=dict(
            start="2026-11-19",
            end="2026-12-17",
            stock=-5.0,
            index=2.0,
            short_stock=1.0,
            short_index=-1.0,
            source=URL,
        ),
    )
    return dict(
        as_of="2026-12-21",
        question="機票降價？",
        firms=[f],
        samples=[
            dict(name=str(i), value=v, published="2026-12-01", url=URL)
            for i, v in enumerate([-5.0, -2.0, -3.0, 1.0])
        ],
    )


def card(d):
    return forecast(Request.model_validate(d))["cards"][0]


class Outlook(TestCase):
    def test_estimate_and_identity(self):
        c = card(packet())
        self.assertEqual(c["target"], "2027Q1")
        h = c["history"]
        self.assertLess(h["reference"], h["baseline"])
        self.assertEqual(c["driver_pct"], -3.0)
        self.assertAlmostEqual(c["point_m"], h["baseline"] * (1 - 0.03 * 0.75))
        self.assertLess(c["stress_m"][0], c["point_m"])
        self.assertGreater(c["stress_m"][1], c["point_m"])
        e = c["expectation"]
        self.assertAlmostEqual(e["preexisting_m"] + e["news_only_m"], e["gap_m"])
        self.assertAlmostEqual(e["consensus_plus_news_m"], 630 + c["increment_m"])
        self.assertAlmostEqual(c["market"]["implied_m"], h["baseline"] * 0.95 / 1.02)
        self.assertGreater(c["gap_pct"], 0)
        self.assertLess(c["short_gap_pct"], 0)

    def test_abstain_or_explicit(self):
        d = packet()
        d["samples"] = d["samples"][:2]
        self.assertNotIn("point_m", card(d))
        self.assertEqual(card(dict(d, change_pct=-7))["driver_pct"], -7)
        with self.assertRaises(ValueError):
            card(dict(d, change_pct=7))
        d["firms"][0].update(channel="indirect", link="成本降低", check="已鎖價")
        self.assertNotIn("point_m", card(d))
        self.assertAlmostEqual(
            card(d)["hurdle_m"], card(d)["history"]["baseline"] * 0.01
        )

    def test_time_and_scope(self):
        for mutation in (
            lambda d: d["firms"][0]["sales"].pop("2025-01"),
            lambda d: d["firms"][0]["sales"].update({"2026-12": 12.0}),
            lambda d: d["firms"][0]["consensus"].update(period="2027Q2"),
            lambda d: d["firms"][0]["consensus"].update(observed="2026-12-22"),
            lambda d: d["firms"][0]["market"].update(end="2026-12-30"),
            lambda d: d["samples"][0].update(published="2027-01-01"),
            lambda d: d["firms"][0].update(revenue_weight=1.1),
            lambda d: d["samples"].append(d["samples"][0]),
        ):
            x = packet()
            mutation(x)
            with self.assertRaises(ValueError):
                card(x)

    def test_tenant_checks_include_all_external_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "demo"
            initialize(root)
            keys = json.loads((root / "onboarding.json").read_text())
            cfg = Settings.model_validate_json((root / "settings.json").read_text())
            with TestClient(
                create_app(cfg, root / "db"), base_url="http://localhost"
            ) as client:
                for role, status in [("reader", 403), ("analyst", 200)]:
                    headers = dict(Authorization="Bearer " + keys[role])
                    r = client.post(PATH, json=packet(), headers=headers)
                    self.assertEqual(r.status_code, status, r.text[:150])
                self.assertEqual(r.json()["cards"][0], card(packet()))
                self.assertEqual(r.headers["cache-control"], "no-store")
                for key in ("market", "consensus", "sample"):
                    x = packet()
                    ref = x["samples"][0] if key == "sample" else x["firms"][0][key]
                    ref["source" if key == "market" else "url"] = (
                        "https://bad.example/test"
                    )
                    self.assertEqual(
                        client.post(PATH, json=x, headers=headers).status_code, 422
                    )
