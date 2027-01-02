from research_app import deep_brief as db

LONG = "產能利用率上升會攤薄固定成本，但要先確認庫存沒有同步增加。" * 400


def brief(**over):
    row = dict(name="劇本", story="甲", financial_path="乙", confirms="丙", refutes="丁")
    return {**{k: "內容" for k, _ in db.SECTIONS}, "estimates": [], "scenarios": [row, dict(row, name="劇本二")], **over}


def report():
    base = {"kind": "disclosure", "synthetic": False, "source": "https://example.com", "text_format": "excerpt",
            "published_at": "2026-11-02T00:00:00+00:00", "obtained_at": "2026-11-03T00:00:00+00:00"}
    return {"event_text": "Q3 results", "target": "甲", "as_of": "2026-11-03T00:00:00+00:00", "horizon": "公告後一年",
            "stance_cases": [], "assessment": {}, "evidence": [
                {**base, "id": "E1", "quote": "Revenue: $120.0 million in Q3 2026; $100.0 million in Q3 2025"},
                {**base, "id": "E2", "quote": "Gross margin: 40.0% in Q3 2026"}]}


class Saved:
    identity = {"mode": "saved"}

    def __init__(self, raw):
        self.raw = raw

    def _generate(self, schema, instruction, data):
        self.schema, self.instruction, self.data = schema, instruction, data
        return schema.model_validate(self.raw)


def test_length_is_never_a_reason_to_reject_or_cut():
    out = db.generate(report(), Saved(brief(thesis=LONG)))
    assert len(LONG) > 10_000
    assert out["brief"]["thesis"] == LONG and LONG in out["markdown"]
    assert "maxLength" not in str(db.DeepBrief.model_json_schema())


def test_an_unsupported_figure_is_annotated_and_the_text_kept():
    text = "合約金額 77 億美元。"
    out = db.generate(report(), Saved(brief(thesis=text)))
    assert out["brief"]["thesis"] == text
    assert [x["text"] for x in out["audit"]["open"]] == ["77 億美元"]


def test_labelled_background_and_calculations_are_listed_apart():
    text = "【背景，待查】認證通常使成本增加 7%。【計算】營收增加 20.0%，由 E1 算出。營收 $120.0 million [E1]。"
    audit = db.generate(report(), Saved(brief(facts=text)))["audit"]
    assert audit["open"] == []
    assert {tuple(x["labels"]) for x in audit["labelled"]} == {("【背景，待查】",), ("【計算】",)}
    assert audit["unused_evidence"] == ["E2"]


def test_one_label_does_not_cover_a_second_unlabelled_mention():
    text = "【背景，待查】成本增加 7%。\n已確認成本增加 7%。"
    assert [x["text"] for x in db.generate(report(), Saved(brief(facts=text)))["audit"]["open"]] == ["7%"]


def test_scenarios_are_checked_and_short_format_hints_are_not_sent():
    row = dict(name="劇本", story="丟失 E9 的證據", financial_path="乙", confirms="丙", refutes="丁")
    engine = Saved(brief(scenarios=[row, row]))
    audit = db.generate(report(), engine)["audit"]
    assert {(x["field"], x["text"]) for x in audit["open"]} == {("scenarios[0].story", "E9"), ("scenarios[1].story", "E9")}
    assert "candidate_limit" not in engine.data and engine.data["evidence"]


def test_uncapped_schema_gets_a_longer_timeout_and_others_keep_theirs():
    from research_app.adapters import _timeout
    from research_app.auto_questions import AutoBatch
    from research_app.brief_refine import GapPlan
    from research_app.schema import Schema

    assert [_timeout(s, 30) for s in (db.DeepBrief, GapPlan, AutoBatch, Schema)] == [600, 180, 180, 30]


def test_a_chance_ratio_of_unrelated_excerpts_is_not_offered_as_the_calculation():
    rep = report()
    rep["evidence"][1]["quote"] = "Capital expenditures: $30.0 million in Q3 2026"
    out = db.generate(rep, Saved(brief(facts="費用率為 25.0%。")))
    assert [(x["kind"], "matches" in x) for x in out["audit"]["open"]] == [("untraced", False)]
    assert "請補上算式或標籤" in out["markdown"]


def test_endpoint_returns_the_whole_brief_and_refuses_the_offline_fixture(tmp_path):
    from fastapi.testclient import TestClient
    from research_app.adapters import LinkedFixture
    from research_app.api import create_app

    body = {"text": "甲公司宣布封裝線停線四週。"}
    got = TestClient(create_app(object(), Saved(brief(thesis=LONG)))).post("/events/deep", json=body)
    assert got.status_code == 200 and got.json()["brief"]["thesis"] == LONG
    assert got.json()["verified_sources"] is False
    assert TestClient(create_app(object(), LinkedFixture())).post("/events/deep", json=body).status_code == 422


class Searching(Saved):
    """Three rounds of one admissible source each, then the saved brief. ``unread`` holds rows added to the first round."""

    def __init__(self, raw, fail_from=99, unread=()):
        super().__init__(raw)
        self.rounds, self.fail_from, self.unread = 0, fail_from, list(unread)

    def search(self, schema, instruction, context):
        from research_app.adapters import AdapterError

        self.rounds += 1
        if self.rounds >= self.fail_from:
            raise AdapterError("offline")
        url = f"https://issuer.test/{self.rounds}"
        rows = [dict(url=url, published_on="2026-12-01", covers=None, read=True, headline=None, summary=f"第 {self.rounds} 份：訂單金額 {self.rounds}.5 億美元。")]
        rows += self.unread if self.rounds == 1 else []
        return schema(sources=rows, gaps=[], taiwan_companies=[]), [{"results": [{"url": row["url"]} for row in rows]}]


