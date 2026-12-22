import pytest

from research_app import deep_brief as db
from research_app import estimates as es
from test_deep_brief import Saved, brief, report

QUOTE = "at a daily charter rate of $18,240, up from $13,775; third quarter revenue was $61.1 million to $62.5 million"
PACKET = {"evidence": [{"id": "E1", "quote": QUOTE}, {"id": "E2", "quote": "(in millions) Net sales 1,204.5"}]}


def known(key, value, unit, quote, evidence_id="E1"):
    return dict(key=key, name="輸入 " + key, value=value, unit=unit, evidence_id=evidence_id, quote=quote)


def guess(key, low, mid, high, unit="天"):
    return dict(key=key, name="假設 " + key, low=low, mid=mid, high=high, unit=unit, reason="沒有揭露", replace_with="10-Q 附註")


def row(**over):
    base = dict(name="新租約增加的營收", unit="萬美元", formula="(A-B)*C/10000",
                threshold=100, threshold_basis="公司財測上下限的差。", if_above="足以推動財測上修。", if_below="不影響財測。",
                disclosed=[known("A", 18240, "美元/日", "a daily charter rate of $18,240"), known("B", 13775, "美元/日", "up from $13,775")],
                assumed=[guess("C", 320, 350, 365)])
    return es.Estimate.model_validate({**base, **over}).model_dump()


def one(**over):
    return es.compute([row(**over)], PACKET)[0]


def test_the_program_works_out_the_result_the_range_and_the_assumption_that_matters_most():
    got = one(formula="(A-B)*C*D/100/10000", assumed=[guess("C", 320, 350, 365), guess("D", 50, 90, 100, "%")])
    assert got["result"] == pytest.approx({"low": 4465 * 320 * .5 / 1e4, "mid": 4465 * 350 * .9 / 1e4, "high": 4465 * 365 / 1e4})
    assert got["most_sensitive"] == "D" and not got["problems"]
    assert es.outcome(got) == "141 萬美元（71.4 至 163）"


def test_an_input_is_disclosed_only_if_its_quote_and_number_are_in_the_evidence():
    cases = {
        "ok": known("A", 18240, "美元/日", "rate of $18,240"),
        "沒有 E9": known("A", 18240, "美元/日", "rate of $18,240", "E9"),
        "沒有這段文字": known("A", 18240, "美元/日", "a rate of $18,240 as reported"),
        "沒有這個數字": known("A", 18420, "美元/日", "rate of $18,240"),
    }
    for problem, item in cases.items():
        got = one(disclosed=[item, known("B", 13775, "美元/日", "$13,775")])
        assert got["result"] and len(got["disclosed"]) == (2 if problem == "ok" else 1)
        if problem != "ok":
            assert problem in got["unverified"][0]["problem"]
            page = "\n".join(es.markdown([got]))
            assert page.index("假設的輸入") < page.index("模型寫成已揭露，但")


@pytest.mark.parametrize("value, unit, quote, evidence_id, fine", [
    (6110, "萬美元", "revenue was $61.1 million", "E1", True),
    (0.611, "億美元", "revenue was $61.1 million", "E1", True),
    (6110, "億美元", "revenue was $61.1 million", "E1", False),  # ten thousand times too much
    (61.1, "百萬美元", "$61.1 million to $62.5 million", "E1", True),
    (1204.5, "百萬美元", "Net sales 1,204.5", "E2", True),  # the scale is in the table heading
    (1204.5, "億美元", "Net sales 1,204.5", "E2", False),
])
def test_the_unit_has_to_agree_with_the_scale_printed(value, unit, quote, evidence_id, fine):
    got = one(disclosed=[known("A", value, unit, quote, evidence_id)], formula="A*C")
    assert bool(got["disclosed"]) is fine


