import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v8 import PATH, Request, forecast, quarter


def sample():
    periods = [quarter(2025 * 4 + i) for i in range(7)]
    actor = {
        "code": "X1",
        "name": "食品",
        "role": "原料進口商",
        "mode": "inventory",
        "driver": "USDTWD",
        "path": ["外幣採購", "存貨轉入成本"],
        "rival": "售價下調",
        "observe": "進貨單價",
        "sources": ["https://www.twse.com.tw/reports"],
        "income": {q: [100, 30, 10] for q in periods},
        "inventory_days": {periods[-1]: 45},
        "local": {"share_pct": 60, "pp_per_pct": [0.1, 0.2], "published": "2026-11-10"},
    }
    return {
        "question": "若台幣升值5%？",
        "driver": "USDTWD",
        "event": "台幣升值",
        "change_pct": -5,
        "panel": {"as_of": "2026-12-21", "actors": [actor]},
    }


def run_case(data):
    return forecast(Request.model_validate(data))


class Future(TestCase):
    def test_timing_and_accounting(self):
        for timing, expected, later in (
            ("step", 0.225, 0.45),
            ("gradual", 0.05625, 0.39375),
        ):
            r = run_case(dict(sample(), timing=timing))
            self.assertEqual((r["last_reported"], r["target"]), ("2026Q3", "2027Q1"))
            c = r["cards"][0]
            self.assertIn("原料進口商", c["thesis"])
            self.assertAlmostEqual(c["increment"]["margin"], expected)
            f = c["details"]["followup"]
            self.assertAlmostEqual(f["increment_pp"], later)
            self.assertAlmostEqual(f["concession_local_pct"], later / 0.6)
            self.assertAlmostEqual(f["gross_after_local_cut_m"]["0.75"], later - 0.45)
            self.assertEqual(f["period"], "2027Q2")
            self.assertAlmostEqual(
                c["event"]["revenue"] - c["event"]["cogs"] - c["event"]["opex"],
                c["event"]["operating"],
            )
            self.assertEqual(c["test"]["prefer_event_if"], "above")
            self.assertAlmostEqual(
                sum(c["details"]["bridge"]["terms"].values()), expected
            )

    def test_controls(self):
        zero = run_case(dict(sample(), change_pct=0))["cards"][0]
        self.assertEqual(zero["status"], "no_contrast")
        self.assertEqual(zero["baseline"], zero["event"])
        down = run_case(dict(sample(), change_pct=5))["cards"][0]
        self.assertAlmostEqual(down["increment"]["margin"], -0.225)
        self.assertEqual(down["test"]["prefer_event_if"], "below")
        no = run_case(dict(sample(), driver="OTHER"))
        self.assertTrue(no["missing"])
        self.assertEqual(no["status"], "needs_evidence")

    def test_new_line(self):
        d = sample()
        a = d["panel"]["actors"][0]
        del a["local"]
        a["mode"] = "line"
        d["driver"] = a["driver"] = "COLLECTION_DAYS"
        d.update(question="收款天數縮短？", event="收款天數下降")
        a.update(
            path=["收款加快", "期末未收款項下降"],
            role="提供賒銷的供應商",
            line={
                "name": "應收帳款",
                "unit": "百萬元",
                "change": 10,
                "response": 8,
                "published": "2026-11-11",
                "history": {q: 80 for q in a["income"]},
            },
        )
        del a["income"]
        c = run_case(d)["cards"][0]
        self.assertEqual(c["event"], {"account": 76})
        self.assertIn("應收帳款", c["thesis"])

    def test_provenance_and_period(self):
        for change in ("late", "url", "gap", "duplicate", "margin", "unclosed"):
            d = sample()
            a = d["panel"]["actors"][0]
            if change == "late":
                a["local"]["published"] = "2026-12-22"
            elif change == "url":
                a["sources"] = ["http://example.com"]
            elif change == "gap":
                del a["income"]["2025Q3"]
            elif change == "duplicate":
                d["panel"]["actors"].append(a)
            elif change == "margin":
                a["margins"] = {"2026Q3": [20, 10]}
            else:
                a["income"]["2026Q4"] = [100, 30, 10]
            with self.assertRaises(ValueError, msg=change):
                run_case(d)

    def test_desk_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "desk"
            initialize(p)
            keys = json.loads((p / "onboarding.json").read_text())
            cfg = Settings.model_validate_json((p / "settings.json").read_text())
            with TestClient(
                create_app(cfg, p / "db"), base_url="http://localhost"
            ) as client:
                for role, status in (("reader", 403), ("analyst", 200)):
                    headers = {"Authorization": "Bearer " + keys[role]}
                    res = client.post(PATH, json=sample(), headers=headers)
                    self.assertEqual(res.status_code, status, res.text[:150])
                self.assertEqual(res.json(), json.loads(json.dumps(run_case(sample()))))
                self.assertEqual(res.headers["cache-control"], "no-store")
                d = sample()
                d["panel"]["actors"][0]["sources"] = ["https://example.org/private"]
                self.assertEqual(
                    client.post(PATH, json=d, headers=headers).status_code, 422
                )
