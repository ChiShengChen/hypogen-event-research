"""Three-arm live comparison. No rerolls; source and inputs frozen before model use."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,json,os,platform,random,re,shutil,subprocess,sys,tempfile,time
from datetime import datetime,timezone
ROOT=Path(__file__).resolve().parents[3];HERE=Path(__file__).resolve().parent
OLD=Path(os.environ.get('HYP_BENCH_OLD_ROOT','/tmp/hypogen-base-236')).resolve()
EXPECTED_OLD='a371631d472c6afbac5275483490fb0b9645b8b3'
EVENTS=HERE/'events.json';WORKER=HERE/'worker.py';INPUT_LIMIT=18000;OUTPUT_LIMIT=2048
ARMS=('old','new','native');PAIRS=(('new','old'),('new','native'),('old','native'));SEED=530444

def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canonical(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def objsha(v):return hashlib.sha256(canonical(v).encode()).hexdigest()
def snap():
 def pyfiles(root):return {str(p.relative_to(root)):sha(p) for p in sorted((root/'research_app').rglob('*.py'))}
 return {'events':sha(EVENTS),'protocol':sha(HERE/'PROTOCOL.md'),'worker':sha(WORKER),'runner':sha(Path(__file__)),'dedup':sha(HERE/'dedup.json'),'source_audit':sha(HERE/'SOURCE_AUDIT.md'),'packets':sha(HERE/'frozen_packets.json'),'collection':sha(HERE/'collection.json'),'old_source':pyfiles(OLD),'new_source':pyfiles(ROOT)}
def assert_freeze():
 if read(HERE/'freeze.json')['hashes']!=snap():raise RuntimeError('Frozen data or code changed; comparison invalid')
def call_worker(event,arm,mode):
 event={**event,'_bench_collected_at':read(HERE/'collection.json')['collected_at']}
 root=OLD if arm=='old' else ROOT
 env=dict(os.environ,PYTHONPATH=str(root)+':/tmp/hypogen-test-deps')
 p=subprocess.run([sys.executable,str(WORKER)],cwd='/tmp',input=json.dumps({'event':event,'arm':arm,'mode':mode},ensure_ascii=False),text=True,capture_output=True,env=env,timeout=420)
 try:r=json.loads(p.stdout)
 except json.JSONDecodeError:r={'fatal':'worker did not return a JSON response','stderr_tail':p.stderr[-700:]}
 if p.returncode or 'fatal' in r:raise RuntimeError(r.get('fatal','worker failed')+' '+r.get('stderr_tail',''))
 return r

def freeze():
 if (HERE/'freeze.json').exists():raise RuntimeError('Refusing to replace freeze')
 head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=OLD,text=True).strip()
 dirty=subprocess.check_output(['git','status','--porcelain','--','research_app'],cwd=OLD,text=True)
 if head!=EXPECTED_OLD or dirty:raise RuntimeError('Old baseline is not the exact clean #236 source')
 cases=read(EVENTS)
 if not cases or len({e['id'] for e in cases})!=len(cases):raise ValueError('Invalid case IDs')
 for e in cases:
  if not all(e.get(k) for k in ('id','target','industry','as_of','source_title','source_quote','url')):raise ValueError('Missing source metadata')
  if e.get('source_access')!='opened' or not str(e.get('quote_kind','')).startswith('verbatim_fragment'):raise ValueError('Source is not a verified direct quote')
 write(HERE/'collection.json',{'collected_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'publication_time_precision':'date only; conservative end of date in UTC'})
 packets={}
 metric_cases=[]
 for e in cases:
  old=call_worker(e,'old','packet')['packet'];new=call_worker(e,'new','packet')['packet']
  if old!=new:raise RuntimeError('STOP: old and new model-visible packets differ for '+e['id'])
  packets[e['id']]=old
  if old.get('visible_metric_candidates'):metric_cases.append(e['id'])
 if not metric_cases:raise RuntimeError('STOP: no source excerpt produced timestamp-qualified visible_metric_candidates')
 write(HERE/'frozen_packets.json',packets)
 meta={'old_commit':head,'hashes':snap(),'n':len(cases),'model':os.environ.get('RESEARCH_CODEX_MODEL','gpt-6.2-astra'),'sectors':sorted({e['industry'] for e in cases}), 'qualification':{'input':INPUT_LIMIT,'output':OUTPUT_LIMIT,'semantics':'ex-post only, not actual cap'},'pairings':PAIRS,'random_seed':SEED,'verified_visible_metric_case_ids':metric_cases,'environment':{'python':sys.version,'platform':platform.platform(),'codex_binary_sha256':sha(Path('/opt/codex/bin/codex')),'launcher_sha256':sha(Path(shutil.which('codex'))),'codex_version':subprocess.check_output(['codex','--version'],text=True).strip()}}
 write(HERE/'freeze.json',meta);print('frozen:',len(cases),'cases; all old/new model-visible packets match',flush=True)

def generate_one(task):
 event,arm=task;path=HERE/f"{event['id']}_{arm}.json"
 if path.exists():raise RuntimeError('Refusing overwrite '+str(path))
 try:r=call_worker(event,arm,'generate')
 except Exception as e:r={'id':event['id'],'arm':arm,'error':'infrastructure: '+str(e),'model_turn_count':0,'usage':[],'elapsed_seconds':None,'model_messages':[]}
 frozen=read(HERE/'frozen_packets.json')[event['id']]
 if r.get('packet') is not None and r['packet']!=frozen:r['protocol_violation']='generated packet differs from freeze'
 write(path,r);print(event['id'],arm,'usable' if 'card' in r else 'failure',flush=True)

def status(r):
 usage=r.get('usage',[]);issues=[]
 if r.get('model_turn_count')!=1 or len(usage)!=1:issues.append('missing_or_extra_completed_turns')
 inp=usage[0].get('input_tokens') if len(usage)==1 else None;out=usage[0].get('output_tokens') if len(usage)==1 else None
 if type(inp) is not int or type(out) is not int or inp<0 or out<0:issues.append('missing_usage')
 else:
  if inp>INPUT_LIMIT:issues.append('input_over_limit')
  if out>OUTPUT_LIMIT:issues.append('output_over_limit')
 if 'card' not in r:issues.append('no_usable_card')
 if r.get('protocol_violation'):issues.append('information_protocol_violation')
 return {'eligible':not issues,'issues':issues,'input':inp,'output':out}
def budget():
 assert_freeze();out=HERE/'budget_ledger.json'
 if out.exists():raise RuntimeError('Refusing replace ledger')
 rows=[]
 for e in read(EVENTS):
  d={'id':e['id'],'arms':{}}
  for arm in ARMS:
   p=HERE/f"{e['id']}_{arm}.json";r=read(p)
   if r.get('protocol_violation'):raise RuntimeError('information protocol violation')
   d['arms'][arm]={'record_sha256':sha(p),**status(r)}
  rows.append(d)
 write(out,{'input_limit':INPUT_LIMIT,'output_limit':OUTPUT_LIMIT,'kind':'post-hoc qualification only; not enforced spending cap','rows':rows})
 print('full denominator ledger frozen; no successful answers redrawn',flush=True)

def judge_call(prompt):
 cmd=['codex','exec','-m',os.environ.get('RESEARCH_CODEX_MODEL','gpt-6.2-astra'),'--ephemeral','--skip-git-repo-check','--sandbox','read-only','-c','project_doc_max_bytes=0','-c','features.shell_tool=false','-c','web_search="disabled"','-c','model_reasoning_effort="low"','--json','-']
 try:
  with tempfile.TemporaryDirectory() as wd:p=subprocess.run(cmd,cwd=wd,input=prompt,text=True,capture_output=True,timeout=450)
 except subprocess.TimeoutExpired:return {'error':'timeout'}
 ev=[]
 for line in p.stdout.splitlines():
  try:ev.append(json.loads(line))
  except json.JSONDecodeError:continue
 msgs=[e['item']['text'] for e in ev if e.get('type')=='item.completed' and e.get('item',{}).get('type')=='agent_message']
 return {'exit':p.returncode,'messages':msgs,'usage':next((e.get('usage') for e in reversed(ev) if e.get('type')=='turn.completed'),None),'session_hash':hashlib.sha256(next((e['thread_id'] for e in ev if e.get('type')=='thread.started'),'').encode()).hexdigest()}

def judge():
 assert_freeze();ledger=read(HERE/'budget_ledger.json')
 for row in ledger['rows']:
  for arm in ARMS:
   if sha(HERE/f"{row['id']}_{arm}.json")!=row['arms'][arm]['record_sha256']:raise RuntimeError('Generated output changed after ledger')
 cases=read(EVENTS);packets=read(HERE/'frozen_packets.json');rng=random.Random(SEED);private={};tasks=[]
 for left,right in PAIRS:
  key=left+'_'+right;data=[];missing=[]
  for e in cases:
   a=read(HERE/f"{e['id']}_{left}.json");b=read(HERE/f"{e['id']}_{right}.json")
   if 'card' not in a or 'card' not in b:
    missing.append({'id':e['id'],left:'card' in a,right:'card' in b});continue
   data.append({'id':e['id'],'packet':packets[e['id']],'left':a['card'],'right':b['card'],'left_first':rng.randrange(2)})
  private[key]={'left':left,'right':right,'mapping_first':{x['id']:x['left_first'] for x in data},'missing':missing}
  if not data:continue
  for rep in range(2):
   rows=[]
   for x in data:
    a,b=(x['left'],x['right']) if x['left_first']^rep else (x['right'],x['left'])
    rows.append({'id':x['id'],'event_packet':x['packet'],'A':a,'B':b})
   prompt='你是獨立盲評員，不猜系統身分。僅依提供的事件資料逐題評估 A、B 假說卡：證據是否確實、機制與競爭解釋是否區別、公開查核是否可行、問題能否改變營運判斷。不能用事後知識。兩者差不多或都差請 tie。只輸出 JSON 陣列，每列 {"id":"...","winner":"A"或"B"或"tie","reason":"具體一句話"}。\n'+json.dumps(rows,ensure_ascii=False,separators=(',',':'))
   (HERE/f'judge_prompt_{key}_{rep}.txt').write_text(prompt+'\n');tasks.append((key,rep,prompt))
 write(HERE/'judge_freeze.json',{'pairs':private,'prompt_sha256':{f'{k}_{i}':sha(HERE/f'judge_prompt_{k}_{i}.txt') for k,i,_ in tasks},'seed':SEED})
 def go(t):
  key,rep,prompt=t;r=judge_call(prompt);write(HERE/f'judge_{key}_{rep}.json',r);print('judge',key,rep,flush=True);return (key,rep,r)
 with ThreadPoolExecutor(3) as ex:results=list(ex.map(go,tasks))
 result_map={(k,i):r for k,i,r in results};summaries={}
 for key,info in private.items():
  left,right=info['left'],info['right'];ids=list(info['mapping_first']);votes=[]
  if not ids:summaries[key]={'paired':[],'missing':info['missing']};continue
  for rep in range(2):
   r=result_map[(key,rep)]
   if r.get('exit')!=0 or len(r.get('messages',[]))!=1:raise ValueError('judge failed; save error and do not redraw')
   s=r['messages'][0].strip();s=re.sub(r'^```(?:json)?\s*','',s);s=re.sub(r'\s*```$','',s);data=json.loads(s)
   if len(data)!=len(ids) or {x['id'] for x in data}!=set(ids):raise ValueError('judge IDs mismatch')
   decoded={}
   for x in data:
    side=x['winner'];first=bool(info['mapping_first'][x['id']]^rep)
    if side not in ('A','B','tie'):raise ValueError('judge vote invalid')
    winner='tie' if side=='tie' else (left if ((side=='A')==first) else right)
    decoded[x['id']]={'winner':winner,'reason':x.get('reason','')}
   votes.append(decoded)
  rows=[]
  for i in ids:
   a,b=votes[0][i],votes[1][i]
   rows.append({'id':i,'vote0':a,'vote1':b,'outcome':a['winner'] if a['winner']==b['winner'] and a['winner']!='tie' else 'undecided'})
  summaries[key]={'paired':rows,'missing':info['missing']}
 write(HERE/'summary.json',summaries)
 print(json.dumps(summaries,ensure_ascii=False,indent=2))

if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='freeze':freeze()
 elif mode=='generate':
  assert_freeze();cases=read(EVENTS)
  with ThreadPoolExecutor(4) as ex:list(ex.map(generate_one,[(e,a) for e in cases for a in ARMS]))
  assert_freeze()
 elif mode=='budget':budget()
 elif mode=='judge':judge()
 else:raise ValueError(mode)
