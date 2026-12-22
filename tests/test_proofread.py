"""The last look at a long brief's figures."""
import pytest

from research_app import brief_refine as br
from research_app import deep_brief as db
from research_app import proofread as pr
from research_app.adapters import AdapterError
from test_brief_refine import GAP, Refining, ask
from test_deep_brief import Saved, brief, report

WRONG = "【推論】利潤率達高值時，年營業利益約 27 百萬美元 [S1]。"
FIXED = "【推論】利潤率達高值時，年營業利益約 21 百萬美元 [S1]；折舊年限也取高值才有約 27 百萬美元。"


def margin(**over):
    """120 × 40% − 90 ÷ 3 = 18; only the margin at its high end gives 21, both at their best 27."""
    return {**dict(name="年營業利益", unit="百萬美元", formula="A*B/100-C/D", meaning="低於 10 百萬美元就不影響判斷。",
                   disclosed=[dict(key="A", name="營收", value=120.0, unit="百萬美元", evidence_id="E1", quote="$120.0 million in Q3 2026")],
                   assumed=[dict(key="B", name="利潤率", low=30, mid=40, high=42.5, unit="%", reason="同業", replace_with="10-Q"),
                            dict(key="C", name="設備", low=90, mid=90, high=90, unit="百萬美元", reason="訪談", replace_with="附註"),
                            dict(key="D", name="折舊年限", low=2, mid=3, high=3.75, unit="年", reason="慣例", replace_with="附註")]), **over}


class Reader(Saved):
    """Writes the saved brief, then answers the last look."""

    def __init__(self, raw, corrections=(), completed=()):
        super().__init__(raw)
        self.answer, self.asked = {"corrections": list(corrections), "completed": list(completed)}, []

    def _generate(self, schema, instruction, data):
        if schema is not pr.Proofread:
            return super()._generate(schema, instruction, data)
        self.asked.append((instruction, data))
        if isinstance(self.answer, Exception):
            raise self.answer
        return schema.model_validate(self.answer)


def look(engine):
    out = db.generate(report(), engine)
    return out, pr.check(db.packet_for(report())[0], out, engine)


def fix(id, text, problem="條件與數字不符。", needs=()):
    return dict(id=id, needs=list(needs), problem=problem, text=text)


def test_a_sentence_whose_condition_does_not_fit_its_number_is_corrected():
    engine = Reader(brief(thesis="【推論】先看產能。\n" + WRONG, estimates=[margin()]), [fix("T1", FIXED, "27 要兩個假設同時取高值。")])
    before, after = look(engine)
    _, data = engine.asked[0]
    assert [(p["id"], p["where"], p["text"]) for p in data["passages"]] == [("T1", "主假說", WRONG), ("T2", "S1 怎麼解讀", margin()["meaning"])]
    given = data["estimates"][0]
    assert given["only_this_moves"] == {"B": {"低": "6", "高": "21"}, "D": {"低": "3", "高": "24"}}
    assert given["result"] == {"mid": "18", "lowest": {"value": "-9", "when": {"B": "30", "D": "2"}}, "highest": {"value": "27", "when": {"B": "42.5", "D": "3.75"}}}
    # 120 × 30% − 90 ÷ 2.5 = 0 and 120 × 37.5% − 90 ÷ 2 = 0: the lowest result needs both ends, a loss does not.
    assert given["lines"] == ["轉負：沒有一項能單獨做到；D=2 時 B 到 37.5 就轉負，B=30 時 D 到 2.5 就轉負",
                              "低於 10 百萬美元：單動 B 到 33.3 就過；單動 D 到 2.37 就過"]
    assert after["brief"]["thesis"] == "【推論】先看產能。\n" + FIXED and before["brief"]["thesis"].endswith(WRONG)
    assert after["proofread"]["corrections"] == [{"where": "主假說", "before": WRONG, "after": FIXED, "problem": "27 要兩個假設同時取高值。"}]
    # 21 is what the margin does alone, so the program does not take it for a misquoted result.
    assert after["audit"]["open"] == [] and FIXED.replace("[S1]", "【劇本推估 S1】") in after["markdown"]
    assert "最後核對　已逐段核對有數字的段落，並改正和證據或推估不符的地方。（共 2 段，改了 1 段）" in after["markdown"]
    assert "- 最後核對改過　主假說：27 要兩個假設同時取高值。" in after["markdown"]


