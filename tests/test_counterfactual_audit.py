"""Displacement counterexamples are flagged without asserting facts or rejecting."""
from research_app.counterfactual_audit import notes


def test_positive_channel_volume_does_not_distinguish_displacement():
    row = {"question": "合作使銀行業務增加嗎？", "axis": "volume",
           "mechanism": "合作帶來新渠道支付交易", "rival": "既有交易轉移到新渠道",
           "expected": "> 0 家新渠道客戶", "source": "合作方官網公布客戶"}
    text = " ".join(notes(row))
    assert "整體新增" in text and "既有活動轉移" in text
    assert "新舊活動合計" in text and "基準" in text
    assert "前後差異不能直接視為因果效果" in text


def test_explicit_substitution_even_with_already_named_control_is_caution_not_verdict():
    row = {"question": "兩種業務是否互相替代？", "axis": "substitution",
           "rival": "舊服務繼續營運", "source": "同群體總量及匹配控制組"}
    text = notes(row)[0]
    assert "不可信" in text and "兩種解釋仍可能同時成立" in text


def test_unrelated_rival_does_not_trigger():
    row = {"question": "工廠開工成本？", "axis": "fixed_cost",
           "rival": "原料價格上升", "source": "公司公告"}
    assert notes(row) == []


def test_compile_keeps_candidate_but_exposes_counterfactual_risk():
    from research_app.auto_questions import AutoBatch, compile_batch
    from research.adaptive_generation.v18.design import load
    from research.adaptive_generation.v18.examples import request

    batch = AutoBatch.model_validate(load("costco"))
    batch.candidates = batch.candidates[:1]
    candidate = batch.candidates[0]
    candidate.axis = "substitution"
    # The checker adds a review item even when the candidate was otherwise
    # admissible. It does not manufacture evidence, a causal verdict or reject.
    result = compile_batch(batch, request("costco")["data"], 1)
    assert len(result["selected"]) == 1
    assert any("整體新增與既有活動轉移" in note for note in result["gaps"])
    assert result["action"] == "research"


def test_actual_v18_and_v19_attach_both_receive_counterfactual_guidance():
    import pytest
    from research_app.auto_questions import attach
    from research_app.auto_intake import to_event
    from research_app.research import build_context
    from research.adaptive_generation.v18.examples import sample
    from research_app.counterfactual_audit import GUIDANCE

    class Recorded(Exception):
        pass

    class Adapter:
        def __init__(self, version):
            self.prompt_version = version

        def _generate(self, schema, instruction, data):
            assert GUIDANCE in instruction
            raise Recorded

    for version in (18, 19):
        report = build_context(to_event(sample("costco")))
        with pytest.raises(Recorded):
            attach(report, Adapter(version), 1)
