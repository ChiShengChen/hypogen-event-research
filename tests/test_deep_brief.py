from research_app import deep_brief as db

LONG = "產能利用率上升會攤薄固定成本，但要先確認庫存沒有同步增加。" * 400


def brief(**over):
    row = dict(name="劇本", story="甲", financial_path="乙", confirms="丙", refutes="丁")
    return {**{k: "內容" for k, _ in db.SECTIONS}, "scenarios": [row, dict(row, name="劇本二")], **over}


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
    from research_app.schema import Schema

    assert (_timeout(db.DeepBrief, 30), _timeout(AutoBatch, 30), _timeout(Schema, 30)) == (600, 180, 30)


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
