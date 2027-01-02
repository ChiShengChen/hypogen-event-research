"""Strictly counterbalanced blind re-evaluation of frozen PR #233 answer cards.

This is a secondary analysis of old outputs, not a new data or generation run.
Usage: CODEX_HOME=<authenticated configuration directory> python evaluate.py
Inputs: ../fresh_event_blind/{cases,S??_native,S??_hypogen}.json
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = Path(__file__).resolve().parent
IN = HERE.parent / 'fresh_event_blind'
CASES = json.loads((IN/'cases.json').read_text())

def bytes_sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text())
def cli(prompt):
 cmd = ['codex','exec','-m','gpt-6.2-astra','--ephemeral','--skip-git-repo-check','--sandbox','read-only','-c','project_doc_max_bytes=0','-c','features.shell_tool=false','-c','web_search="disabled"','-c','model_reasoning_effort="low"','--json','-']
 with tempfile.TemporaryDirectory() as wd:
  proc=subprocess.run(cmd, cwd=wd, env=os.environ.copy(),input=prompt,text=True,capture_output=True,timeout=450)
 events=[]
 for line in proc.stdout.splitlines():
  try: events.append(json.loads(line))
  except json.JSONDecodeError: continue
 msgs=[e['item']['text'] for e in events if e.get('type')=='item.completed' and e.get('item',{}).get('type')=='agent_message']
 return {'exit':proc.returncode,'messages':msgs,'usage':next((e.get('usage') for e in reversed(events) if e.get('type')=='turn.completed'),None),'session_hash':hashlib.sha256(next((e['thread_id'] for e in events if e.get('type')=='thread.started'),'').encode()).hexdigest(),'stderr':proc.stderr[-500:] if proc.returncode else ''}

def main():
 rng=random.Random(271923); first={}; cases=[]; source_hashes={'cases':bytes_sha(IN/'cases.json')}; missing=[]
 for c in CASES:
  npath=IN/f"{c['id']}_native.json"; hpath=IN/f"{c['id']}_hypogen.json"
  source_hashes[npath.name]=bytes_sha(npath);source_hashes[hpath.name]=bytes_sha(hpath)
  n,h=read(npath),read(hpath)
  if 'card' not in n or 'card' not in h:
   missing.append({'id':c['id'],'native_available':'card' in n,'hypogen_available':'card' in h});continue
  first[c['id']]=rng.choice([0,1])
  cases.append({'id':c['id'],'event':c['event_text'],'native':n['card'],'hypogen':h['card']})
 protocol={'model':'gpt-6.2-astra','source_sha256':source_hashes,'seed':271923,'case_order':[c['id'] for c in cases], 'missing':missing,'metric':'two judges agree on a method, otherwise undecided; failures excluded from quality only and reported as availability','blinding':'only event and A/B cards provided; second order is exact reverse; same model is judge in fresh sessions; this is not expert review or an accuracy test','first_map':first}
 (HERE/'frozen_input.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2)+'\n')
 prompts=[]
 for rep in range(2):
  rows=[]
  for c in cases:
   h_first=first[c['id']] ^ rep
   a,b=(c['hypogen'],c['native']) if h_first else (c['native'],c['hypogen'])
   rows.append({'id':c['id'],'event':c['event'],'A':a,'B':b})
  prompts.append('你是獨立盲評員。只根據事件與候選卡，不猜測系統身分或使用事後資訊。檢查證據是否確實、機制與競爭解釋是否區別、公開查核是否可行、問題是否能改變營運判斷。若兩者差不多請選 tie。回答唯一 JSON 陣列，每筆 {"id":"...","winner":"A"或"B"或"tie","reason":"具體一句話"}。\n'+json.dumps(rows,ensure_ascii=False,separators=(',',':')))
 # First persist anonymized inputs and assignments before either judgement.
 for i,p in enumerate(prompts): (HERE/f'prompt_{i}.txt').write_text(p+'\n')
 with ThreadPoolExecutor(2) as ex: results=list(ex.map(cli,prompts))
 votes=[]
 for rep,r in enumerate(results):
  (HERE/f'judge_{rep}.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
  if r['exit'] != 0 or len(r['messages'])!=1: raise RuntimeError(f'judge {rep} transport/message failure; retain and report failure, no reroll')
  msg=r['messages'][0].strip()
  if msg.startswith('```'):
   msg='\n'.join(msg.splitlines()[1:-1])
  data=json.loads(msg)
  if not isinstance(data,list) or len(data)!=len(cases):raise ValueError('Incomplete vote list')
  if {x['id'] for x in data}!={c['id'] for c in cases}:raise ValueError('Invalid IDs')
  parsed={}
  for x in data:
   side=x['winner']
   if side not in ('A','B','tie'):raise ValueError('Invalid winner')
   is_h=bool(first[x['id']] ^ rep)
   winner='tie' if side=='tie' else ('hypogen' if ((side=='A')==is_h) else 'native')
   parsed[x['id']]={'winner':winner,'reason':x.get('reason','')}
  votes.append(parsed)
 summary=[]
 for c in cases:
  a,b=(v[c['id']] for v in votes)
  summary.append({'id':c['id'],'vote0':a,'vote1':b,'outcome':a['winner'] if a['winner']==b['winner'] and a['winner']!='tie' else 'undecided'})
 (HERE/'summary.json').write_text(json.dumps({'cases':summary,'missing':missing},ensure_ascii=False,indent=2)+'\n')
 print(json.dumps(summary,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