def collected(tmp_path, engine, **extra):
    from fastapi.testclient import TestClient
    from research_app.api import create_app
    from research_app.store import Store

    body = {"text": "Acme Announces Supply Partnership", "public_domains": ["issuer.test"], "refine": False, **extra}
    return TestClient(create_app(Store(tmp_path / "deep.db"), engine)).post("/events/deep", json=body)


def test_collected_sources_reach_the_brief_under_citable_ids(tmp_path):
    engine = Searching(brief(facts="訂單金額 2.5 億美元 [E2]。", gaps="見 [E9]。"))
    got = collected(tmp_path, engine).json()
    assert [e["id"] for e in engine.data["evidence"]] == ["E1", "E2", "E3"]
    assert got["verified_sources"] and got["search"]["accepted"] == 3 and got["search"]["calls"] == 3
    assert [s["source"] for s in got["sources"]] == [f"https://issuer.test/{n}" for n in (1, 2, 3)]
    assert [(x["kind"], x["text"]) for x in got["audit"]["open"]] == [("citation", "E9")]
    assert got["audit"]["unused_evidence"] == ["E1", "E3"]
    assert "[E2] https://issuer.test/2（2026-12-01，搜尋摘要，須回查原文）" in got["markdown"]


def test_an_undated_document_from_the_first_rounds_survives_the_cache(tmp_path):
    class Annual(Searching):
        def search(self, schema, instruction, context):
            found, trace = super().search(schema, instruction, context)
            if self.rounds == 1:
                found.sources[0].published_on, found.sources[0].covers = None, "2025 年度"
            return found, trace

    engine = Annual(brief())
    first, again = collected(tmp_path, engine).json(), collected(tmp_path, engine).json()
    assert engine.rounds == 3 and again["search"]["status"] == "hit"
    for got in (first, again):
        assert [s["availability_basis"] for s in got["sources"]] == ["search_undated", "search_observed", "search_observed"]
        assert "[E1] https://issuer.test/1（日期不明，搜尋摘要，須回查原文）" in got["markdown"]


def test_files_that_the_first_rounds_could_not_read_are_no_evidence(tmp_path):
    from research_app.deep_brief import PROMPT, TITLED, UNREAD

    plain = dict(published_on="2026-11-20", covers=None, read=False, headline=None)
    report = plain | dict(url="https://issuer.test/q3.pdf", summary="第三季財報")
    news = plain | dict(url="https://issuer.test/news", summary="新廠新聞稿", headline="新廠預計 2029 年完工，投資 220 億元")
    engine = Searching(brief(facts="標題稱新廠預計 2029 年完工，投資 220 億元 [E2]。"), unread=[report, news])
    first, again = collected(tmp_path, engine).json(), collected(tmp_path, engine).json()
    assert again["search"]["status"] == "hit" and engine.instruction == PROMPT + UNREAD + TITLED
    # The title of the news states a fact, so it may be cited; the report is only a place to look.
    assert engine.data["evidence"][1]["quote"] == "〔只讀到標題〕新廠預計 2029 年完工，投資 220 億元"
    assert engine.data["unread"] == [{"url": report["url"], "what": "第三季財報"}]
    for got in (first, again):
        page = got["markdown"]
        assert [s["title_only"] for s in got["sources"]] == [False, True, False, False] and not got["audit"]["open"]
        assert "採用 4 份；2 份沒有讀到內容）" in page and "[E2] https://issuer.test/news（2026-11-20，只讀到標題，須打開全文）" in page
        listed = page.split("## 沒有讀到內容的文件")[1].split("## 資料來源")[0]
        assert f"- {report['url']}　第三季財報\n- {news['url']}　新廠新聞稿　標題稱：{news['headline']}\n" in listed


def test_a_failed_search_still_gives_a_brief_and_says_so(tmp_path):
    got = collected(tmp_path, Searching(brief(), fail_from=1))
    assert got.status_code == 200 and got.json()["search"]["status"] == "failed" and not got.json()["verified_sources"]
    assert "補查未完成" in got.json()["markdown"]


def test_an_engine_without_search_says_the_material_is_missing(tmp_path):
    got = collected(tmp_path, Saved(brief())).json()
    assert got["search"]["status"] == "unavailable" and got["brief"]["thesis"]


def test_nothing_is_searched_without_domains_and_industry_is_refused_with_them(tmp_path):
    engine = Searching(brief())
    assert collected(tmp_path, engine, public_domains=[]).json()["search"] is None and engine.rounds == 0
    assert collected(tmp_path, engine, industry=True).status_code == 422 and engine.rounds == 0


def test_calling_something_an_inference_does_not_account_for_its_figures():
    audit = db.generate(report(), Saved(brief(thesis="【推論】合約金額 77 億美元，所以需求已確定。")))["audit"]
    assert [x["text"] for x in audit["open"]] == ["77 億美元"] and "【推論】" in db.PROMPT


def test_a_quoted_chinese_phrase_is_not_taken_for_an_english_quotation():
    text = "解釋「Acme 稼動不足，以優惠條件換客戶出資」與「Acme signed a ten-year supply deal」。"
    audit = db.generate(report(), Saved(brief(rivals=text)))["audit"]
    assert [(x["kind"], x["text"]) for x in audit["open"]] == [("quotation", "Acme signed a ten-year supply deal")]