@pytest.mark.parametrize("source, quote, value, unit, doubt", [
    ("預計營收 15 至 20 億美元", "營收 15 至 20 億美元", 15, "億美元", None),
    ("第三季營收 10,306 對 6,367 千美元", "營收 10,306 對 6,367 千美元", 10306, "千美元", None),
    ("比較 2026-09-30 與 2025-12-31（千美元）：應收帳款淨額 9,467 對 4,796", "應收帳款淨額 9,467 對 4,796", 9467, "千美元", None),
    ("單位：百萬元 營收 1,204.5", "營收 1,204.5", 12.045, "億元", None),
    ("第三季營收 10,306 對 6,367 千美元", "營收 10,306 對 6,367 千美元", 10306, "百萬美元", "單位對不上"),
])
def test_a_scale_printed_once_covers_the_figures_it_belongs_to(source, quote, value, unit, doubt):
    got = es.compute([row(disclosed=[known("A", value, unit, quote)], formula="A*C")], {"evidence": [{"id": "E1", "quote": source}]})[0]
    assert [doubt in u["problem"] for u in got["unverified"]] == ([True] if doubt else []) and len(got["disclosed"]) == (doubt is None)


def test_a_figure_may_come_from_the_announcement_itself():
    packet = {"event_text": "甲公司取得 9.5 億美元合約", "evidence": []}
    got = es.compute([row(disclosed=[known("A", 9.5, "億美元", "取得 9.5 億美元合約", "公告")], formula="A*C")], packet)[0]
    assert got["disclosed"] and "[公告]「取得 9.5 億美元合約」" in "\n".join(es.markdown([got]))


def test_estimates_that_stand_or_fall_with_one_assumption_are_pointed_out():
    rows = es.compute([row(), row(name="同一期間的毛利", formula="(A-B)*C*M/100/10000", assumed=[guess("C", 320, 350, 365), guess("M", 39, 40, 41, "%")]),
                       row(assumed=[guess("C", 100, 200, 300)])], PACKET)
    assert [[r["id"] for r in group] for _, group in es.shared(rows)] == [["S1", "S2"]]
    page = "\n".join(es.markdown(rows))
    assert "S1、S2 影響最大的都是「假設 C」，它錯了會一起錯。先查：10-Q 附註" in page
    near = es.compute([row(threshold=150), row(threshold=160)], PACKET)
    assert "它錯了會一起錯。到 336 天 時 S1 翻案，到 358 天 時 S2 翻案。先查" in "\n".join(es.markdown(near))


@pytest.mark.parametrize("formula, problem", [
    ("(A-B)*X", "沒有列出的代號 X"), ("(A-B", "無法解析"), ("(A-B)**C", "四則運算"), ("A/(B-B)*C", "除以零"),
    ("__import__('os').getcwd()", "沒有列出的代號"), ("(A-B)*C*1000000000*" + "*".join(["1000000000000"] * 30), "大到無法計算")])
def test_a_broken_formula_is_reported_and_costs_nothing_else(formula, problem):
    got = one(formula=formula)
    assert got["result"] is None and any(problem in p for p in got["problems"])
    assert es.outcome(got) == "無法計算" and "程式提醒" in "\n".join(es.markdown([got]))


def test_a_number_the_model_put_in_the_name_is_not_shown_twice():
    assert [one(name=n)["name"] for n in ("S1：年營收", "[S1] 年營收", "S1", "SK 海力士營收")] == ["年營收", "年營收", "S1", "SK 海力士營收"]


def test_an_answer_that_cannot_be_sent_as_json_is_never_returned():
    # Each end alone overflows although the corners, taken together, do not.
    got = one(formula="C*D", disclosed=[], assumed=[guess("C", 1e-10, 1e200, 1e-9), guess("D", 1e200, 1e-10, 1e201)])
    assert got["result"] is None and "大到無法計算" in got["problems"][0]


def test_common_ways_of_writing_a_formula_are_read():
    plain = one()["result"]
    for formula in ("（A − B）× C ÷ 10,000", "S1 = (A-B)*C/10000", "(A-B)*C/10000 = 156"):
        assert one(formula=formula)["result"] == plain


