"""Supply screening treats hypothetical thresholds and observed zeros separately."""
import pytest
from research_app import supply_research


def row():
    return {'signal':'甲廠供應乙廠鏡片', 'actor':'甲廠', 'affected':'乙廠', 'product':'鏡片',
            'evidence_ids':[], 'mechanism':'供應中斷使交期延後', 'rival':'需求下降導致訂單減少',
            'flip':'待核供應量與需求。'}


def packet(text='甲廠供應乙廠鏡片。'):
    return {'event_text': text, 'evidence': [], 'supply': {'capacity': []}}


@pytest.mark.parametrize('edit', [
    {'mechanism':'公司上季營收=0美元。'},
    {'mechanism':'公司上季營收等於0美元。'},
    {'mechanism':'公司上季毛利率=0%。'},
    {'mechanism':'公司上季毛利率為百分之零。'},
    {'flip':'若實際上季營收=0美元，則須重新檢查。'},
    {'flip':'當季營收>0美元。'},
    {'flip':'若增量營收>0美元，但公司上季營收=0美元。'},
    {'flip':'若增量營收>0美元；公司上季營收=0美元。'},
])
def test_unsupported_actual_zero_cannot_be_laundered(edit):
    assert supply_research.screen(row() | edit, packet()) == '金額或比率缺乏對照'


@pytest.mark.parametrize('flip', [
    '若增量營業利益>0美元，則優先檢查交期。',
    '若增量營業利益大於0美元，則優先檢查交期。',
    '如果貢獻毛利率>=0%，進一步調查供貨。',
    '假設營收變化率>百分之零，進一步核對。',
    '>0美元（相對無事件的條件門檻）',
])
def test_explicit_conditional_zero_threshold_is_not_rejected(flip):
    assert supply_research.screen(row() | {'flip': flip}, packet()) is None


def test_same_source_actual_zero_is_evidence_backed():
    assert supply_research.screen(row() | {'mechanism':'甲廠上季營收=0美元。'},
                                  packet('甲廠供應乙廠鏡片。甲廠上季營收=0美元。')) is None


def test_conditional_zero_does_not_suppress_other_unsupported_numbers():
    assert supply_research.screen(row() | {'flip':'若利潤>0美元，但成本為99美元。'}, packet())
