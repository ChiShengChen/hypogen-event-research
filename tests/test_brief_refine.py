from fastapi.testclient import TestClient

from research_app import brief_refine as br
from research_app import deep_brief as db
from research_app import tw_open_data
from research_app.adapters import AdapterError
from research_app.api import create_app
from research_app.discovery import KNOWN
from research_app.store import Store
from test_deep_brief import Searching, brief
from test_tw_open_data import Site

GAP = dict(question="甲公司封裝營收占比是多少？", source="10-Q 附註", metric="封裝營收", period="2026 年第三季", changes="決定影響大小")


def page(url, text, covers=None, read=True, headline=None):
    return dict(url=url, published_on=None if covers else "2026-12-01", covers=covers, summary=text, read=read, headline=headline)


class Refining(Searching):
    """The collector's three rounds, then the searches for the questions.

    ``pages`` holds one entry per search: an error, or rows of ``(url, summary)`` with a period as third item when the
    page shows no date. Rows of ``page`` may be unread. What was read settles the question, unless the entry is
    ``(rows, answer, complete)``.
    """

    def __init__(self, pages, plan=(GAP,), challenge=()):
        super().__init__(brief(thesis="初稿 [E2]"))
        self.pages, self.plan, self.challenge, self.prompts, self.lookups = list(pages), plan, challenge, [], []

    def _generate(self, schema, instruction, data):
        self.prompts.append((schema.__name__, instruction, data))
        if schema is br.GapPlan:
            plan = self.challenge if instruction == br.CHALLENGE_PROMPT else self.plan
            if isinstance(plan, Exception):
                raise plan
            return schema(questions=plan)
        return schema.model_validate(brief(thesis="第二稿 [E5]") if "draft" in data else self.raw)

    def search(self, schema, instruction, context):
        if "question" not in context:
            return super().search(schema, instruction, context)
        self.lookups.append((instruction, context))
        found = self.pages.pop(0)
        if isinstance(found, Exception):
            raise found
        found, *said = found if isinstance(found, tuple) else (found,)
        rows = [row if isinstance(row, dict) else page(*row) for row in found]
        answer, complete = said or (rows[0]["summary"] if rows and rows[0]["read"] else None, True)
        return schema(sources=rows, gaps=["未揭露客戶別"], answer=answer, complete=complete), [{"results": [{"url": row["url"]} for row in rows]}]


def ask(tmp_path, engine, **extra):
    body = {"text": "Acme Announces Supply Partnership", "public_domains": ["issuer.test"], **extra}
    return TestClient(create_app(Store(tmp_path / "r.db"), engine)).post("/events/deep", json=body)


def test_gaps_are_searched_and_the_whole_brief_is_rewritten(tmp_path):
    engine = Refining([[("https://issuer.test/10q", "封裝占營收 12%。"), ("https://other.test/x", "網域外")]])
    got = ask(tmp_path, engine).json()
    assert got["brief"]["thesis"] == "第二稿 [E5]" and got["refinement"]["status"] == "rewritten"
    kinds = [name for name, _, _ in engine.prompts]
    assert kinds == ["DeepBrief", "GapPlan", "GapPlan", "DeepBrief"]
    _, instruction, data = engine.prompts[-1]
    assert instruction == db.PROMPT + br.REVISE_PROMPT and data["draft"]["thesis"] == "初稿 [E2]"
    quotes = {r["id"]: r["quote"] for r in data["evidence"]}
    # Earlier evidence keeps its numbers, so the draft's citations still point at the same text.
    assert quotes[data["new_evidence_ids"][0]] == "封裝占營收 12%。" and len(data["new_evidence_ids"]) == 1
    first = {r["id"]: r["quote"] for r in engine.prompts[0][2]["evidence"]}
    assert all(quotes[k] == v for k, v in first.items())
    assert "缺口補查　已針對初稿的關鍵缺口補查，並用新資料重寫。共 1 題：查到 1 題。明細在文末。" in got["markdown"]
    assert got["markdown"].index("## 程式核對") < got["markdown"].index("## 補查紀錄") < got["markdown"].index("## 資料來源") and "（查到，讀了 1 份）\n  - 封裝占營收 12%。" in got["markdown"]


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


def test_the_other_side_asks_too_and_does_not_repeat_what_is_already_asked(tmp_path):
    doubt = GAP | {"question": "甲公司封裝線目前的稼動率？"}
    engine = Refining([[("https://issuer.test/8", "封裝占營收 12%。")], [("https://issuer.test/9", "封裝線稼動率 76%。")]], challenge=[doubt])
    got = ask(tmp_path, engine).json()
    plans = [(instruction, data) for name, instruction, data in engine.prompts if name == "GapPlan"]
    assert [p[0] for p in plans] == [br.PLAN_PROMPT, br.CHALLENGE_PROMPT] and plans[1][1]["asked"] == [GAP["question"]]
    assert [(q["side"], q["status"]) for q in got["refinement"]["questions"]] == [("size", "found"), ("challenge", "found")]
    quotes = {r["id"]: r["quote"] for r in engine.prompts[-1][2]["evidence"]}
    assert [quotes[i] for i in engine.prompts[-1][2]["new_evidence_ids"]] == ["封裝占營收 12%。", "封裝線稼動率 76%。"]
    assert "- 反方查核　甲公司封裝線目前的稼動率？（查到，讀了 1 份）\n  - 封裝線稼動率 76%。" in got["markdown"]


