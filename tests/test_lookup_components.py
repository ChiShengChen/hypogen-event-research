"""A proposed event milestone alone need not answer a profitability question."""
import json
from pathlib import Path
from research_app.question_audit import missing_lookup_components, lookup_component_notes
from research_app.auto_select import _grade, select


def test_p01_disclosed_abstract_does_not_cover_profit_and_cost():
    obj=json.loads(Path('research/hypogen2/goal_budgeted_blind/P01_hypogen.json').read_text())
    row=obj['compiled']['selected'][0]
    assert set(missing_lookup_components(row)) == {'成本或費用','利潤或貢獻'}
    note=lookup_component_notes(row)[0]
    assert '不能據此判定資料不存在' in note
    assert '成本或費用' in missing_lookup_components(row)


def test_listed_costs_and_profit_avoids_false_penalty_but_not_availability_claim():
    row={'question':'新增利潤能否覆蓋開辦成本？',
         'source':'查同季營業利益、開辦費用及各項來源的金額和分類。'}
    assert missing_lookup_components(row)==[]
    # Naming categories is a lookup description, not proof they are disclosed.
    row['source']='先查銷售量；若成本未披露則保留未知。'
    assert '成本或費用' in missing_lookup_components(row)
    row['source']='查營業費用及營業利潤，若費用未披露則保留未知。'
    assert missing_lookup_components(row)==[]


def test_rank_penalty_is_nonblocking_and_preserves_citations():
    obj=json.loads(Path('research/hypogen2/goal_budgeted_blind/P01_hypogen.json').read_text())
    row=obj['compiled']['selected'][0]
    better={**row, 'question':'新增利潤能否覆蓋開辦成本？',
            'source':'查披露的利潤、開辦成本及來源明細', 'axis':'other', 'driver':'成本與貢獻',
            'counter_question':'若成本高於利潤該怎麼辦？', 'mechanism':'成本低於利潤', 'rival':'利潤不足',
            'metric':'店舖經營利潤', 'scope':'公司整體'}
    assert row['evidence_ids'] and better['evidence_ids']
    p=_grade(row)[0]; q=_grade({**row,'source': row['source']+' 查詢具名成本與貢獻利潤。'})[0]
    assert q==p  # preserving the rank tie; this is a display tie-break only
    assert _grade(better)[0]>0
    result=select([row], 1)
    assert result['selected'] and result['selected'][0]['evidence_ids']==row['evidence_ids']
    assert '查核描述待補' in result['selected'][0]['rationale']


def test_tied_cutoff_shows_described_operands_first_without_breaking_tie():
    obj=json.loads(Path('research/hypogen2/goal_budgeted_blind/P01_hypogen.json').read_text())
    incomplete=obj['compiled']['selected'][0]
    complete={**incomplete, 'question':'開辦成本可否由營運利潤覆蓋？',
              'source':'查合併報表的營業費用、開辦成本與營業利潤數額。',
              'scope':'集團合併口徑', 'metric':'合併經營利潤',
              'axis':'price', 'driver':'全部營運成本'}
    assert not missing_lookup_components(complete)
    assert _grade(incomplete)[0]==_grade(complete)[0]
    result=select([incomplete, complete], 1)
    assert result['top_tied'] and result['cutoff_tied']
    assert result['selected'][0]['question']==complete['question']
    # Stating a source is not a claim that it actually discloses the data.
    assert '公開已驗證' not in result['selected'][0]['rationale']