def test_numbers_hidden_in_a_formula_and_unused_or_missing_assumptions_are_pointed_out():
    assert "沒列成輸入的數字 0.35" in one(formula="(A-B)*C*0.35/10000")["problems"][0]
    assert "沒用到的輸入 C" in one(formula="(A-B)/10000")["problems"][0]
    assert "這是計算，不是推估" in one(formula="(A-B)*365/10000", assumed=[])["problems"][0]
    assert "經過零" in one(formula="A/(C-B/40)", assumed=[guess("C", 320, 350, 365)])["problems"][-1]
    assert "中間值不在" in one(assumed=[guess("C", 320, 400, 365)])["problems"][0]
    assert not one(assumed=[guess("C", 365, 350, 320)])["problems"]  # worst case first is only a different order


def test_the_program_works_back_to_what_would_change_the_conclusion():
    got = one(formula="(A-B)*C*D/100/10000", threshold=130, assumed=[guess("C", 320, 350, 365), guess("D", 50, 90, 100, "%"), guess("E", 1, 1, 1)])
    turns = {t["key"]: t for t in got["verdict"]["turns"]}
    # 4,465 a day: 130 needs 323.5 days at 90%, or 83.2% of 350 days. Either is within its range.
    assert turns["C"]["value"] == pytest.approx(130e4 / 4465 / .9) and turns["D"]["value"] == pytest.approx(130e4 / 4465 / 350 * 100)
    assert (got["verdict"]["side"], got["verdict"]["status"]) == ("above", "open")
    # D has to use a smaller share of the room its author gave it, so it is checked first.
    assert [t["key"] for t in got["verdict"]["turns"]] == ["D", "C"]
    page = "\n".join(es.markdown([got]))
    assert "**到 83.2% 就翻案。**" in page and "**到 324 天 就翻案。**" in page
    assert "還不能下定論。中間值高於門檻：足以推動財測上修。　但 D、C 各自在假設範圍內就會翻案：不影響財測。　先查 D。" in page


def test_a_conclusion_no_assumption_can_change_is_called_settled():
    got = one(threshold=1000)
    assert got["verdict"]["status"] == "settled" and got["verdict"]["side"] == "below"
    page = "\n".join(es.markdown([got]))
    assert "結果都低於門檻，結論不受這些假設影響：不影響財測。" in page and "翻案。**" not in page


def test_a_change_that_needs_several_assumptions_at_once_is_told_apart():
    got = one(formula="(A-B)*C*D/100/10000", threshold=160, assumed=[guess("C", 340, 350, 360), guess("D", 80, 90, 100, "%")])
    assert got["verdict"]["status"] == "joint" and not any(t["inside"] for t in got["verdict"]["turns"])
    page = "\n".join(es.markdown([got]))
    assert page.count("在這個範圍內單靠它翻不了案。") == 2 and "要幾個同時偏向高於門檻的一邊才會：足以推動財測上修。" in page


@pytest.mark.parametrize("formula, low, mid, high, target, value", [
    ("C*2", 1, 2, 5, 7, 3.5), ("100/C", 10, 20, 50, 4, 25), ("100/C+1", 50, 20, 10, 6, 20), ("(C-1)/(C+1)", 1, 3, 9, 0.6, 4),
    ("max(C,5)", 1, 6, 9, 7, 7), ("C*2", 1, 2, 5, 40, 20), ("C*0", 1, 2, 3, 7, None), ("max(C,5)", 1, 2, 9, 4, None)])
def test_turning_points_hold_for_the_usual_shapes(formula, low, mid, high, target, value):
    turns = one(formula=formula, disclosed=[], threshold=target, assumed=[guess("C", low, mid, high)])["verdict"]["turns"]
    assert [t["value"] for t in turns] == ([] if value is None else [pytest.approx(value)])


def written(text, estimate=None, **over):
    rep = report()
    rep["evidence"][0]["quote"] = QUOTE
    return db.generate(rep, Saved(brief(thesis=text, estimates=[estimate or row()], **over)))


def test_prose_figures_are_told_apart_by_where_they_come_from():
    out = written("租金為 18,240 美元 [E1]，增加約 156 萬美元 [S1]。\n"
                  "【計算】租金調升 32.4%。\n另有 77 萬美元沒有說明。")
    audit = out["audit"]
    assert audit["disclosed"] == 1
    assert [(x["text"], x["estimates"]) for x in audit["estimated"]] == [("156 萬美元", ["S1"])]
    assert [x["text"] for x in audit["labelled"]] == ["32.4%"] and [x["text"] for x in audit["open"]] == ["77 萬美元"]
    assert "約 156 萬美元 【劇本推估 S1】" in out["markdown"] and "[S1]" not in out["markdown"]
    assert "在證據裡找得到 1 個，劇本推估 1 個，作者標示為計算、背景或門檻 1 個，沒有標示來源 1 個" in out["markdown"]


