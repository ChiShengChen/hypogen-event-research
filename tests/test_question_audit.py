"""A question's comparator needs an observable, but uncertainty is not rejection."""
from research_app.question_audit import comparison_notes, missing_comparison_operand


def test_accounting_comparison_missing_cost_lookup_is_a_gap():
    # Adapted from the prior OPKO pilot: R is collaboration revenue and C is
    # incremental costs. A source describing revenue recognition alone cannot
    # establish the R > C conclusion.
    row = {
        "question": "首年合作收入是否超過新增營業費用？",
        "expected": "> C 美元", "alternative": "≤ C 美元",
        "source": "查季度報告的本協議收入認列附註及起算條件",
    }
    assert missing_comparison_operand(row) == ["C"]
    assert "C" in comparison_notes(row)[0]
    row["source"] += "，並查新增費用 C 的計算與對應期間"
    assert comparison_notes(row) == []


def test_flags_are_narrow_and_do_not_confuse_substrings_or_units():
    row = {"question": "淨額是否為正？", "expected": "> 0 美元", "alternative": "≤ 0 美元", "source": "SEC EDGAR"}
    assert comparison_notes(row) == []
    row.update(expected="> C 美元", alternative="≤ C 美元", source="查 SEC 申報資料")
    assert missing_comparison_operand(row) == ["C"]  # SEC does not establish C.
    row["source"] = "查 SEC 的 C（新增成本）"
    assert comparison_notes(row) == []


def test_compile_keeps_question_but_exposes_missing_operand():
    from research_app.auto_questions import AutoBatch, compile_batch
    from research.adaptive_generation.v18.design import load
    from research.adaptive_generation.v18.examples import request

    batch = AutoBatch.model_validate(load("costco"))
    batch.candidates = batch.candidates[:1]
    candidate = batch.candidates[0]
    candidate.expected, candidate.alternative = "> C", "<= C"
    candidate.source = "公司財報營收附註"
    result = compile_batch(batch, request("costco")["data"], 1)
    assert len(result["selected"]) == 1
    assert any("需要 C" in note for note in result["gaps"])
    candidate.source += "及新增成本 C"
    checked = compile_batch(batch, request("costco")["data"], 1)
    assert len(checked["selected"]) == 1
    assert not any("需要 C" in note for note in checked["gaps"])
