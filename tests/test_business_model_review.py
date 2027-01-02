"""Monetization remains conditional when a mere event does not establish it."""
import pytest
from research_app.business_model_review import review


def d(quotes=()):
    return {'event_text': '宣布合作', 'evidence': list(quotes)}


def row(**kwargs):
    return {'question': '合作是否改變利潤？', 'mechanism': '合作新增收入',
            'evidence_ids': [], **kwargs}


@pytest.mark.parametrize('claim', [
    '若航空公司對旅客直接加價，則新增收入',
    '乘客須付費使用 Wi-Fi，營收增加',
    '向用戶收取服務費',
    '平台每筆交易抽成產生收入',
    '公司提高票價帶來收入',
    '若客戶支付月費可增加收入',
    'seller pays a transaction fee',
])
def test_fee_claim_is_conditional_even_without_evidence(claim):
    result = review(row(mechanism=claim), d())
    assert result and result['status'] == 'conditional'
    assert '誰付給誰' in result['notice'] and '不足時保留未知' in result['notice']
    assert result['cited_text_mentions_free'] is False


def test_explicit_free_source_never_establishes_another_party_pays():
    source = {'id': 'E1', 'quote': '旅客免費使用機上網路。'}
    result = review(row(mechanism='航空公司向旅客收取服務費', evidence_ids=['E1']), d([source]))
    assert result['cited_text_mentions_free'] is True
    assert '不能推斷其他方必然付費' in result['notice']
    assert result['status'] == 'conditional'
    assert not review(row(mechanism='旅客免費使用網路，不向乘客收費'), d([source]))


def test_unselected_free_evidence_and_model_text_are_not_evidence():
    source = {'id': 'E2', 'quote': '旅客免費使用機上網路。'}
    result = review(row(mechanism='向旅客收取服務費', evidence_ids=['E1']), d([source]))
    assert not result['cited_text_mentions_free']
    data = {'event_text': '完全免費', 'evidence': []}
    assert not review(row(mechanism='付費'), data)['cited_text_mentions_free']


def test_cited_paid_language_is_not_automatically_verified():
    source = {'id': 'E1', 'quote': '合作涉及收費，但是否向旅客收費沒有確定。'}
    result = review(row(mechanism='向旅客收取服務費', evidence_ids=['E1']), d([source]))
    assert result['status'] == 'conditional'  # keyword matching is not proof


def test_irrelevant_profit_or_margins_do_not_invent_a_fee():
    assert review(row(mechanism='固定成本上升可能壓低毛利'), d()) is None


def test_real_compile_surfaces_review_without_rejection():
    from research_app.auto_questions import AutoBatch, compile_batch, project, lines
    from research.adaptive_generation.v18.design import load
    from research.adaptive_generation.v18.examples import request
    batch = AutoBatch.model_validate(load('costco'))
    batch.candidates = batch.candidates[:1]
    batch.candidates[0].mechanism = '若公司向會員收取費用，將增加年費營收。'
    result = compile_batch(batch, request('costco')['data'], 1)
    assert len(result['selected']) == 1
    q = result['selected'][0]
    assert q['business_model_review']['status'] == 'conditional'
    assert project(q)['business_model_review'] == q['business_model_review']
    assert '商業模式假設' in '\n'.join(lines(result))


def test_cited_literal_is_only_a_lead_not_assumed_support():
    source = {'id': 'E1', 'quote': '是否收費仍待協商。', 'kind': 'disclosure', 'synthetic': False}
    result = review(row(mechanism='向客戶收取服務費', evidence_ids=['E1']), d([source]))
    assert result['status'] == 'conditional'
    assert result['cited_literal_leads'] == [
        {'evidence_id': 'E1', 'topic': '直接收費或付款', 'literal': '收費'}
    ]
    assert '不能單憑字面認定' in result['notice']


def test_untargeted_negated_or_synthetic_fee_text_is_not_a_lead():
    source = {'id': 'E1', 'quote': '不向乘客收費。', 'kind': 'disclosure', 'synthetic': False}
    synthetic = {'id': 'E2', 'quote': '乘客須付費。', 'kind': 'disclosure', 'synthetic': True}
    result = review(row(mechanism='向乘客收取服務費', evidence_ids=['E1', 'E2']), d([source, synthetic]))
    assert result['cited_literal_leads'] == []
    assert result['cited_text_mentions_free'] is True
    assert result['status'] == 'conditional'


def test_normalizing_negated_text_never_creates_a_false_literal_excerpt():
    source = {'id': 'E1', 'quote': '收取不向用戶支付費用服務費', 'kind': 'disclosure', 'synthetic': False}
    result = review(row(mechanism='向客戶收取服務費', evidence_ids=['E1']), d([source]))
    for item in result['cited_literal_leads']:
        assert item['literal'] in source['quote']
