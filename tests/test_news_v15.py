import json
import tempfile
from pathlib import Path
from unittest import TestCase

from fastapi.testclient import TestClient

from research.news_v15.trial import facts, read, MECHANISM, TASK, TERMS
from research.news_v15.score import grams, predict, summary
from research_app.desk.server import Settings, create_app, initialize
from research_app.news_v14 import hybrid
from research_app.news_v15 import regime, route
from research_app.news_v15_api import PATH, Request, forecast

FLAT = [[100.,99.,101.]]*5
SHIFT = FLAT[:3]+[[100.,90.,92.],FLAT[-1]]
ROWS = [[25,96,"庫存增加，若回落則推翻"],[50,100,"毛利持平，若下降則失效"],[25,104,"美洲增長"]]
RAW = json.dumps(ROWS)
TERMS_TEST = ["庫存","毛利","美洲"]


def sample():
    return dict(history=FLAT,sector="運動服飾",metrics={"庫存":[23.,25.],"毛利額":[30.,28.]},
                note="美洲門市業績持平",reply=RAW)


class V15(TestCase):
    def test_alert(self):
        self.assertFalse(regime(FLAT)["alert"])
        self.assertTrue(regime(SHIFT)["alert"])
        seasonal = [[100,150,150],[150,100,100],[100,150,150],[150,100,100],FLAT[-1]]
        self.assertFalse(regime(seasonal)["alert"])

    def test_mix(self):
        for h,w in [(FLAT,.25),(SHIFT,.5)]:
            z = route(h,RAW,TERMS_TEST)
            self.assertEqual(z["ai_weight"],w)
            self.assertAlmostEqual(sum(p for p,x in z["v15"]),1.)
            self.assertEqual(z["empirical"],hybrid(h,RAW)["empirical"])
            self.assertEqual(z["statistical"][-1][0],.25 if w==.25 else .45)

    def test_reject(self):
        for reply,terms in [("broken",TERMS_TEST),(RAW,[]),(RAW,["庫存"]),
                            (json.dumps([[p,x+50,t] for p,x,t in ROWS]),TERMS_TEST)]:
            z = route(SHIFT,reply,terms)
            self.assertEqual(z["ai_weight"],0)
            self.assertEqual(z["v15"],z["statistical"])

    def test_lookahead(self):
        data = read("releases.json")["723125"]
        f = facts(data[:5])
        data[5]["sales"] *= 10
        data[5]["note"] = "future"
        self.assertEqual(f,facts(data[:5]))
        self.assertNotIn("future",json.dumps(f))

    def test_prompt_parity(self):
        for rows in read("releases.json").values():
            for i in range(4,9):
                f = facts(rows[:i+1])
                r = Request(history=f["歷史"],sector=f["產業"],metrics=f["營運"],note=f["摘要"])
                self.assertEqual(forecast(r)["prompt"],TASK+MECHANISM+"\n"+
                                 json.dumps(f,ensure_ascii=False,separators=(",",":")))
                r.reply = RAW
                self.assertEqual(forecast(r)["v15"],route(f["歷史"],RAW,TERMS[f["產業"]].split())["v15"])

    def test_no_masked_influence(self):
        f = facts(read("releases.json")["1397187"][:5])
        a = predict(f,dict(native=RAW,proposal=RAW,masked=RAW))
        b = predict(f,dict(native="bad",proposal=RAW,masked="bad"))
        self.assertEqual(a["distributions"]["v15"],b["distributions"]["v15"])
        self.assertEqual(a["distributions"]["v14"],hybrid(f["歷史"],RAW)["hybrid"])

    def test_diagnostic(self):
        self.assertEqual(grams("毛利下降10.3%！"),grams("毛利下降20%"))
        self.assertIsNone(summary([]))

    def test_schema(self):
        for patch in [dict(history=FLAT[:4]),dict(history=FLAT[:4]+[[98,99,101]]),
                      dict(history=FLAT[:4]+[[100,101,99]]),dict(metrics={"x":[1,float("inf")]}),
                      dict(outcome=99)]:
            with self.assertRaises(ValueError):
                Request(**{**sample(),**patch})

    def test_desk(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/"demo"
            initialize(root)
            keys = json.loads((root/"onboarding.json").read_text())
            cfg = Settings.model_validate_json((root/"settings.json").read_text())
            with TestClient(create_app(cfg,root/"db"),base_url="http://localhost") as client:
                for role,status in [("reader",403),("analyst",200)]:
                    res = client.post(PATH,json=sample(),headers={"Authorization":"Bearer "+keys[role]})
                    self.assertEqual(res.status_code,status)
                self.assertEqual(res.headers["cache-control"],"no-store")
                self.assertEqual(res.json()["ai_weight"],.25)
