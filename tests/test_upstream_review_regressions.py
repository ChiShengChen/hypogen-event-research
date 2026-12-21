"""Regression coverage for six cross-project data-integrity reports."""
from decimal import Decimal
import pytest
from research_app import causal_model as model, contrast, contrast_local, evidence_repair, quantity_proofs
from research_app.earnings import EarningsError
from research.industry.forecast.v25 import study

@pytest.mark.parametrize('quote,negative', [('-$1.25','-1.25'), ('−US$ 1,200','-1200'), ('-新台幣 1,200 元','-1200'), ('（新臺幣 1,200）','-1200')])
def test_currency_sign_is_bound_to_number(quote, negative):
    value=Decimal(negative)
    assert contrast.quoted(quote,value)
    assert not contrast.quoted(quote,-value)
    citation=model.Citation(source='來源',quote=quote,**study.SIM)
    citation.require_number(value)
    with pytest.raises(EarningsError): citation.require_number(-value)

def test_alternative_support_requires_complete_path():
    data=study.gpu().model_dump(mode='json')
    parent=next(n for n in data['graph']['nodes'] if n['id']=='rival')
    child={**parent,'id':'rival_end','claim':'替代解釋的結果成立','parents':['rival']}
    data['graph']['nodes'].append(child)
    for k in ('rival','rival_end'):
        data['assumptions'][k]={**data['assumptions']['rival'],'threshold':None,'effects':{}}
    plan=model.Plan(**data)
    def evidence(k,state):
        return model.Finding(node_id=k,judgment=state,source='來源'+k,quote='引文'+k, note='審核',**study.SIM)
    def supported(*items): return model.evaluate(plan,items)['alternative_supported']
    assert not supported(evidence('rival','support'),evidence('rival_end','contradict'))
    assert not supported(evidence('rival','support'))
    assert not supported(evidence('rival','contradict'),evidence('rival_end','support'))
    assert supported(evidence('rival','support'),evidence('rival_end','support'))

def test_freight_not_passenger_miles():
    assert contrast_local.propose({'question':'貨運載運量增加多少？'}) is None
    assert contrast_local.propose({'question':'客運量貢獻是多少？'})['metric'].startswith('客運量')
    assert contrast_local.propose({'question':'載運量增加多少？'}) is None

def test_revenue_less_operating_profit_is_total_cost_not_opex():
    s=evidence_repair.bridge(['a'],{'a':'去年第二季基準。合併營收 120，營業利益 -5。'})
    assert '營業總成本及費用' in s and '＝125' in s
    assert '隱含營業費用' not in s
    assert not evidence_repair.bridge(['a'],{'a':'去年第二季基準。合併營收 120。'})

@pytest.mark.parametrize('span',['三小時至五小時','三小時至5小時','3小時至五小時','3至5小時','3～5小時'])
def test_duration_range_is_not_exact_value(span):
    card={'event':'請於'+span+'之間付款。','scope':'甲公司','period':'2025Q1'}
    fields={'metric':'滿3小時合格率差','baseline':'原期','alternative_metric':'延遲率','unit':'元','clue':'請於'}
    assert quantity_proofs.prove(card,fields) is None

def test_exact_duration_remains_supported():
    card={'event':'請於三小時內付款。','scope':'甲公司','period':'2025Q1'}
    fields={'metric':'滿3小時合格率差','baseline':'原期','alternative_metric':'延遲率','unit':'元','clue':'請於'}
    assert quantity_proofs.prove(card,fields)[0]['rule']=='duration'
