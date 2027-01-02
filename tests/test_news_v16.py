import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v14 import midpoint
from research_app.news_v16 import (
    condition,
    forecast,
    ledger,
    menu,
    proposal,
    select,
    settle,
)
from research_app.news_v16_api import PATH, Request, forecast as api, rank_fields
from research.news_v16.trial import packet, read, show
from research.news_v16.score import evaluate, loss

ROWS = [[25, 1, "庫存壓力"], [50, 4, "價格持平"], [25, 8, "毛利改善"]]
ALT = [[20, 1, "下"], [20, 4, "中"], [60, 8, "上"]]


def sample():
    d = read("releases.json")["TXN"]
    return packet(d, 4)


def payload():
    return dict(**sample(), as_of="2024-07-23", reply=ROWS)


class V16(TestCase):
    def test_accounting(self):
        f = sample()
        self.assertAlmostEqual(ledger(70, 0.3)["sales"], 100)
        with self.assertRaises(ValueError):
            ledger(7, 1)
        for choice in menu(f):
            self.assertAlmostEqual(choice["cost"] + choice["gross"], choice["sales"])
            if choice["driver"] == "joint":
                i = choice["source"]
                h = f["history"]
                self.assertAlmostEqual(
                    choice["sales"], midpoint(h[-1]) * h[i][0] / midpoint(h[i - 1])
                )

    def test_no_arbitrary_amounts(self):
        for r in [
            ROWS[::-1],
            ROWS[:2],
            [[10, 1, "x"], *ROWS[1:]],
            [[25, 100.3, "x"], *ROWS[1:]],
            [[25, True, "x"], *ROWS[1:]],
        ]:
            with self.assertRaises(ValueError):
                proposal(sample(), r)
            z = forecast(sample(), r, "2024-07-23", [])
            self.assertEqual(z["final"], z["stat"])

    def test_counterfactual(self):
        f = sample()
        a, b = show(f, "bridge"), show(f, "masked")
        self.assertEqual(a["方案"], b["方案"])
        self.assertIsNone(b["類比"])
        self.assertIsNotNone(a["類比"])
        a["類比"] = None
        a["歷史"][-1][-1] = None
        self.assertEqual(a, b)
        self.assertIsNotNone(f["history"][-1][-1])

    def test_strict_publication(self):
        key = condition(sample())
        r = dict(published="2024-07-23", key=key, gains=[0, -1, -2])
        self.assertEqual(select(key, "2024-07-23", [r] * 10)["n"], 0)
        self.assertEqual(select(key, "2024-07-24", [r] * 10)["weight"], 0)
        self.assertEqual(select(key, "2024-07-24", [r] * 9)["weight"], 0.5)
        positive = dict(r, gains=[0, 0.1, 0.4])
        self.assertEqual(select(key, "2024-07-24", [positive] * 10)["weight"], 1)

    def test_future_input(self):
        d = read("releases.json")["CRM"]
        x = packet(d, 4)
        d["rows"][5].update(sales=1, cost=9999, metric=-12)
        self.assertEqual(x, packet(d, 4))

    def test_independent_arms(self):
        answers = dict(native=[], v15=[], bridge=ROWS, masked=ALT)
        a = evaluate(sample(), answers, "2024-07-23", [])
        b = evaluate(sample(), dict(answers, masked=[], v15=ROWS), "2024-07-23", [])
        self.assertEqual(a[1]["v16"], b[1]["v16"])
        self.assertNotEqual(a[1]["masked"], b[1]["masked"])
        r = settle(a[0], "2024-10-22", 100)
        self.assertAlmostEqual(
            r["gains"][1], loss(a[1]["stat"], 100) - loss(a[1]["half"], 100)
        )

    def test_product(self):
        row = dict(
            name="device",
            units=100,
            unit_price=5,
            unit_cost=2,
            delivered=0.8,
            recognized=0.5,
            discount=0.1,
            evidence="example",
        )
        p = api(Request(**payload(), products=[row]))["products"]
        self.assertAlmostEqual(p["totals"]["sales"], 180)
        self.assertAlmostEqual(p["totals"]["gross"], 100)
        with self.assertRaises(ValueError):
            Request(**payload(), products=[row, row])
        with self.assertRaises(ValueError):
            Request(**payload(), products=[dict(row, recognized=1.1)])

    def test_request(self):
        x = payload()
        for patch in [
            dict(history=x["history"][:4]),
            dict(
                records=[
                    dict(key="stable-similar", gains=[0, 1, 2], published=x["as_of"])
                ]
            ),
            dict(outcome=0),
            dict(history=[[100, 99, 101, 102, 0]] * 5),
        ]:
            with self.assertRaises(ValueError):
                Request(**{**x, **patch})
        r = api(Request(**x, counterfactual=ALT))
        self.assertNotEqual(r["counterfactual"]["full_minus_masked"], 0)

    def test_retrieval_no_peek(self):
        h = sample()["history"]
        a = rank_fields(h, {"A": [1, 2, 3, 4, 5]})
        b = rank_fields(h, {"A": [1, 2, 3, 4, 500]})
        self.assertEqual(a, b)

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
                self.assertEqual(len(r.json()["options"]), 8)

    def test_core_and_strict_ids(self):
        from research_app.api import app

        with TestClient(app) as client:
            self.assertEqual(client.post(PATH, json=payload()).status_code, 200)
            bad = payload()
            bad["reply"] = [[25, True, "x"], *ROWS[1:]]
            self.assertEqual(client.post(PATH, json=bad).status_code, 422)

    def test_historical_ledger_and_dates(self):
        d = read("releases.json")
        self.assertEqual(len(d), 20)
        self.assertEqual(
            len({r["url"] for company in d.values() for r in company["rows"]}), 200
        )
        n = 0
        for company in d.values():
            self.assertEqual(len(company["rows"]), 10)
            for i in range(4, 9):
                f = packet(company, i)
                self.assertEqual(show(f, "native"), show(f, "v15"))
                self.assertEqual(show(f, "masked")["方案"], show(f, "bridge")["方案"])
                api_result = api(Request(**f, as_of=company["rows"][i]["date"]))
                for j, o in enumerate(api_result["options"]):
                    self.assertAlmostEqual(o["cost"] / (1 - o["margin"]), o["sales"])
                    self.assertEqual(j + 1, o["id"])
                    n += 1
        self.assertEqual(n, 800)

    def test_shift_not_current_level(self):
        f = sample()
        prior = menu(f)
        f["history"][-1][-1] *= 3
        self.assertEqual(menu(f), prior)

    def test_same_day_and_later_rejected(self):
        for date in ["2024-07-23", "2024-11-01"]:
            with self.assertRaises(ValueError):
                Request(
                    **payload(),
                    records=[
                        dict(key="stable-distant", published=date, gains=[0, 0.25, 0.5])
                    ]
                )

    def test_first_available_outcome_only(self):
        first = dict(published="2024-07-14", key="stable-distant", gains=[0, 0.5, 1])
        second = dict(published="2024-07-24", key="stable-distant", gains=[0, -3, -6])
        a = select("stable-distant", "2024-07-23", [first] * 10)
        b = select("stable-distant", "2024-07-23", [first] * 10 + [second] * 20)
        self.assertEqual(a, b)
        self.assertEqual(a["weight"], 1)
