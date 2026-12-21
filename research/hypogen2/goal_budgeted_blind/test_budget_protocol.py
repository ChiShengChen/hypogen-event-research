"""Pre-registered eligibility and blinded input invariants; no model calls."""
import json
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("budgeted_blind_runner", Path(__file__).with_name("run_benchmark.py"))
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


def card(question):
    return {k:(question if k=='question' else k) for k in ('question','mechanism','rival','expected','alternative','check')}


def test_retrieval_date_does_not_impersonate_historical_collection():
    event={'id':'T1','target':'Target','as_of':'2025-01-02','event_text':'Paraphrase',
           'source_title':'Actual title','source_quote':'Exact excerpt','url':'https://example.org'}
    r=bench.report_for(event);e=r['evidence'][0]
    assert r['as_of']=='2026-12-22' and r['event_text']=='Actual title'
    assert 'Paraphrase' not in json.dumps(r)
    assert e['quote']=='Exact excerpt' and e['source']==event['url']
    assert e['published_at']=='2025-01-02' and e['obtained_at']=='2026-12-22'


def test_budget_eligibility_and_all_failures_recorded():
    def rec(inp,out,has_card=True):
        v={'model_turn_count':1,'usage':[{'input_tokens':inp,'output_tokens':out}]}
        if has_card:v['card']=card('ok')
        return v
    assert bench.budget_status(rec(18000,2048))['eligible']
    assert bench.budget_status(rec(18001,2048))['issues']==['input_over_limit']
    assert bench.budget_status(rec(18000,2049))['issues']==['output_over_limit']
    assert bench.budget_status(rec(18001,2049,False))['issues']==['input_over_limit','output_over_limit','no_usable_card']
    assert 'missing_usage' in bench.budget_status(rec(None,1))['issues']
    assert 'missing_or_extra_completed_turns' in bench.budget_status({'model_turn_count':0,'usage':[]})['issues']


def test_judges_get_identical_full_packet_and_reverse_every_pair(tmp_path,monkeypatch):
    monkeypatch.setattr(bench,'HERE',tmp_path);monkeypatch.setattr(bench,'EVENTS',tmp_path/'events.json')
    events=[{'id':'T1','event_text':'event'},{'id':'T2','event_text':'missing'}]
    bench.write(bench.EVENTS,events)
    packet={'event_text':'event','evidence':[{'quote':'literal quote','source':'https://example.org'}]}
    for name,data in {
        'T1_native.json':{'card':card('native'),'packet':packet},
        'T1_hypogen.json':{'card':card('challenger'),'packet':packet},
        'T2_native.json':{'card':card('native'),'packet':packet},
        'T2_hypogen.json':{'error':'rejected','packet':packet},
    }.items():bench.write(tmp_path/name,data)
    bench.write(tmp_path/'budget_ledger.json',{'input_limit':18000,'output_limit':2048,'rows':[
        {'id':i,'arms':{arm:{'record_sha256':bench.sha(tmp_path/f'{i}_{arm}.json')} for arm in ('native','hypogen')}}
        for i in ('T1','T2')]})
    def judge(prompt):
        rows=json.loads(prompt.split('\n',1)[1]);assert len(rows)==1
        assert rows[0]['event_packet']==packet
        winner='A' if rows[0]['A']['question']=='challenger' else 'B'
        return {'exit':0,'messages':[json.dumps([{'id':'T1','winner':winner,'reason':'fixture'}])],'usage':{}}
    monkeypatch.setattr(bench,'judge_call',judge);bench.judge()
    a=json.loads((tmp_path/'judge_prompt_0.txt').read_text().split('\n',1)[1])[0]
    b=json.loads((tmp_path/'judge_prompt_1.txt').read_text().split('\n',1)[1])[0]
    assert a['A']==b['B'] and a['B']==b['A'] and a['event_packet']==b['event_packet']
    s=bench.read(tmp_path/'summary.json');assert s['paired'][0]['outcome']=='hypogen'
    assert s['missing']==[{'id':'T2','native_available':True,'hypogen_available':False}]
