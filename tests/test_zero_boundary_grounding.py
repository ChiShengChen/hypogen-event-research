"""Zero is a valid conditional threshold, not a disclosed factual zero."""
import pytest
from research_app.auto_questions import rejection


def data(event='公司公告收購。'):
    return {'evidence': [], 'event_text': event, 'finance': {'calculations': []}}


@pytest.mark.parametrize('text', [
    '公司上季營收=0美元。', '公司上季營收等於0美元。', '公司上季營收持平為0%。',
    '公司上季營收大於0美元。',
    '若無交易，公司仍獨立營運；但實際交易增量稅前利潤為0美元。',
    '若無交易，公司仍獨立營運。但是交易增量稅前利潤為0美元。',
    '若無交易，公司仍獨立營運；事實上交易增量稅前利潤為0美元。',
    '若無交易，交易增量稅前利潤為0美元；實際交易增量稅前利潤為0美元。',
])
def test_factual_zero_or_actual_comparison_requires_evidence(text):
    assert rejection({'evidence_ids': [], 'baseline': text}, data())


@pytest.mark.parametrize('op', ['>', '>=', '≤', '<', '=', '!='])
def test_head_outcome_zero_can_be_conditional_threshold(op):
    row = {'evidence_ids': [], 'expected': f'{op} 0美元（交易後增量）'}
    assert rejection(row, data()) is None
    row['baseline'] = '實際營收為0美元。'
    assert rejection(row, data())


def test_same_field_cannot_launder_actual_observed_zero():
    row = {'evidence_ids': [], 'expected': '> 0美元，去年營收實際=0美元。'}
    assert rejection(row, data())


def test_assumption_can_continue_over_semicolon_but_not_sentence():
    row = {'evidence_ids': [], 'baseline': '若無交易，公司繼續原有業務；交易增量稅前利潤為0美元。'}
    assert rejection(row, data()) is None
    row['baseline'] = '若無交易，公司繼續原有業務。交易增量稅前利潤為0美元。'
    assert rejection(row, data())


def test_disclosed_observed_zero_still_supported():
    assert rejection({'evidence_ids': [], 'baseline':'公司上季營收=0美元。'}, data('公司公告上季營收為0美元。')) is None


def test_neutral_scenario_zero_rate_is_hypothesis_not_observed():
    row = {'evidence_ids': [], 'baseline': '以接單持平為無新增衝擊情境，季變化率為0%。'}
    assert rejection(row, data()) is None
    row['baseline'] = '以接單持平為無新增衝擊情境，但實際季變化率為0%。'
    assert rejection(row, data())
