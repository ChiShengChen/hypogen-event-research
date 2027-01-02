"""Fresh event paired CLI pilot: production auto_questions.attach vs native.

Run after events.json and code are final: python run_benchmark.py freeze;
python run_benchmark.py generate; python run_benchmark.py judge. Requires
PYTHONPATH for the repo and dependencies, authenticated CODEX_HOME, and
RESEARCH_CODEX_MODEL=gpt-6.2-astra. CLI output token ceiling is NOT enforced.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile
import time
import sys
import platform
import shutil
from pydantic import BaseModel, ConfigDict
from research_app import auto_questions as aq
from research_app.adapters import ScenarioCodex

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
EVENTS=HERE/'events.json'
CODE=sorted((ROOT/'research_app').rglob('*.py'))
SEED=530442

def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot():
 return {'events_sha256':sha(EVENTS),'runner_sha256':sha(Path(__file__)),'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in CODE}}
def assert_freeze():
 if read(HERE/'freeze.json')['hashes']!=snapshot():raise RuntimeError('Frozen inputs or implementation changed; refusing run')
class NativeCard(BaseModel):
 model_config=ConfigDict(extra='forbid')
 question:str; mechanism:str; rival:str; expected:str; alternative:str; check:str

NATIVE='你是公司基本面研究員，使用繁體中文，只根據提供資料提出一個有經濟意義、可公開查核且答案會改變公司營運判斷的研究問題。提出假說機制、競爭解釋、各自可觀察結果、查核指標與來源。不得使用外部資料或事後資訊、杜撰數字；缺資料請明說。限 1800 字以內。'

def report_for(event):
 date=event['as_of'][:10]+'T23:59:59+00:00'
 # Summarized news is not an exact disclosure quote: both arms see the same
 # unverified event and the production app correctly avoids fabricated evidence.
 return {'event_text':event['event_text'],'target':event['target'],'as_of':date,'horizon':'事件公告後一年','evidence':[], 'stance_cases':[], 'assessment':{}}

def setup():
 receipt=[]
 adapter=ScenarioCodex(audit=receipt.extend,reasoning_effort='low',call_timeout=300)
 adapter.prompt_version=18
 adapter.identity['prompt_version']=18
 adapter.token_receipts=[]
 return adapter,receipt

def generate(task):
 event,arm=task; outpath=HERE/f"{event['id']}_{arm}.json"
 if outpath.exists():raise RuntimeError('Refusing to overwrite existing trial output '+str(outpath))
 report=report_for(event); adapter,events=setup(); data=aq.context(report,1)
 out={'id':event['id'],'arm':arm,'packet':data,'method':('auto_questions.attach' if arm=='hypogen' else 'ScenarioCodex._call')}
 started=time.monotonic()
 try:
  if arm=='hypogen':
   aq.attach(report,adapter,1)
   out['compiled']=report['auto_questions']; rows=out['compiled']['selected']
   if rows:
    x=rows[0]
    out['card']={k:x[k] for k in ('question','mechanism','rival','expected','alternative')}
    out['card']['check']=x['scope']+'／'+x['metric']+'；'+x['source']+'；'+x['period']
   else:out['error']='production screening returned no card'
  else:
   result,_=adapter._call(NativeCard,NATIVE,data)
   out['card']=result.model_dump()
   if not all(v.strip() for v in out['card'].values()):raise ValueError('empty field')
 except Exception as e:out['error']=type(e).__name__+': '+str(e)
 out['elapsed_seconds']=round(time.monotonic()-started, 3)
 out['usage']=adapter.token_receipts
 out['session_hashes']=[hashlib.sha256(e['thread_id'].encode()).hexdigest() for e in events if e.get('type')=='thread.started']
 out['model_messages']=[e['item']['text'] for e in events if e.get('type')=='item.completed' and e.get('item',{}).get('type')=='agent_message']
 out['model_turn_count']=len([e for e in events if e.get('type')=='turn.completed'])
 write(outpath,out)
 print(event['id'],arm,'success' if 'card' in out else 'failure',flush=True)

def judge_call(prompt):
 command=['codex','exec','-m',os.environ.get('RESEARCH_CODEX_MODEL','gpt-6.2-astra'),'--ephemeral','--skip-git-repo-check','--sandbox','read-only','-c','project_doc_max_bytes=0','-c','features.shell_tool=false','-c','web_search="disabled"','-c','model_reasoning_effort="low"','--json','-']
 try:
  with tempfile.TemporaryDirectory() as tmp:p=subprocess.run(command,cwd=tmp,input=prompt,text=True,capture_output=True,timeout=450)
 except subprocess.TimeoutExpired:return {'error':'timeout'}
 ev=[]
 for line in p.stdout.splitlines():
  try:ev.append(json.loads(line))
  except json.JSONDecodeError:continue
 msg=[e['item']['text'] for e in ev if e.get('type')=='item.completed' and e.get('item',{}).get('type')=='agent_message']
 return {'exit':p.returncode,'messages':msg,'usage':next((e.get('usage') for e in reversed(ev) if e.get('type')=='turn.completed'),None),'session_hash':hashlib.sha256(next((e['thread_id'] for e in ev if e.get('type')=='thread.started'),'').encode()).hexdigest()}

def judge():
 allcases=read(EVENTS); paired=[];missing=[];rng=random.Random(SEED)
 for e in allcases:
  a=read(HERE/f"{e['id']}_native.json");b=read(HERE/f"{e['id']}_hypogen.json")
  if 'card' not in a or 'card' not in b:
   missing.append({'id':e['id'],'native_available':'card' in a,'hypogen_available':'card' in b});continue
  paired.append({'event':e,'native':a['card'],'hypogen':b['card'],'flip':rng.randrange(2)})
 # Freeze two input orders, source hashes and identity mapping before judging.
 prompts=[]
 for rep in range(2):
  rows=[]
  for c in paired:
   h_first=c['flip']^rep
   a,b=(c['hypogen'],c['native']) if h_first else (c['native'],c['hypogen'])
   rows.append({'id':c['event']['id'],'event':c['event']['event_text'],'A':a,'B':b})
  prompts.append('你是獨立盲評員，不猜系統身分。僅依提供的事件資料逐題評估 A、B 假說卡：證據是否確實、機制與競爭解釋是否區別、公開查核是否可行、問題能否改變營運判斷。不能用事後知識。兩者差不多或都差請 tie。只輸出 JSON 陣列，每列 {"id":"...","winner":"A"或"B"或"tie","reason":"具體一句話"}。\n'+json.dumps(rows,ensure_ascii=False,separators=(',',':')))
 for i,p in enumerate(prompts):(HERE/f'judge_prompt_{i}.txt').write_text(p+'\n')
 write(HERE/'judge_freeze.json',{'mapping_first':{c['event']['id']:c['flip'] for c in paired},'missing':missing,'prompt_sha256':[sha(HERE/f'judge_prompt_{i}.txt') for i in range(2)]})
 with ThreadPoolExecutor(2) as ex:results=list(ex.map(judge_call,prompts))
 votes=[]
 for rep,r in enumerate(results):
  write(HERE/f'judge_{rep}.json',r)
  if r.get('exit')!=0 or len(r.get('messages',[]))!=1:raise ValueError('judge failed: keep output; no reroll')
  s=r['messages'][0].strip()
  s=re.sub(r'^```(?:json)?\s*','',s);s=re.sub(r'\s*```$','',s)
  data=json.loads(s); ids=[c['event']['id'] for c in paired]
  if len(data)!=len(ids) or {x['id'] for x in data}!=set(ids):raise ValueError('bad judge IDs')
  v={}
  for x in data:
   side=x['winner']
   if side not in ('A','B','tie'):raise ValueError('bad judge vote')
   c=next(c for c in paired if c['event']['id']==x['id']);h_first=bool(c['flip']^rep)
   winner='tie' if side=='tie' else ('hypogen' if ((side=='A')==h_first) else 'native')
   v[x['id']]={'winner':winner,'reason':x['reason']}
  votes.append(v)
 rows=[]
 for c in paired:
  i=c['event']['id'];a,b=votes[0][i],votes[1][i]
  rows.append({'id':i,'vote0':a,'vote1':b,'outcome':a['winner'] if a['winner']==b['winner'] and a['winner']!='tie' else 'undecided'})
 write(HERE/'summary.json',{'paired':rows,'missing':missing})
 print(json.dumps({'paired':rows,'missing':missing},ensure_ascii=False,indent=2))

if __name__=='__main__':
 import sys
 mode=sys.argv[1]
 if mode=='freeze':
  if (HERE/'freeze.json').exists():raise RuntimeError('freeze exists')
  e=read(EVENTS);assert e and len({x['id'] for x in e})==len(e)
  write(HERE/'freeze.json',{'hashes':snapshot(),'n':len(e),'date':'2026-12-22','sectors':sorted(set(x['industry'] for x in e)),'model':os.environ.get('RESEARCH_CODEX_MODEL','gpt-6.2-astra'),'question':'Does production Hypogen generate a better hypothesis question than native Astra?','primary':'counterbalanced two-judgement concordance; abstain on disagreement, report failures separately','model_calls':'one completed per method/event; actual input, cached and output tokens measured, no enforceable token cap or equal-cost claim','source_policy':'event summary unverified in application; exact same packet in both arms; no inaccessible future context supplied','prior_version_comparison':'none; cannot establish improvement vs previous Hypogen','environment':{'python':sys.version,'platform':platform.platform(),'codex_binary_sha256':sha(Path('/opt/codex/bin/codex')),'codex_launcher_sha256':sha(Path(shutil.which('codex'))),'codex_version':subprocess.check_output(['codex','--version'],text=True).strip()}})
 elif mode=='generate':
  assert_freeze(); cases=read(EVENTS)
  with ThreadPoolExecutor(4) as ex:list(ex.map(generate,[(e,a) for e in cases for a in ('native','hypogen')]))
 elif mode=='judge':assert_freeze();judge()
 else:raise ValueError(mode)