@pytest.mark.parametrize("text, problem, refused", [
    ("【推論】利潤率達高值時約 21 百萬美元 [S1]，另加 7.9 百萬美元。", "少算一筆。", "更正裡的「7.9 百萬美元」查不到來源"),
    ("【推論】利潤率達高值時約 21 百萬美元 [S1]，稅後約 16.8 百萬美元。", "稅後為 21×(1−20%)＝16.8。", None),
    ("【推論】利潤率達高值時約 21 百萬美元 [S1]，比去年多 1.7 百萬美元。", "21−(−2.3)＝23.3，不是 1.7。", "更正裡的「1.7 百萬美元」查不到來源"),
    ("利潤率達高值時約 21 百萬美元 [S1]。", "少了標籤。", "更正少了標籤 【推論】"),
    ("【推論】利潤率達高值時約 21 百萬美元 [S7]。", "編號。", "更正引用了不存在的推估 S7"),
    ("【推論】利潤率達高值時約 21 百萬美元 [E9]。", "編號。", "更正裡的「E9」查不到來源"),
    ("【推論】折舊年限在低值時，利潤率低於 37.5% 就轉負 [S1]。", "轉負不必等到 30%。", None),
    ("【推論】約為每年 4,000 萬美元。", "單季 10 百萬美元要年化，10×4＝40 百萬美元。", None),
    ("【推論】約 13,954 億元，即 1 兆 3,954 億元。", "27,907÷2＝13,953.5。", None),
    ("【推論】每 1 美元投資帶來 3 倍營收，約 27 百萬美元 [S1]。", "9×3＝27，倍數為 27÷9＝3。", None),
    ("【推論】每 6.4 美元投資帶來 3 倍營收，約 27 百萬美元 [S1]。", "9×3＝27，倍數為 27÷9＝3。", "更正裡的「6.4 美元」查不到來源"),
    ("【推論】利潤率達高值時約 21 百萬美元 [S1]，另有 USD500 million。", "少算一筆。", "更正裡的「USD500 million」查不到來源"),
])
def test_a_correction_nobody_can_trace_is_pointed_out_and_not_used(text, problem, refused):
    _, after = look(Reader(brief(thesis=WRONG, estimates=[margin()]), [fix("T1", text, problem)]))
    assert after["brief"]["thesis"] == (WRONG if refused else text)
    assert [r["refused"] for r in after["proofread"]["refused"]] == ([refused] if refused else [])
    assert (f"- 可能有誤，沒有改　主假說：{problem}（{refused}）" in after["markdown"]) is bool(refused)


def test_corrections_that_belong_together_are_used_together_or_not_at_all():
    limit, reading = "【自訂門檻】超過 27 百萬美元才重算。", "【推論】所有假設都在高值才碰得到。"
    old = dict(thesis=limit + "\n【推論】約 18 百萬美元 [S1]。\n【推論】7 百萬美元要查。", estimates=[margin(meaning=reading)])
    linked = fix("T4", "【推論】碰不到。", needs=["T1"]), fix("T2", "【推論】中值約 18 百萬美元 [S1]。", needs=["T3"]), fix("T3", "【推論】7 百萬美元待查。", needs=["T9", "T3"])
    _, after = look(Reader(brief(**old), [fix("T1", "【自訂門檻】超過 28.5 百萬美元才重算。"), *linked]))
    assert after["brief"]["thesis"] == limit + "\n【推論】中值約 18 百萬美元 [S1]。\n【推論】7 百萬美元待查。" and after["estimates"][0]["meaning"] == reading
    assert [r["refused"] for r in after["proofread"]["refused"]] == ["更正裡的「28.5 百萬美元」查不到來源", "要和「主假說」一起改，而那段沒有改成"]
    _, after = look(Reader(brief(**old), [fix("T1", "【自訂門檻】超過 7×4＝28 百萬美元才重算。"), *linked]))
    assert after["estimates"][0]["meaning"] == "【推論】碰不到。" and not after["proofread"]["refused"]


def test_a_correction_must_keep_the_evidence_it_rests_on():
    old = "營收 120.0 百萬美元 [E1]，毛利率 40.0% [E2]。"
    _, after = look(Reader(brief(facts=old), [fix("[T1]", "營收 120.0 百萬美元，毛利率 40.0% [E2]。")]))
    assert after["brief"]["facts"] == old and after["proofread"]["refused"][0]["refused"] == "更正少了證據編號 [E1]"


def test_a_product_name_is_not_an_estimate_and_an_undated_page_gets_no_date():
    old, new = "Galaxy S25 帶動營收 120.0 百萬美元 [E1]。", "Galaxy S25 帶動營收 120 百萬美元 [E1]。"
    engine, context = Reader(brief(facts=old), [fix("T1", new)]), report()
    context["evidence"][1]["availability_basis"] = "search_undated"
    after = pr.check(db.packet_for(context)[0], db.generate(context, engine), engine)
    assert after["brief"]["facts"] == new
    assert [r["published_at"] for r in engine.asked[0][1]["evidence"]] == ["2026-11-02T00:00:00+00:00", None]


def test_an_estimate_that_could_not_be_worked_out_is_completed():
    broken, whole = margin(formula="A*B/100-C/D-F"), margin(formula="A*B/100-C/D")
    before, after = look(Reader(brief(thesis="【推論】年營業利益約 18 百萬美元 [S1]。", estimates=[broken]), completed=[{"id": "S1", **whole}]))
    assert before["estimates"][0]["result"] is None and before["audit"]["open"]
    assert after["estimates"][0]["result"]["mid"] == 18 and after["proofread"]["completed"] == ["S1"] and after["audit"]["open"] == []
    assert "補好 S1）" in after["markdown"]
    # A sound estimate is not the model's to rewrite, and one that still fails changes nothing.
    for raw, answer in ((margin(), margin(formula="A")), (broken, broken)):
        _, kept = look(Reader(brief(thesis="【推論】約 18 百萬美元 [S1]。", estimates=[raw]), completed=[{"id": "S1", **answer}]))
        assert kept["brief"]["estimates"][0]["formula"] == raw["formula"] and kept["proofread"]["status"] == "clean"


