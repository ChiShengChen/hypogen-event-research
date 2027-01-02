"""Actual data anchors remain usable; unobserved counterfactuals are qualified."""
import pytest
from research_app.counterfactual_audit import notes


@pytest.mark.parametrize('question', [
    '若沒有這項合作，原本會有多少筆訂單？',
    '若無合資也會開店，店日是多少？',
    '若不收購，原本會實現多少營收？',
    '原本就會發生的訂單有多少？',
])
def test_same_subject_missing_event_outcome_requires_qualification(question):
    result = notes({'question': question, 'axis': 'volume', 'rival': '政策推遲'})
    assert any('未發生事件的結果' in x and '無法直接觀察' in x for x in result)
    assert any('沒有可信對照時應保留未知' in x for x in result)


def test_scenario_in_baseline_alone_is_not_an_invalid_direct_ask():
    q = {'question': '公開報告的實際營收是否超過門檻？', 'axis': 'price',
         'rival': '其他產品降低營收', 'baseline': '若無合作原本可能不變'}
    assert not notes(q)


def test_visible_supported_number_and_contrast_remain_actionable():
    from research_app.auto_questions import AutoBatch, compile_batch, PROMPT
    from research.adaptive_generation.v18.design import load
    batch = AutoBatch.model_validate(load('costco'))
    batch.candidates = batch.candidates[:1]
    c = batch.candidates[0]
    for key, value in {
        'axis': 'price', 'baseline': '以公告的基準作比較',
        'question': '營收是否超過公告中的100美元？', 'counter_question': '若價格不足，營收會否低於基準？',
        'mechanism': '若向客戶收取費用則營收超過基準', 'rival': '營收未超過基準',
        'expected': '>100美元', 'alternative': '<=100美元',
        'update': '上調營收假設', 'alternative_update': '維持或下調營收假設',
        'profit_flip': '以營收比較成本', 'source': '原公告中的營收',
        'driver': '單價', 'metric': '營收', 'scope': '公司整體', 'period': '同期間',
        'evidence_ids': ['E1'],
    }.items():
        setattr(c, key, value)
    data = {'evidence': [{'id': 'E1', 'quote': '公司公布營收100美元，並提及收取費用。'}],
            'target': '目標', 'horizon': '一年', 'event_text': '事件', 'finance': {'calculations': [], 'gaps': []}, 'market': [], 'reviewed': []}
    result = compile_batch(batch, data, 1)
    assert result['selected'][0]['expected'] == '>100美元'
    from research_app.auto_questions import lines
    assert '商業模式字面線索' in '\n'.join(lines(result))
    assert not any('未發生事件的結果' in g for g in result['gaps'])
    assert '保留可推翻的數值門檻' in PROMPT


def test_missing_data_is_disclosed_and_candidate_is_not_fabricated():
    from research_app.auto_questions import AutoBatch, compile_batch
    from research.adaptive_generation.v18.design import load
    batch = AutoBatch.model_validate(load('costco'))
    batch.candidates = batch.candidates[:1]
    c = batch.candidates[0]
    for key, value in {
        'axis': 'volume', 'baseline': '以無事件情境為假設',
        'question': '若沒有合作，原本會有多少訂單？',
        'counter_question': '可比市場是否也有相同訂單變化？',
        'mechanism': '合作帶來新的訂單', 'rival': '其他市場因素帶來訂單',
        'expected': '>0美元', 'alternative': '<=0美元',
        'update': '上調收入假設', 'alternative_update': '維持收入假設',
        'profit_flip': '成本回收待核', 'source': '公告實際訂單資料',
        'driver': '訂單數', 'metric': '合作收入', 'scope': '公司整體', 'period': '同期間',
        'evidence_ids': [],
    }.items():
        setattr(c, key, value)
    data = {'evidence': [], 'target': '目標', 'horizon': '一年', 'event_text': '公司宣布合作。',
            'finance': {'calculations': [], 'gaps': []}, 'market': [], 'reviewed': []}
    result = compile_batch(batch, data, 1)
    assert result['selected']
    assert any('未發生事件的結果' in g and '保留未知' in g for g in result['gaps'])
