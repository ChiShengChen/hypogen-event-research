import json
from pathlib import Path
import tempfile
from unittest import TestCase
from fastapi.testclient import TestClient
from research_app.news_v7 import OpenQuestion,prepare,PATH
from research_app.analyst_core import AnalystRequest
from research_app.desk.server import initialize,Settings,create_app
from research.hypogen2.analyst_v2.panel import Panel,NAMES


def sample(period="2026Q3"):
    panel=Panel()
    return OpenQuestion(question="手機滯銷可能影響誰？",universe=[
        AnalystRequest(packet=panel.packet(c,period,2)) for c in sorted(NAMES)])


class OpenTest(TestCase):
    def test_accounting_and_counterexamples(self):
        req=sample()
        r=prepare(req)
        self.assertEqual(len(r["candidates"]),6)
        for c,a in zip(r["candidates"],req.universe):
            self.assertAlmostEqual(c["remaining_m"]+c["reported_m"],c["point"][0],places=4)
            self.assertAlmostEqual(sum(c["bridge"]["terms"].values()),c["point"][2]-c["previous"][2],places=4)
            self.assertEqual(len(c["drivers"]),5)
            self.assertGreater(c["worlds"]["support"],1)
            self.assertTrue(c["worlds"]["counterexample"])
            self.assertTrue(c["checks"] and c["next_question"] and c["claims"])
            self.assertIn(a.packet.quarters[-1].source,c["sources"])

    def test_mixed_cutoff_or_future(self):
        req=sample()
        for u in ([req.universe[0]]*2,[req.universe[0],sample("2026Q2").universe[1]]):
            with self.assertRaises(ValueError):
                OpenQuestion(question="誰受影響？",universe=u)
        obj=req.model_dump(mode="json")
        obj["universe"][0]["packet"]["quarters"][-1]["published"]="2026-11-01"
        with self.assertRaises(ValueError):
            OpenQuestion.model_validate(obj)

    def test_desk_roles_and_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"desk"
            initialize(p)
            keys=json.loads((p/"onboarding.json").read_text())
            cfg=Settings.model_validate_json((p/"settings.json").read_text())
            with TestClient(create_app(cfg,p/"db"),base_url="http://localhost") as client:
                for role,status in (("reader",403),("analyst",200)):
                    req=sample()
                    res=client.post(PATH,json=req.model_dump(mode="json"),headers={"Authorization":"Bearer "+keys[role]})
                    self.assertEqual(res.status_code,status,res.text[:150])
                self.assertEqual(res.json(),json.loads(json.dumps(prepare(req))))
                self.assertEqual(res.headers["cache-control"],"no-store")
