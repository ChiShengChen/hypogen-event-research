from fastapi.testclient import TestClient

from research_app import brief_refine as br
from research_app import deep_brief as db
from research_app.adapters import AdapterError
from research_app.api import create_app
from research_app.store import Store
from test_deep_brief import Searching, brief

GAP = dict(question="甲公司封裝營收占比是多少？", source="10-Q 附註", metric="封裝營收", period="2026 年第三季", changes="決定影響大小")


class Refining(Searching):
    """The collector's three rounds, then one search per question. ``pages`` are ``(url, summary)`` or an error."""

    def __init__(self, pages, plan=(GAP,)):
        super().__init__(brief(thesis="初稿 [E2]"))
        self.pages, self.plan, self.prompts = list(pages), list(plan), []

    def _generate(self, schema, instruction, data):
        self.prompts.append((schema.__name__, instruction, data))
        if schema is br.GapPlan:
            if isinstance(self.plan, Exception):
                raise self.plan
            return schema(questions=self.plan)
        return schema.model_validate(brief(thesis="第二稿 [E5]") if "draft" in data else self.raw)

    def search(self, schema, instruction, context):
        if "question" not in context:
            return super().search(schema, instruction, context)
        page = self.pages.pop(0)
        if isinstance(page, Exception):
            raise page
        rows = [dict(url=u, published_on="2026-12-01", summary=t) for u, t in page]
        return schema(sources=rows, gaps=["未揭露客戶別"]), [{"results": [{"url": u} for u, _ in page]}]


def ask(tmp_path, engine, **extra):
    body = {"text": "Acme Announces Supply Partnership", "public_domains": ["issuer.test"], **extra}
    return TestClient(create_app(Store(tmp_path / "r.db"), engine)).post("/events/deep", json=body)


def test_gaps_are_searched_and_the_whole_brief_is_rewritten(tmp_path):
    engine = Refining([[("https://issuer.test/10q", "封裝占營收 12%。"), ("https://other.test/x", "網域外")]])
    got = ask(tmp_path, engine).json()
    assert got["brief"]["thesis"] == "第二稿 [E5]" and got["refinement"]["status"] == "rewritten"
    kinds = [name for name, _, _ in engine.prompts]
    assert kinds == ["DeepBrief", "GapPlan", "DeepBrief"]
    _, instruction, data = engine.prompts[2]
    assert instruction == db.PROMPT + br.REVISE_PROMPT and data["draft"]["thesis"] == "初稿 [E2]"
    quotes = {r["id"]: r["quote"] for r in data["evidence"]}
    # Earlier evidence keeps its numbers, so the draft's citations still point at the same text.
    assert quotes[data["new_evidence_ids"][0]] == "封裝占營收 12%。" and len(data["new_evidence_ids"]) == 1
    first = {r["id"]: r["quote"] for r in engine.prompts[0][2]["evidence"]}
    assert all(quotes[k] == v for k, v in first.items())
    assert "缺口補查　已針對初稿的關鍵缺口補查" in got["markdown"] and "（找到 1 筆）" in got["markdown"]


def test_a_filing_already_cited_can_be_read_again_but_repeats_do_not_count(tmp_path):
    engine = Refining([[("https://issuer.test/1", "同一份文件的另一段：封裝占 12%。")]])
    got = ask(tmp_path, engine).json()
    assert got["refinement"]["questions"][0]["sources"][0]["reread"] is True
    assert len({r["id"] for r in got["sources"]}) == len(got["sources"])
    same = Refining([[("https://issuer.test/1", "第 1 份：訂單金額 1.5 億美元。")]])
    kept = ask(tmp_path, same).json()
    assert kept["refinement"]["status"] == "nothing_found" and kept["brief"]["thesis"] == "初稿 [E2]"
    assert kept["refinement"]["questions"][0]["missing"] == ["未揭露客戶別"] and "找不到不代表" in kept["markdown"]


def test_one_failed_question_does_not_lose_the_others(tmp_path):
    engine = Refining([AdapterError("逾時"), [("https://issuer.test/9", "封裝占營收 12%。")]], plan=[GAP, GAP | {"question": "去年同期？"}])
    got = ask(tmp_path, engine).json()
    assert [q["status"] for q in got["refinement"]["questions"]] == ["failed", "found"]
    assert got["refinement"]["status"] == "rewritten" and "（搜尋失敗）" in got["markdown"]


def test_the_draft_survives_every_dead_end(tmp_path):
    for engine, status in ((Refining([], plan=[]), "nothing_to_ask"), (Refining([AdapterError("逾時")]), "failed"), (Refining([[]]), "nothing_found")):
        got = ask(tmp_path, engine).json()
        assert got["refinement"]["status"] == status and got["brief"]["thesis"] == "初稿 [E2]"
    broken = Refining([])
    broken.plan = AdapterError("模型回應無法解析")
    got = ask(tmp_path, broken).json()
    assert got["refinement"]["status"] == "failed" and got["brief"]["thesis"] == "初稿 [E2]"


def test_it_follows_the_public_domains_and_can_be_turned_off(tmp_path):
    engine = Refining([])
    assert ask(tmp_path, engine, refine=False).json()["refinement"] is None
    assert ask(tmp_path, engine, public_domains=[]).json()["refinement"] is None
    assert [n for n, _, _ in engine.prompts] == ["DeepBrief", "DeepBrief"]
    assert ask(tmp_path, engine, public_domains=[], refine=True).status_code == 422