def test_scenarios_and_readings_are_corrected_in_place_and_unknown_ids_ignored():
    row = dict(name="放量", story="甲", financial_path="營收 120.0 百萬美元 [E1]。\n第二行", confirms="丙", refutes="丁")
    engine = Reader(brief(scenarios=[row, dict(row, name="落空", financial_path="乙")], estimates=[margin()]),
                    [fix("T1", "營收 120 百萬美元 [E1]。"), fix("T2", "低於 6 百萬美元就不影響判斷。"), fix("T9", "不存在。"), fix("T1", "又改一次 [E1]。")])
    _, after = look(engine)
    assert engine.asked[0][1]["passages"][0]["where"] == "放量的財務路徑"
    assert after["brief"]["scenarios"][0]["financial_path"] == "營收 120 百萬美元 [E1]。\n第二行"
    assert after["estimates"][0]["meaning"] == "低於 6 百萬美元就不影響判斷。"
    assert [r["refused"] for r in after["proofread"]["refused"]] == ["這段已經改過"]


def test_a_failed_look_leaves_the_brief_and_a_brief_without_figures_is_not_sent():
    engine = Reader(brief(thesis=WRONG, estimates=[margin()]))
    engine.answer = AdapterError("逾時")
    before, after = look(engine)
    assert after["brief"] == before["brief"] and after["proofread"]["status"] == "failed" and "最後的核對沒有完成" in after["markdown"]
    plain = Reader(brief())
    before, after = look(plain)
    assert after is before and not plain.asked


@pytest.mark.parametrize("text, values", [
    ("年化應為 16.46×4/3×1%≈0.22億元", [16.46 * 4 / 3 / 100]), ("（Q3 486.7 億元×4，[E6]）", [1946.8]), ("12.17÷年化獲利3.66≈3.3倍", [12.17 / 3.66]),
    ("85.5−(−23)＝108.5", [108.5]), ("−455.9−5.4+507.5＝46.2", [46.2]), ("12,535×2.2÷10000−12,535×3×60÷1000000", [12535 * 2.2 / 1e4 - 12535 * 180 / 1e6]),
    ("700 × 0.6至0.83 = 420至581萬", [420, 581]), ("6,401×4=25,604億 [E1] 的 5%（約 1,280億）", [25604, 1280.2]), ("由 2.07 倍降到 1.9 倍", []),
    ("只有 0.22 億元", []), ("2027 年營收 250×20%＝50", [50]), ("((3+4", [7]), ("×5÷", []), ("1÷0", []), ("", []),
])
def test_calculations_written_out_in_a_text_are_worked_out(text, values):
    assert pr._sums(text) == pytest.approx(values)


class Whole(Refining):
    """The endpoint's engine, with an answer for the last look."""

    def __init__(self, pages, final="第二稿 [E5]", **extra):
        super().__init__(pages, **extra)
        self.final, self.raw = final, brief(thesis="初稿 1.5 億美元 [E1]")

    def _generate(self, schema, instruction, data):
        if schema is pr.Proofread:
            self.prompts.append((schema.__name__, instruction, data))
            return schema(corrections=[], completed=[])
        got = super()._generate(schema, instruction, data)
        return schema.model_validate(brief(thesis=self.final)) if "draft" in data and schema is db.DeepBrief else got


def test_the_endpoint_checks_whichever_version_it_returns_against_its_own_evidence(tmp_path):
    engine = Whole([[("https://issuer.test/10q", "封裝占營收 12%。")]], final="封裝占營收 12% [E4]")
    got = ask(tmp_path, engine).json()
    assert [name for name, *_ in engine.prompts][-2:] == ["DeepBrief", "Proofread"] and got["proofread"]["status"] == "clean"
    seen = engine.prompts[-1][2]
    assert [p["text"] for p in seen["passages"]] == ["封裝占營收 12% [E4]"] and "封裝占營收 12%。" in [r["quote"] for r in seen["evidence"]]
    kept = Whole([[]])
    got = ask(tmp_path, kept).json()
    assert got["refinement"]["status"] == "nothing_found" and got["proofread"]["status"] == "clean"
    assert [p["text"] for p in kept.prompts[-1][2]["passages"]] == ["初稿 1.5 億美元 [E1]"]
    plain = Whole([])
    assert "proofread" not in ask(tmp_path, plain, refine=False).json() and [name for name, *_ in plain.prompts] == ["DeepBrief"]
    assert GAP["question"] and br.REASONS["nothing_found"] in got["markdown"]
