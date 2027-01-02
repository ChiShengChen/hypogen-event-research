import json
from pathlib import Path
import tempfile
from unittest import TestCase
from fastapi.testclient import TestClient
from research_app.news_v6 import Event,packet,prompt,parse,PATH
from research_app.desk.server import initialize, Settings, create_app


def example():
    a=dict(key="1234567",code="2330",published="2026-08-06T13:00:00+08:00",
           text="台積電假設案例，新增訂單仍待確認，供應商認證尚未完成。"*3)
    return dict(current=a,previous=[a|dict(key="1234566",published="2026-07-01T10:00:00+08:00")],
                market=dict(pre_day="2026-08-05",close_day="2026-08-07",runup=.04,reaction=-.04,
                            volatility=.02,peer_runup=0,peer_reaction=.01,eps=20,known="2026-06-01T15:00:00+08:00"))


class Story(TestCase):
    def test_equal_visible_budget_and_pricing(self):
        b=packet(Event(**example()))
        p=b["payload"]
        self.assertEqual(b["memory"],["1234566"])
        self.assertNotIn("台積電",p["本文"])
        self.assertEqual(p["固定相對倍數所需EPS"],20)
        self.assertGreater(p["估值倍數變化與所需獲利變化百分比"]["-5"],0)
        self.assertEqual(len(prompt(p,"raw").encode()),len(prompt(p,"v6").encode()))
        self.assertEqual(parse("+0|甲|乙|丙|丁"),[1,0])
        with self.assertRaises(ValueError):
            parse("+0|甲|乙|丙|"+"丁"*180)

    def test_reject_leakage(self):
        a=example()
        for bad in (dict(previous=[a["current"]]),dict(previous=[a["previous"][0]|{"code":"2303"}]),
                    dict(market=a["market"]|{"pre_day":"2026-08-06"}),
                    dict(market=a["market"]|{"known":"2026-08-07T12:00:00+08:00"}),
                    dict(outcome=0)):
            with self.assertRaises(ValueError):
                Event(**(a|bad))

    def test_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"desk"
            initialize(p)
            keys=json.loads((p/"onboarding.json").read_text())
            cfg=Settings.model_validate_json((p/"settings.json").read_text())
            with TestClient(create_app(cfg,p/"db"),base_url="http://localhost") as client:
                for role,status in (("reader",403),("analyst",200)):
                    reply=client.post(PATH,json=example(),headers={"Authorization":"Bearer "+keys[role]})
                    self.assertEqual(reply.status_code,status)
                self.assertEqual(reply.json(),packet(Event(**example())))
