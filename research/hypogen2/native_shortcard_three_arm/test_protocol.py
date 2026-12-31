"""Three-arm packet, timestamp, budget and bidirectional-blinding tests."""
import importlib.util
import json
from pathlib import Path

def module(name):
 spec=importlib.util.spec_from_file_location('three_arm_'+name,Path(__file__).with_name(name+'.py'))
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

runner=module('run_benchmark');worker=module('worker')

def card(q):return {k:(q if k=='question' else k) for k in ('question','mechanism','rival','expected','alternative','check')}

def test_excerpts_have_timezone_and_generate_visible_metric():
 e={'target':'Example','as_of':'2025-03-01','source_title':'Title','event_text':'Curator summary','source_quote':'Revenue $10 million','url':'https://example.org/a','_bench_collected_at':'2026-12-21T19:45:00+00:00'}
 r=worker.report_for(e);ev=r['evidence'][0]
 assert ev['text_format']=='excerpt' and ev['published_at']=='2025-03-01T23:59:59+00:00'
 assert ev['obtained_at']==r['as_of']=='2026-12-21T19:45:00+00:00'
 assert worker.aq.context(r,1)['visible_metric_candidates'][0]['excerpt']=='Revenue $10 million'

def test_common_qualification_counts_missing_and_overage():
 def r(i,o,card_present=True):
  result={'model_turn_count':1,'usage':[{'input_tokens':i,'output_tokens':o}]}
  if card_present:result['card']=card('x')
  return result
 assert runner.status(r(18000,2048))['eligible']
 assert runner.status(r(18001,2049,False))['issues']==['input_over_limit','output_over_limit','no_usable_card']
 assert 'missing_usage' in runner.status(r(None,10))['issues']

def test_three_pairs_are_reversed_and_missing_cards_reported(tmp_path,monkeypatch):
 monkeypatch.setattr(runner,'HERE',tmp_path);monkeypatch.setattr(runner,'EVENTS',tmp_path/'events.json');monkeypatch.setattr(runner,'assert_freeze',lambda:None)
 cases=[{'id':'T1'},{'id':'T2'}];runner.write(tmp_path/'events.json',cases)
 packet={'event_text':'title','evidence':[{'quote':'Revenue $10 million'}]};runner.write(tmp_path/'frozen_packets.json',{'T1':packet,'T2':packet})
 rows=[]
 for e in cases:
  row={'id':e['id'],'arms':{}}
  for arm in runner.ARMS:
   p=tmp_path/f"{e['id']}_{arm}.json";out={'id':e['id'],'arm':arm}
   if not(e['id']=='T2' and arm=='new'):out['card']=card(arm)
   runner.write(p,out);row['arms'][arm]={'record_sha256':runner.sha(p)}
  rows.append(row)
 runner.write(tmp_path/'budget_ledger.json',{'rows':rows})
 def fake(prompt):
  data=json.loads(prompt.split('\n',1)[1]);out=[]
  for x in data:
   assert x['event_packet']==packet
   out.append({'id':x['id'],'winner':'A' if x['A']['question']=='new' else 'B' if x['B']['question']=='new' else 'tie','reason':'fixture'})
  return {'exit':0,'messages':[json.dumps(out)],'usage':{}}
 monkeypatch.setattr(runner,'judge_call',fake);runner.judge()
 for l,r in runner.PAIRS:
  key=l+'_'+r;a=json.loads((tmp_path/f'judge_prompt_{key}_0.txt').read_text().split('\n',1)[1]);b=json.loads((tmp_path/f'judge_prompt_{key}_1.txt').read_text().split('\n',1)[1]);assert len(a)==len(b)
  for x,y in zip(a,b):assert x['event_packet']==y['event_packet'] and x['A']==y['B'] and x['B']==y['A']
 result=runner.read(tmp_path/'summary.json');assert result['new_old']['paired'][0]['outcome']=='new';assert result['new_old']['missing'][0]['id']=='T2'


def test_remote_freeze_branch_is_required_before_any_network_or_generation(monkeypatch):
 import pytest
 monkeypatch.delenv('HYP_STUDY_FREEZE_BRANCH',raising=False)
 with pytest.raises(RuntimeError,match='HYP_STUDY_FREEZE_BRANCH'):
  runner.assert_published()


def test_supporting_quote_has_its_own_source_and_publication_date():
 e={'target':'Example','as_of':'2025-12-11','source_title':'Acquisition','event_text':'summary',
    'source_quote':'acquisition annual revenue $123m','url':'https://example.org/a',
    'supporting_quote':'third quarter 2025 revenue of $7.0 billion',
    'supporting_url':'https://example.org/b','supporting_as_of':'2025-10-23',
    '_bench_collected_at':'2026-12-31T14:30:00+00:00'}
 r=worker.report_for(e);a,b=r['evidence']
 assert a['source']=='https://example.org/a' and a['published_at']=='2025-12-11T23:59:59+00:00'
 assert b['source']=='https://example.org/b' and b['published_at']=='2025-10-23T23:59:59+00:00'
 assert a['quote']!=b['quote'] and a['id']=='E1' and b['id']=='E2'
