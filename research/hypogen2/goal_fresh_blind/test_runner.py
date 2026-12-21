"""Benchmark integrity tests; no model requests."""
import json
import run_benchmark as bench


def card(question):
    return {k: (question if k == 'question' else k) for k in
            ('question', 'mechanism', 'rival', 'expected', 'alternative', 'check')}


def test_packet_uses_same_explicit_unverified_summary():
    e = {'id':'T1','target':'Target','as_of':'2025-01-02','event_text':'summary',
         'source_quote':'distinct actual excerpt','url':'https://example.org'}
    r = bench.report_for(e)
    assert r['event_text'] == 'summary'
    assert r['evidence'] == []
    assert 'source_quote' not in r and 'url' not in r


def test_two_judges_see_exact_reverse_and_missing_card_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(bench, 'HERE', tmp_path)
    monkeypatch.setattr(bench, 'EVENTS', tmp_path/'events.json')
    events = [{'id':'T1','event_text':'same event'}, {'id':'T2','event_text':'missing'}]
    bench.write(bench.EVENTS, events)
    bench.write(tmp_path/'T1_native.json', {'card':card('native')})
    bench.write(tmp_path/'T1_hypogen.json', {'card':card('challenger')})
    bench.write(tmp_path/'T2_native.json', {'card':card('native')})
    bench.write(tmp_path/'T2_hypogen.json', {'error':'rejected'})

    def independent_judge(prompt):
        rows = json.loads(prompt.split('\n',1)[1])
        assert len(rows)==1 and rows[0]['id']=='T1'
        # Choose the identical content regardless of A/B position.
        winner = 'A' if rows[0]['A']['question']=='challenger' else 'B'
        message = json.dumps([{'id':'T1','winner':winner,'reason':'fixture'}])
        return {'exit':0,'messages':[message],'usage':{}}

    monkeypatch.setattr(bench, 'judge_call', independent_judge)
    bench.judge()
    rows0=json.loads((tmp_path/'judge_prompt_0.txt').read_text().split('\n',1)[1])
    rows1=json.loads((tmp_path/'judge_prompt_1.txt').read_text().split('\n',1)[1])
    assert rows0[0]['A']==rows1[0]['B'] and rows0[0]['B']==rows1[0]['A']
    summary=bench.read(tmp_path/'summary.json')
    assert summary['paired'][0]['outcome']=='hypogen'
    assert summary['missing']==[{'id':'T2','native_available':True,'hypogen_available':False}]