def test_the_latest_quarter_of_a_taiwanese_company_is_always_looked_up(tmp_path, monkeypatch):
    monkeypatch.setattr(tw_open_data, "reader", Site)
    report, planned = [("https://issuer.test/q3", "第三季營收 1.2 兆元，毛利率 67%。", "2026 年第三季")], [("https://issuer.test/9", "封裝占營收 12%。")]
    engine = Refining([planned, report])
    got = ask(tmp_path, engine, ticker="2330").json()
    first, last = got["refinement"]["questions"]
    assert (first["side"], last["side"], last["status"]) == ("size", "quarter", "found") and last["question"].startswith("台積電（2330）2026 年第三季單季")
    assert "- 固定追問　台積電（2330）" in got["markdown"] and engine.prompts[-1][2]["evidence"][-1]["quote"].endswith("毛利率 67%。")
    # Only this question comes with the files at hand, the official tables left out. The planner is not told of it.
    (plain, before), (instruction, context) = engine.lookups
    assert "known_documents" not in before and instruction == plain + KNOWN
    assert [row["url"] for row in context["known_documents"]] == [f"https://issuer.test/{n}" for n in (1, 2, 3)]
    assert all("單季" not in str(data.get("asked")) for name, _, data in engine.prompts if name == "GapPlan")
    alone = ask(tmp_path, Refining([report], plan=[]), ticker="2330").json()
    assert alone["refinement"]["status"] == "rewritten" and [q["side"] for q in alone["refinement"]["questions"]] == ["quarter"]


def test_either_side_alone_is_enough_to_go_on(tmp_path):
    page, late = [("https://issuer.test/9", "封裝線稼動率 76%。")], AdapterError("逾時")
    for plan, challenge, side in (([GAP], late, "size"), ([], [GAP], "challenge"), (late, [GAP], "challenge")):
        got = ask(tmp_path, Refining([page], plan=plan, challenge=challenge)).json()
        assert got["refinement"]["status"] == "rewritten" and [q["side"] for q in got["refinement"]["questions"]] == [side]
    got = ask(tmp_path, Refining([], plan=[], challenge=late)).json()
    assert got["refinement"]["status"] == "failed" and got["refinement"]["problem"] == "逾時"


def test_a_page_without_a_date_is_used_and_never_shown_as_current(tmp_path):
    engine = Refining([[("https://issuer.test/annual", "營收 80 億元，現金 21 億元。", "2025 年度")]])
    got = ask(tmp_path, engine).json()
    assert got["refinement"]["questions"][0]["sources"] == [{"url": "https://issuer.test/annual", "published_on": None, "reread": False, "title_only": False}]
    assert engine.prompts[0][1] == db.PROMPT  # The first three pages are dated.
    _, instruction, data = engine.prompts[-1]
    assert instruction == db.PROMPT + br.REVISE_PROMPT + db.UNDATED
    row = next(r for r in data["evidence"] if r["id"] == data["new_evidence_ids"][0])
    assert row["quote"] == "〔文件未標示發布日期，內容期間：2025 年度〕營收 80 億元，現金 21 億元。" and row["published_at"] is None
    assert all(r["published_at"] for r in data["evidence"] if r is not row)
    assert f"[{row['id']}] https://issuer.test/annual（日期不明，搜尋摘要，須回查原文）" in got["markdown"]
    assert next(s for s in got["sources"] if s["id"] == row["id"])["published_at"] is None


def test_a_listing_page_or_a_file_that_would_not_open_is_no_answer(tmp_path):
    listing, report = "https://issuer.test/reports", "https://issuer.test/q3.pdf"
    engine = Refining([[page(listing, "財報下載頁", read=False), page(report, "第三季財報", read=False)]])
    got = ask(tmp_path, engine).json()
    row = got["refinement"]["questions"][0]
    assert got["refinement"]["status"] == "nothing_found" and got["brief"]["thesis"] == "初稿 [E2]"
    assert (row["status"], row["answer"], row["sources"]) == ("not_found", None, [])
    assert row["unread"] == [{"url": listing, "what": "財報下載頁"}, {"url": report, "what": "第三季財報"}]
    assert not {listing, report} & {s["source"] for s in got["sources"]}
    assert "（沒有查到）" in got["markdown"] and f"\n- {listing}　財報下載頁\n- {report}　第三季財報\n" in got["markdown"].split("## 沒有讀到內容的文件")[1]


