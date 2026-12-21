from decimal import Decimal as D
from types import SimpleNamespace
import pytest
from research_app.auto_questions import quantities
from research_app.competing import comparison, has_threshold

@pytest.mark.parametrize('s', ['營收高於1,000億元','營收高於 1,000 億元','營收高於1,000.25億元'])
def test_comparison_uses_complete_thousands(s):
    expected='1000.25' if '.25' in s else '1000'
    assert comparison(s,SimpleNamespace(threshold=D(expected),unit='億元'))=='gt'
    assert comparison(s,SimpleNamespace(threshold=D('1'),unit='億元')) is None

@pytest.mark.parametrize('s', ['營收高於1,00億元','營收高於1,0000億元','營收高於1e3億元'])
def test_incomplete_threshold_never_matches(s):
    assert comparison(s,SimpleNamespace(threshold=D('1'),unit='億元')) is None
    assert not has_threshold(s,'1','億元')

@pytest.mark.parametrize('s', ['營收成長5%-10%','營收成長5%至10%','營收成長5至10%','營收成長5%～10%'])
def test_growth_ranges_are_positive(s):
    assert quantities(s)=={(D(5),'%'),(D(10),'%')}
    assert (D('-10'),'%') not in quantities(s,basis=True)

@pytest.mark.parametrize('s', ['營收年減5%至10%','營收年減5%-10%','營收下滑5%～10%','營收下降5至10%'])
def test_decline_sign_applies_to_both_endpoints(s):
    assert quantities(s)=={(D(-5),'%'),(D(-10),'%')}
    assert (D(10),'%') not in quantities(s,basis=True)
    assert (D('-7.5'),'%') not in quantities(s,basis=True)

def test_signed_ranges_are_respected():
    assert quantities('營收變化-5%至-10%')=={(D(-5),'%'),(D(-10),'%')}
    assert quantities('營收變化-5%至+10%')=={(D(-5),'%'),(D(10),'%')}
    assert quantities('營收成長10%')=={(D(10),'%')}
    assert quantities('營收年減10%')=={(D(-10),'%')}

def test_common_and_mismatched_units():
    assert quantities('預估介於1,000至2,000萬元')=={(D(1000),'萬元'),(D(2000),'萬元')}
    assert (D(1500),'萬元') not in quantities('預估介於1,000美元至2,000萬元', basis=True)

@pytest.mark.parametrize('s', ['營收下跌5%-10%','營收年降5%-10%','營收年減少5%-10%'])
def test_additional_decline_language(s):
    assert quantities(s)=={(D(-5),'%'),(D(-10),'%')}

@pytest.mark.parametrize('s', ['增長1e3%','增長1,00%'])
def test_malformed_amount_is_not_partially_extracted(s):
    assert not quantities(s)

def test_double_sign_cannot_ground_positive_dollar_amount():
    assert (D('1.25'),'$') not in quantities('金額-$-1.25')
    assert (D('-1.25'),'$') in quantities('金額-$1.25')
    assert (D('-1.25'),'$') in quantities('金額$-1.25')

def test_range_midpoint_is_not_an_observed_fact():
    assert (D('7.5'),'%') not in quantities('營收成長5%至10%', basis=True)

def test_question_evidence_validation_preserves_range_direction():
    from research_app.auto_questions import rejection
    base={'evidence':[], 'finance':{'calculations':[]}}
    for event,expected,rejected in [
        ('營收成長5%-10%','預測成長10%','預測成長11%'),
        ('營收年減5%至10%','預測年減10%','預測年增10%'),
    ]:
        data={**base,'event_text':event}
        assert rejection({'evidence_ids':[], 'baseline':expected},data) is None
        assert rejection({'evidence_ids':[], 'baseline':rejected},data)

def test_midpoint_requires_explicit_description():
    from research_app.auto_questions import rejection
    d={'evidence':[], 'finance':{'calculations':[]},'event_text':'營收展望300至350億歐元'}
    assert rejection({'evidence_ids':[], 'baseline':'營收為325億歐元'},d)
    assert not rejection({'evidence_ids':[], 'baseline':'展望中點為325億歐元'},d)


def test_exponent_suffix_is_not_an_independent_threshold():
    assert not has_threshold('增量1e3%','3','%')
    assert not has_threshold('增量1E-3%','-3','%')

def test_exponent_cannot_become_range_endpoint():
    assert (D('3'),'%') not in quantities('增長1e3%-10%')

def test_double_sign_rejected_even_when_source_repeats_it():
    from research_app.auto_questions import rejection
    data={'evidence':[], 'finance':{'calculations':[]}, 'event_text':'金額-$-1.25'}
    assert rejection({'evidence_ids':[], 'baseline':'金額-$-1.25'},data)

