import json
import pytest
import run_benchmark as r
from state import UnresolvedAttempt

@pytest.fixture
def setup_run(tmp_path,monkeypatch):
 monkeypatch.setattr(r,'HERE',tmp_path)
 (tmp_path/'freeze.json').write_text('{}')
 (tmp_path/'frozen_packets.json').write_text('{"V01":{"a":1}}')
 return tmp_path

def payload():
 return {'id':'V01','arm':'old','packet':{'a':1},'usage':[],'model_turn_count':None,'error':'screened'}

def test_completed_generation_never_redraws(setup_run,monkeypatch):
 calls=[]
 monkeypatch.setattr(r,'call_worker',lambda *args: calls.append(1) or payload())
 r.generate_one(({'id':'V01'},'old'));r.generate_one(({'id':'V01'},'old'))
 assert calls==[1]

def test_unknown_generation_stops_without_call(setup_run,monkeypatch):
 r.get_store().begin('V01_old','generation')
 calls=[];monkeypatch.setattr(r,'call_worker',lambda *args:calls.append(1))
 with pytest.raises(UnresolvedAttempt):r.generate_one(({'id':'V01'},'old'))
 assert not calls

def test_infrastructure_failure_is_unknown_not_zero(setup_run,monkeypatch):
 def fail(*a):raise TimeoutError()
 monkeypatch.setattr(r,'call_worker',fail)
 r.generate_one(({'id':'V01'},'old'))
 assert json.loads((setup_run/'V01_old.json').read_text())['model_turn_count'] is None

def test_wrong_or_empty_card_is_rejected(setup_run,monkeypatch):
 x=payload();x['card']={'question':''}
 monkeypatch.setattr(r,'call_worker',lambda *a:x)
 with pytest.raises(UnresolvedAttempt):r.generate_one(({'id':'V01'},'old'))
 assert r.get_store().inspect('V01_old')[0]=='unknown'

def test_immutable_judge_artifact_cannot_be_replaced(setup_run):
 p=setup_run/'prompt';r.immutable_text(p,'first');r.immutable_text(p,'first')
 with pytest.raises(UnresolvedAttempt):r.immutable_text(p,'different')

def test_judging_is_reused_and_counterbalanced(setup_run,monkeypatch):
 events=[{'id':'V01'}];(setup_run/'events.json').write_text(json.dumps(events))
 monkeypatch.setattr(r,'EVENTS',setup_run/'events.json')
 monkeypatch.setattr(r,'assert_freeze',lambda:None)
 monkeypatch.setattr(r,'PAIRS',(('new','old'),))
 card=dict.fromkeys(('question','mechanism','rival','expected','alternative','check'),'valid')
 for arm in ('old','new','native'):
  def make(*args,arm=arm):return {'id':'V01','arm':arm,'packet':{'a':1},'usage':[],'model_turn_count':1,'answer_presence':'yes','card':{**card,'question':arm}}
  monkeypatch.setattr(r,'call_worker',make);r.generate_one(({'id':'V01'},arm))
 rows={'id':'V01','arms':{arm:{'record_sha256':r.sha(setup_run/f'V01_{arm}.json')} for arm in r.ARMS}}
 (setup_run/'budget_ledger.json').write_text(json.dumps({'rows':[rows]}))
 prompts=[]
 def judge(prompt):
  prompts.append(prompt)
  return {'exit':0,'messages':[json.dumps([{'id':'V01','winner':'tie','reason':'equal'}])],'usage':{}}
 monkeypatch.setattr(r,'judge_call',judge)
 r.judge();r.judge()
 assert len(prompts)==2
 rows=[json.loads(p.split('\n',1)[1])[0] for p in prompts]
 assert rows[0]['A']==rows[1]['B'] and rows[0]['B']==rows[1]['A']