def test_part_of_an_answer_and_a_related_page_are_told_apart(tmp_path):
    pages = [([("https://issuer.test/10q", "封裝占營收 12%。")], "占 12%", False), ([("https://issuer.test/deck", "簡報只談產品。")], None, False)]
    got = ask(tmp_path, Refining(pages, plan=[GAP, GAP | {"question": "去年同期？"}])).json()
    part, none = got["refinement"]["questions"]
    assert (part["status"], part["answer"], len(part["sources"])) == ("partly", "占 12%", 1)
    # What was read is evidence even when it does not settle the question.
    assert (none["status"], none["answer"], len(none["sources"])) == ("not_found", None, 1) and got["refinement"]["status"] == "rewritten"
    assert "共 2 題：查到一部分 1 題、沒有查到 1 題。" in got["markdown"]
    assert "（查到一部分，讀了 1 份）\n  - 占 12%" in got["markdown"] and "- 去年同期？（沒有查到，讀了 1 份）" in got["markdown"]


def test_an_answer_without_a_document_that_was_read_does_not_count(tmp_path):
    claimed = ([page("https://issuer.test/q3.pdf", "第三季財報", read=False), ("https://other.test/x", "網域外")], "占 12%", True)
    row = ask(tmp_path, Refining([claimed])).json()["refinement"]["questions"][0]
    assert (row["status"], row["answer"], row["sources"]) == ("not_found", None, [])


def test_the_writer_hears_of_unread_files_apart_from_the_evidence(tmp_path):
    report, annual = "https://issuer.test/q3.pdf", "https://issuer.test/fy.pdf"
    pages = [[page(report, "第三季財報", read=False), page(annual, "年報", read=False)], [(report, "封裝占營收 12%。")]]
    engine = Refining(pages, plan=[GAP, GAP | {"question": "去年同期？"}])
    got = ask(tmp_path, engine).json()
    _, instruction, data = engine.prompts[-1]
    # The report was read for the other question, so only the annual report is still unread.
    assert data["unread"] == [{"url": annual, "what": "年報", "question": GAP["question"]}]
    assert instruction == db.PROMPT + br.REVISE_PROMPT + db.UNREAD
    assert not any(annual in r["source"] for r in data["evidence"]) and got["refinement"]["status"] == "rewritten"
    listed = got["markdown"].split("## 沒有讀到內容的文件")[1].split("## 資料來源")[0]
    assert annual in listed and report not in listed


def test_a_title_can_settle_a_question_and_is_shown_as_a_title(tmp_path):
    news = "https://issuer.test/news"
    rows = [page(news, "新廠新聞稿", read=False, headline="新廠預計 2029 年完工")]
    engine = Refining([(rows, "標題稱 2029 年完工", True)] * 2, plan=[GAP, GAP | {"question": "何時完工？"}])
    got = ask(tmp_path, engine).json()
    first, second = got["refinement"]["questions"]
    assert (first["status"], first["sources"][0]["title_only"], second["status"], second["sources"]) == ("found", True, "found", [])
    _, instruction, data = engine.prompts[-1]
    assert instruction == db.PROMPT + br.REVISE_PROMPT + db.TITLED and "unread" not in data
    assert [r["quote"] for r in data["evidence"] if r["id"] in data["new_evidence_ids"]] == ["〔只讀到標題〕新廠預計 2029 年完工"]
    assert "- 何時完工？（查到）\n  - 標題稱 2029 年完工" in got["markdown"]
    assert got["markdown"].count(f"- {news}　新廠新聞稿　標題稱：新廠預計 2029 年完工") == 1


def test_the_draft_survives_every_dead_end(tmp_path):
    for engine, status in ((Refining([], plan=[]), "nothing_to_ask"), (Refining([AdapterError("逾時")]), "failed"), (Refining([[]]), "nothing_found")):
        got = ask(tmp_path, engine).json()
        assert got["refinement"]["status"] == status and got["brief"]["thesis"] == "初稿 [E2]"
    got = ask(tmp_path, Refining([], plan=AdapterError("模型回應無法解析"))).json()
    assert got["refinement"]["status"] == "failed" and got["brief"]["thesis"] == "初稿 [E2]"


def test_it_follows_the_public_domains_and_can_be_turned_off(tmp_path):
    engine = Refining([])
    assert ask(tmp_path, engine, refine=False).json()["refinement"] is None
    assert ask(tmp_path, engine, public_domains=[]).json()["refinement"] is None
    assert [n for n, _, _ in engine.prompts] == ["DeepBrief", "DeepBrief"]
    assert ask(tmp_path, engine, public_domains=[], refine=True).status_code == 422