@pytest.mark.parametrize(('left','right'), [
    ('SUM(A+B)','SUM(B+A)'),
    ('SUM(MAX(A,B))','SUM(MAX(B,A))'),
    ('SUM(A+B)','SUM(A)+SUM(B)'),
    ('SUM(A-B)','SUM(A)-SUM(B)'),
    ('SUM(A+(B+C))','SUM((C+A)+B)'),
])
def test_new_generation_rejects_limited_algebraic_duplicates(left,right):
    from research_app import receipt_generation_v2 as gen, receipt_inquiry as r
    from research_app.earnings import EarningsError
    from unittest.mock import patch
    symbols='ABC' if 'C' in left+right else 'AB'
    p=r.Proposal(target='結算金額',question='如何結算兩筆費用？',source='財務明細',
        fields=[{'symbol':s,'label':n,'unit':'元'} for s,n in zip(symbols,('甲費用','乙費用','丙費用'))],
        rules=[{'label':'方法一','formula':left},{'label':'方法二','formula':right}])
    report={'event_text':'甲費用、乙費用、丙費用'}
    class Adapter:
        def _generate(self,schema,prompt,data):return {'proposal':p.model_dump(),'gap':''}
    with patch.object(r.mechanism_discovery,'context',return_value={'event':report['event_text'],'issuer':'甲公司','period':'2025年'}):
        with pytest.raises(EarningsError,match='等價'):gen.generate(report,Adapter())

def test_subtraction_remains_directional():
    from research_app import mechanism_math as m, receipt_generation_v2 as gen
    inputs={s:m.Input(symbol=s,label=s,unit='元',quote=s+s,kind='row') for s in 'AB'}
    assert gen._key(m.parse('SUM(A-B)',inputs)) != gen._key(m.parse('SUM(B-A)',inputs))

def test_core_endpoint_rejects_equivalent_generation(tmp_path):
    from fastapi.testclient import TestClient
    from test_unified import Model
    from test_receipt_inquiry import EVENT, REPORT, P
    from research_app.adapters import Fixture
    from research_app.api import create_app
    from research_app.schema import Event
    from research_app.store import Store
    db=Store(tmp_path/'db')
    rid=db.create(Event(event_text=EVENT,research_target=REPORT['target'],
                        research_horizon=REPORT['horizon'],as_of='2025-01-01T00:00:00Z'),Fixture())['report_id']
    duplicate={**P,'rules':[P['rules'][0],{'label':'交換次序','formula':'SUM(B+A)'}]}
    with TestClient(create_app(db,Model({'proposal':duplicate,'gap':''}))) as client:
        res=client.post(f'/reports/{rid}/revisions/1/forecast-translation/unified/receipts/generate',json={})
        assert res.status_code==422
        assert '等價' in res.json()['detail']

@pytest.mark.parametrize('quote', ['-EUR 1,200','-港元 1,200','-HK$1,200','-NTD 1,200','-RMB 1,200','-JPY 1,200','-韓元 1,200'])
def test_more_currency_signs(quote):
    from research_app.contrast import quoted
    assert quoted(quote,D('-1200'))
    assert not quoted(quote,D('1200'))

@pytest.mark.parametrize(('quote','n'), [('成長5%-10%',10),('區間3-5',5),('成長-10%至-5%',-5)])
def test_range_endpoints_are_not_exact_observations(quote,n):
    from research_app.contrast import quoted
    assert not quoted(quote,D(n))
    assert not quoted(quote,D(-n))

@pytest.mark.parametrize(('question','prefix'), [('客運量增加是否足以抵銷貨運下滑？','客運量'),('貨物稅調降後銷量是否增加？','銷量'),('燃油成本上升是否由貨運附加費轉嫁？','燃油費用')])
def test_cargo_word_does_not_hide_specific_metrics(question,prefix):
    from research_app.contrast_local import propose
    assert propose({'question':question})['metric'].startswith(prefix)

@pytest.mark.parametrize('span',['3–5小時','3—5小時','3～5小時','3或5小時','約3、5小時'])
def test_duration_separators_not_fixed_values(span):
    from research_app.quantity_proofs import _anchors,_spellings,prove
    event='使用期限為'+span+'。'
    assert _anchors(event,list(_spellings('5'))) is None
    card={'event':event,'scope':'甲公司','period':'2025Q1'}
    fields={'metric':'滿5小時合格率差','baseline':'原期','alternative_metric':'延遲率','unit':'元','clue':'使用期限'}
    assert prove(card,fields) is None
