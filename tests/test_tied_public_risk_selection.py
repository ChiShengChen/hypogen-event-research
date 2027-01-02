"""Risk phrases affect only a tied display cutoff, never factual validation."""
from research_app.auto_select import select


def candidate(name, *, scope, question, evidence_ids=()):
    return dict(stance='待核', axis='volume', driver=name, metric=name+'營收', scope=scope,
                period='一年', source='公司公告', baseline='依事件前已公開資料作比較',
                question=question, counter_question='是否由其他因素造成？',
                mechanism=name+'可能提高收入', rival='產品組合影響收入',
                expected='>0%', alternative='<=0%', update='提高預估',
                alternative_update='維持預估', profit_flip='增量低於支出則減利',
                action='ask', evidence_ids=list(evidence_ids), proxy=False, effort='low', impact='high')


def test_less_risky_tied_lookup_visible_first_but_not_verified():
    # Both are unreferenced and equal priority, axis and diversity. Lexical scope
    # sorts the riskier 乙 candidate first before the public-risk tie break.
    risky = candidate('a', scope='乙', question='單一客戶營收是否增加？')
    broad = candidate('b', scope='甲', question='整體營收是否增加？')
    for rows in ([risky, broad], [broad, risky]):
        result = select(rows, limit=1)
        assert result['selected'][0]['driver'] == 'b'
        assert result['top_tied'] and result['cutoff_tied']
        assert result['selected'][0]['rank'] == 1
        assert any(r['question'] == risky['question'] for r in result['rejected'])


def test_citation_does_not_prove_access_or_trigger_lookup_penalty():
    risky = candidate('a', scope='乙', question='單一客戶營收是否增加？', evidence_ids=['E1'])
    broad = candidate('b', scope='甲', question='整體營收是否增加？', evidence_ids=['E1'])
    selected = select([risky, broad], limit=1)['selected'][0]
    assert selected['driver'] == 'a'
    assert selected['score'] == 100
    assert '已公開' not in selected['rationale']


def test_higher_priority_risky_candidate_is_not_rejected_by_heuristic():
    risky = candidate('a', scope='乙', question='單一客戶營收是否增加？')
    broad = candidate('b', scope='甲', question='整體營收是否增加？') | {'impact': 'medium'}
    result = select([broad, risky], limit=1)
    assert result['selected'][0]['driver'] == 'a'
    assert '是否公開仍須核實' in result['selected'][0]['rationale']
