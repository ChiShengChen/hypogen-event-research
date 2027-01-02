"""Invalid quantities cannot validate themselves by appearing in both texts."""
import pytest
from research_app import auto_questions, supply_research


@pytest.mark.parametrize('number', [
    '1/0%',
    '1/00000000000000000000000000000%',
    '12345678901234567890123456789/2%',
    '-$-1.25',
    '百分之一百二',
    '一百二元',
])
def test_invalid_marker_is_rejected_even_when_quoted(number):
    text = '報告比率為' + number + '。'
    row = {'evidence_ids':['E1'], 'baseline':text}
    data = {'evidence':[{'id':'E1','quote':text}], 'event_text':text,
            'finance':{'calculations':[]}}
    assert auto_questions.rejection(row, data)


@pytest.mark.parametrize('number', ['1/0%', '百分之一百二', '一百二元', '-$-1.25'])
def test_supply_invalid_marker_is_rejected_even_when_quoted(number):
    text = '甲廠供應乙廠鏡片。報告比率為' + number + '。'
    row = {'signal':'甲廠供應乙廠鏡片', 'actor':'甲廠', 'affected':'乙廠', 'product':'鏡片',
           'evidence_ids':[], 'mechanism':'供應中斷使交期延後。報告比率為'+number+'。',
           'rival':'需求下降導致訂單減少', 'flip':'待核供應量與需求。'}
    data = {'event_text':text, 'evidence':[], 'supply':{'capacity':[]}}
    assert supply_research.screen(row, data)


def test_valid_fraction_remains_accepted():
    data = {'evidence':[{'id':'E1','quote':'比率1/2%。'}], 'event_text':'比率1/2%。',
            'finance':{'calculations':[]}}
    assert auto_questions.rejection({'evidence_ids':['E1'], 'baseline':'比率0.5%。'}, data) is None
