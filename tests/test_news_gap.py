import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from research_app.desk.server import Settings, initialize, create_app
from research_app.news_gap import News, analyze, PATH, parse_article


class NewsTest(unittest.TestCase):
    def setUp(self):
        self.data = dict(code="1234", fy=2026, n=10, eps=11, prior=10,
            source="https://news.cnyes.com/news/id/1234567",
            published="2026-10-15T15:00:00+08:00", received="2026-10-15T16:00:00+08:00",
            as_of="2026-10-16T14:00:00+08:00",
            closes=[dict(day=f"2026-10-{i:02}",issuer=100,taiex=20000)
                    for i in (7,8,12,13,14,15,16)])

    def test_gap(self):
        self.assertEqual(analyze(News(**self.data))["direction"],1)
        self.data["closes"][-1]["issuer"]=111
        self.assertEqual(analyze(News(**self.data))["direction"],0)

    def test_boundaries(self):
        for invalid in (dict(fy=2025),dict(received="2026-10-16T16:00:00+08:00"),
                        dict(as_of="2026-10-16T11:00:00+08:00"),dict(excess=1),
                        dict(prior=0),dict(n=1),dict(source="https://example.org/")):
            with self.assertRaises(ValueError):
                News(**(self.data|invalid))

    def test_parse(self):
        text="共10位分析師對甲公司(1234-TW)做出2026年EPS預估：中位數由10元上修至11元。"
        self.assertEqual(parse_article(text)["eps"],11)
        for invalid in [text+text,text.replace("上修","下修"),"只有標題"]:
            with self.assertRaises(ValueError):
                parse_article(invalid)

    def test_desk(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"desk"
            initialize(p)
            config=Settings.model_validate_json((p/"settings.json").read_text())
            keys=json.loads((p/"onboarding.json").read_text())
            with TestClient(create_app(config,p/"db"),base_url="http://localhost") as client:
                self.assertEqual(client.post(PATH,json=self.data).status_code,401)
                for role, status in (("reader",403),("analyst",200)):
                    response=client.post(PATH,json=self.data,headers={"Authorization":"Bearer "+keys[role]})
                    self.assertEqual(response.status_code,status)
                self.assertEqual(response.json(),analyze(News(**self.data)))

    def test_revaluation_and_conflict(self):
        from research_app.news_gap import diagnose
        self.data["closes"][-1]["issuer"] = 99
        diag = diagnose(News(**self.data))
        self.assertEqual(diag["agreement"], -1)
        self.assertAlmostEqual(diag["relative_pe_change"], -.10)
        self.assertEqual(diag["baseline"]["direction"], 1)
        self.assertEqual(diag["reaction_direction"], -1)
        self.assertNotIn("excess", diag)

    def test_mechanism_routes(self):
        from research_app.news_gap import route
        for values, expected in [
            ((.05,0,.02), ("under",1)),
            ((-.05,0,-.02), ("under",-1)),
            ((.02,0,.05), ("over",-1)),
            ((-.02,0,-.05), ("over",1)),
            ((.02,0,-.05), ("rerating",-1)),
            ((.02,.06,-.01), ("lag",0)),
            ((.02,0,.02), ("unknown",0)),
            ((.001,0,-.05), ("unknown",0)),
            ((.03,0,.001), ("unknown",0)),
        ]:
            with self.subTest(values=values):
                self.assertEqual(route(*values)[:2],expected)

    def test_mechanism_access(self):
        from research_app.news_gap import MECHANISM_PATH, mechanism
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"desk"
            initialize(p)
            config=Settings.model_validate_json((p/"settings.json").read_text())
            keys=json.loads((p/"onboarding.json").read_text())
            with TestClient(create_app(config,p/"db"),base_url="http://localhost") as client:
                for role, status in (("reader",403),("analyst",200)):
                    auth={"Authorization":"Bearer "+keys[role]}
                    response=client.post(MECHANISM_PATH,json=self.data,headers=auth)
                    self.assertEqual(response.status_code,status)
                self.assertEqual(response.json(),mechanism(News(**self.data)))
                self.assertEqual(client.post(MECHANISM_PATH,json=self.data|{"outcome":1},
                                             headers=auth).status_code,422)

    def test_v4_context(self):
        from research_app.news_v4 import Context, rank
        ctx=dict(news=self.data,volatility=.02,peers=0)
        self.assertIsNone(rank(Context(**ctx))["premium"])
        for extra in (dict(volatility=0),dict(flow=.05,flow_through="2026-10-16"),
                      dict(peers=1,peer_pe=12,peer_through="2026-10-16"),
                      dict(peers=3,peer_pe=12,peer_through="2026-10-17")):
            with self.assertRaises(ValueError):
                Context(**(ctx|extra))

    def test_v5_safety_and_intervention(self):
        from research_app.news_v5 import Request, arbitrate
        self.data["closes"][-1]["issuer"]=101
        ctx=dict(news=self.data,volatility=.02,peers=0,flow=.05,flow_through="2026-10-15")
        history=[dict(key=str(50000+i),code="3456",exit="2026-10-14",kind="under",
                      large=False,raw=-1,rule=1,excess=.045) for i in range(12)]
        def decide(h):
            return arbitrate(Request(context=ctx,raw=-1,history=h))
        self.assertEqual(decide(history[:5])["action"],"cold")
        self.assertEqual(decide(history[:8])["action"],"veto")
        self.assertEqual(decide(history)["action"],"flip")
        for invalid in [history[:1]*2,[history[0]|{"exit":"2026-10-15"}],
                        [history[0]|{"code":"1234"}]]:
            with self.assertRaises(ValueError):
                decide(invalid)
