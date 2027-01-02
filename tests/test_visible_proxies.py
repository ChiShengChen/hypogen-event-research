"""Literal input references are candidates for checks, never verified causality."""
from copy import deepcopy
from research_app.visible_proxies import collect, related
from research_app.auto_questions import AutoBatch, compile_batch, lines

ASOF='2025-02-01T00:00:00+00:00'

def item(**changes):
    return {'id':'annual:a','kind':'disclosure','synthetic':False,'text_format':'excerpt',
            'source':'https://example.com/filing','published_at':'2025-01-01T00:00:00+00:00',
            'obtained_at':'2025-01-03T00:00:00+00:00',
            'quote':'2024年第4季合併營收為100美元，毛利率為20%。',**changes}


def test_only_exact_visible_excerpt_and_dates_are_retained():
    results=collect([item()],ASOF)
    assert [x['metric_label'] for x in results]==['營收','毛利率']
    assert all(x['evidence_id']=='annual:a' and x['status']=='visible_input_only' for x in results)
    assert all(x['excerpt'] in item()['quote'] for x in results)
    assert all(x['source']=='https://example.com/filing' for x in results)
    assert len(related('不同產品營收',results))==1  # literal match is not scope proof
    assert related('淨利率',results)==[]


def test_future_summary_undated_and_synthetic_excluded():
    candidates=[item(id='future',published_at='2025-03-01T00:00:00+00:00'),
                item(id='late',obtained_at='2025-03-01T00:00:00+00:00'),
                item(id='summary',text_format='summary'),item(id='synthetic',synthetic=True),
                item(id='undated',published_at=''),item(id='no_zone',published_at='2025-01-01'),
                item(id='url',source='local:file')]
    assert collect(candidates,ASOF)==[]
    assert collect([item()], '2025-02-01')==[]


def test_no_match_when_only_unsupported_or_non_numeric():
    assert collect([item(quote='公司營收未披露，客戶數預計為20家。')],ASOF)==[]
    assert collect([item(quote='公司營收穩定；預計進入2026年。')],ASOF)==[]
    assert collect([item(quote='營收維持穩定，淨利潤為20美元。')],ASOF)==[]
    assert collect([item(quote='營收維持穩定而營業利益為20美元。')],ASOF)[0]['metric_label']=='營業利益'
    assert collect([item(quote='營收未公開，預計營收為50美元。')],ASOF)==[]


def test_no_promotion_of_other_uncited_source_into_candidate():
    from research.adaptive_generation.v18.design import load
    batch=AutoBatch.model_validate(load('costco'))
    batch.candidates=batch.candidates[:1]
    row=batch.candidates[0]
    row.metric='同期間合併營收'; row.evidence_ids=['annual:a']
    # Preserve the candidate's usual evidence numbers in its cited excerpt;
    # an unrelated source's topic match cannot be attached without its citation.
    from research.adaptive_generation.v18.examples import request
    d=deepcopy(request('costco')['data']); d['as_of']=ASOF
    text=d['event_text']+'；2024年第4季合併營收為100美元。'
    d['evidence']=[item(quote=text),item(id='other:b',quote='某公司營收為200美元。')]
    x=compile_batch(batch,d,1)
    assert x['selected']
    lookup=x['selected'][0]['public_lookup']
    assert lookup['status']=='unverified'
    assert all(p['evidence_id']=='annual:a' for p in lookup['visible_metric_candidates'])
    assert lookup['visible_metric_candidates']
    assert '尚未核實' in lookup['notice']


def test_rendered_reference_cannot_claim_same_scope_or_public_verification():
    from research.adaptive_generation.v18.design import load
    from research.adaptive_generation.v18.examples import request
    batch=AutoBatch.model_validate(load('costco')); batch.candidates=batch.candidates[:1]
    batch.candidates[0].metric='季度合併營收'; batch.candidates[0].evidence_ids=['annual:a']
    d=deepcopy(request('costco')['data']); d['as_of']=ASOF
    d['evidence']=[item(quote=d['event_text']+'；合併營收為100美元。')]
    out=compile_batch(batch,d,1)
    text='\n'.join(lines(out))
    assert '指標線索' in text and 'annual:a' in text and '口徑及可取得性待核' in text


def test_grouped_amounts_remain_intact_in_source_excerpt():
    results=collect([item(quote='2024 revenue was $1,200 million, gross margin was 20%.')],ASOF)
    assert results and '$1,200 million' in results[0]['excerpt']