def test_an_estimate_passed_off_as_a_fact_or_misquoted_is_listed():
    audit = written("增加約 156 萬美元。")["audit"]
    assert [(x["kind"], x["estimates"]) for x in audit["open"]] == [("unmarked", ["S1"])]
    out = written("增加約 230 萬美元（S1）。另見 [S4]。")
    assert [(x["kind"], x["text"]) for x in out["audit"]["open"]] == [("differs", "230 萬美元"), ("no_estimate", "S4")]
    assert "程式算出 S1 156 萬美元（143 至 163）" in out["markdown"] and "[S4]" in out["markdown"]


def test_a_figure_worked_out_from_an_estimate_in_sight_counts_as_an_estimate():
    audit = written("兩年合計約 156×2＝312 萬美元 [S1]。\n一年約 156 萬美元；其餘不變 [S1]。")["audit"]
    assert [x["text"] for x in audit["estimated"]] == ["312 萬美元", "156 萬美元"] and not audit["open"]


def test_the_threshold_and_the_turning_points_may_be_quoted():
    audit = written("門檻是 100 萬美元；日租價差要縮到 2,857 美元才翻案 [S1]。\n門檻為 100 萬美元 [S1]。",
                    row(formula="C*D/10000", disclosed=[], assumed=[guess("C", 350, 350, 350), guess("D", 2000, 4000, 5000, "美元/日")]))["audit"]
    assert [x["text"] for x in audit["estimated"]] == ["100 萬美元", "2857 美元"] and not audit["open"]


def test_an_end_of_the_range_worked_out_in_the_text_is_not_taken_for_the_estimate():
    loss = row(name="單季 EBITDA", unit="萬元", formula="A*B", disclosed=[], assumed=[guess("A", 20, 30, 40, "萬噸"), guess("B", -50, 80, 200, "元/噸")])
    audit = written("單季若落在 S1 低端（約 −50×20＝−1,000 萬元）[S1]，消耗加快。", loss)["audit"]
    assert not audit["estimated"] and [x["text"] for x in audit["open"]] == ["-1000 萬元"]
    # A gain in the estimate is not a loss in the text, but a loss may be written without its sign.
    assert not written("單季虧損 −2,400 萬元 [S1]。", loss)["audit"]["estimated"]
    assert written("單季虧損 2,000 萬元 [S1]。", loss)["audit"]["estimated"]


def test_estimates_stand_apart_from_the_disclosed_section_and_are_left_out_when_there_are_none():
    page = written("內容")["markdown"]
    assert page.index("## 已揭露的事實與計算") < page.index("## 劇本推估") < page.index("## 主假說")
    assert page.index("有揭露依據的輸入") < page.index("假設的輸入") and "要查：10-Q 附註" in page
    assert "## 劇本推估" not in db.generate(report(), Saved(brief()))["markdown"]


def test_evidence_used_only_in_an_estimate_counts_as_used():
    assert written("內容")["audit"]["unused_evidence"] == ["E2"]


def test_the_second_pass_is_given_the_worked_out_results():
    engine, rep = Saved(brief()), report()
    rep["evidence"] = [{**r, "id": f"doc-{n}", "document_id": f"doc-{n}"} for n, r in enumerate(rep["evidence"])]
    db.generate(rep, engine, draft=brief(estimates=[row()]))
    assert engine.data["draft_estimates"][0]["result"]["mid"] == pytest.approx(156.275)
    assert "draft_estimates" in engine.instruction


def test_every_field_is_required_as_strict_output_schemas_demand():
    schema = db.DeepBrief.model_json_schema()
    for part in (schema, *schema["$defs"].values()):
        assert set(part["required"]) == set(part["properties"]) and part["additionalProperties"] is False
