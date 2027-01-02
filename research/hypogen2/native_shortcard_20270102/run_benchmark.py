"""Three-arm live comparison. No rerolls; source and inputs frozen before model use."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib,json,os,platform,random,re,shutil,subprocess,sys,tempfile,time
from datetime import datetime,timezone
from state import Store,UnresolvedAttempt,exclusive_run
HERE=Path(__file__).resolve().parent;ROOT=HERE/'main';OLD=HERE/'old'
REPO=Path(os.environ.get('HYP_BENCH_GIT_REPO','/workspace/scratch/b8605faed83a/hypogen-native')).resolve()
EXPECTED_OLD='99dc4c66c50ab52addc9b1d73c1f07c3deded0c5'
EXPECTED_MAIN='fc4fe52e2427b8c08141d40f479734c0003e26c5'
EVENTS=HERE/'events.json';WORKER=HERE/'worker.py';INPUT_LIMIT=18000;OUTPUT_LIMIT=2048
ARMS=('old','new','native');PAIRS=(('new','old'),('new','native'),('old','native'));SEED=530444

def read(p):return json.loads(p.read_text())
def write(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def sha(p):
 with Path(p).open('rb') as fh:return hashlib.file_digest(fh,'sha256').hexdigest()
def canonical(v):return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def objsha(v):return hashlib.sha256(canonical(v).encode()).hexdigest()
def snap():
 def pyfiles(root):return {str(p.relative_to(root)):sha(p) for p in sorted((root/'research_app').rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.pyo')}
 return {'events':sha(EVENTS),'protocol':sha(HERE/'PROTOCOL.md'),'worker':sha(WORKER),'runner':sha(Path(__file__)),'summarizer':sha(HERE/'summarize.py'),'state':sha(HERE/'state.py'),'test_state':sha(HERE/'test_state.py'),'test_protocol':sha(HERE/'test_protocol.py'),'source_audit':sha(HERE/'SOURCE_AUDIT.md'),'packets':sha(HERE/'frozen_packets.json'),'collection':sha(HERE/'collection.json'),'old_source':pyfiles(OLD),'new_source':pyfiles(ROOT)}
def runtime():
 keys=('RESEARCH_CODEX_MODEL','RESEARCH_TOKEN_EFFICIENCY','RESEARCH_TOKEN_EXTRA_BUDGET','RESEARCH_TOKEN_VALUE_CHARS','RESEARCH_TOKEN_COST_PER_100','RESEARCH_TOKEN_CACHE_DISCOUNT','RESEARCH_TOKEN_OMISSION_CHARS','RESEARCH_SEARCH_MODE','RESEARCH_MODE','RESEARCH_HYPOTHESIS_VERSION','RESEARCH_EVIDENCE_VERIFICATION','RESEARCH_EVIDENCE_REPAIR','RESEARCH_REPAIR_EXTERNAL_SEARCH','RESEARCH_REPAIR_NUMERICAL_VERIFICATION','RESEARCH_REPAIR_MAX_ROUNDS','RESEARCH_REPAIR_TOKEN_BUDGET','RESEARCH_REPAIR_LOCAL_RETRIEVAL','RESEARCH_REPAIR_REWRITE')
 values={k:os.environ.get(k) for k in keys}
 if values['RESEARCH_CODEX_MODEL']!='gpt-6.2-astra':raise RuntimeError('explicit gpt-6.2-astra required')
 if any(v is not None and (len(v)>100 or not re.fullmatch(r'[A-Za-z0-9_.+-]+',v)) for v in values.values()):raise RuntimeError('unsupported execution setting')
 config=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))/'config.toml'
 config_sha=sha(config) if config.is_file() else None
 return {'settings':values,'config_sha256':config_sha,'python':sys.version,'platform':platform.platform(),'codex_binary_sha256':sha(Path('/opt/codex/bin/codex')),'launcher_sha256':sha(Path(shutil.which('codex'))),'codex_version':subprocess.check_output(['codex','--version'],text=True).strip()}
def assert_freeze():
 frozen=read(HERE/'freeze.json')
 if frozen['hashes']!=snap():raise RuntimeError('Frozen data or code changed; comparison invalid')
 if frozen['environment']!=runtime():raise RuntimeError('Frozen execution settings changed; comparison invalid')
def assert_published():
 """Fail closed unless the exact frozen inputs already exist on a remote branch."""
 from urllib.parse import urlsplit
 remote=os.environ.get('HYP_STUDY_REMOTE','https://github.com/ChiShengChen/hypogen-event-research.git')
 branch=os.environ.get('HYP_STUDY_FREEZE_BRANCH','')
 folder=os.environ.get('HYP_STUDY_REMOTE_PATH','research/hypogen2/native_shortcard_three_arm')
 parts=urlsplit(remote)
 if parts.scheme!='https' or parts.hostname!='github.com' or parts.username or parts.password or parts.query or parts.fragment:
  raise RuntimeError('unsupported remote for public freeze verification')
 if not re.fullmatch(r'[A-Za-z0-9._/-]+',branch) or '..' in branch or branch.startswith('/') or branch.endswith('/'):
  raise RuntimeError('set a valid HYP_STUDY_FREEZE_BRANCH')
 if not re.fullmatch(r'[A-Za-z0-9._/-]+',folder) or '..' in folder or folder.startswith('/'):
  raise RuntimeError('invalid remote artifact path')
 ref='refs/heads/'+branch;env=dict(os.environ,GIT_TERMINAL_PROMPT='0')
 if env.get('CODEX_PROXY_CERT'):env['GIT_SSL_CAINFO']=env['CODEX_PROXY_CERT']
 listing=subprocess.check_output(['git','ls-remote',remote,ref],text=True,env=env,timeout=60).strip().splitlines()
 if len(listing)!=1:raise RuntimeError('remote freeze branch not uniquely found')
 published=listing[0].split()[0]
 with tempfile.TemporaryDirectory(prefix='hypogen-freeze-verify-') as d:
  subprocess.run(['git','init','--bare','-q',d],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
  subprocess.run(['git','--git-dir',d,'remote','add','origin',remote],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
  subprocess.run(['git','--git-dir',d,'fetch','--depth=1','--filter=blob:none','origin',ref],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,timeout=120)
  fetched=subprocess.check_output(['git','--git-dir',d,'rev-parse','FETCH_HEAD'],text=True,env=env).strip()
  if fetched!=published:raise RuntimeError('remote branch changed during verification')
  names=('events.json','SOURCE_AUDIT.md','PROTOCOL.md','worker.py','run_benchmark.py','freeze.json','frozen_packets.json','collection.json','summarize.py','test_protocol.py','state.py','test_state.py')
  for name in names:
   blob=subprocess.check_output(['git','--git-dir',d,'show',f'{published}:{folder}/{name}'],env=env,timeout=60)
   if hashlib.sha256(blob).hexdigest()!=sha(HERE/name):raise RuntimeError('remote freeze file mismatch: '+name)
 print('verified published freeze commit',published,flush=True)
 return published
def call_worker(event,arm,mode):
 event={**event,'_bench_collected_at':read(HERE/'collection.json')['collected_at']}
 root=OLD if arm=='old' else ROOT
 env=dict(os.environ,PYTHONPATH=str(root))
 p=subprocess.run([sys.executable,str(WORKER)],cwd=os.environ.get('TMPDIR','/tmp'),input=json.dumps({'event':event,'arm':arm,'mode':mode},ensure_ascii=False),text=True,capture_output=True,env=env,timeout=420)
 try:r=json.loads(p.stdout)
 except json.JSONDecodeError:r={'fatal':'worker_output_invalid'}
 if p.returncode or 'fatal' in r:raise RuntimeError('worker_preflight_or_transport_failed')
 return r

def freeze():
 if (HERE/'freeze.json').exists():raise RuntimeError('Refusing to replace freeze')
 # Both arms are read-only source archives; check each Git blob against its
 # real reachable commit, including non-Python application resources.
 for root,head in ((OLD,EXPECTED_OLD),(ROOT,EXPECTED_MAIN)):
  raw=subprocess.check_output(['git','ls-tree','-r','-z',head,'research_app'],cwd=REPO)
  expected={}
  for entry in raw.split(b'\0'):
   if not entry:continue
   meta,path=entry.split(b'\t',1);mode,kind,oid=meta.decode().split()
   if kind!='blob':raise RuntimeError('non-blob source entry')
   expected[path.decode()]=oid
  actual={str(p.relative_to(root)) for p in (root/'research_app').rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.pyo')}
  if actual!=set(expected):raise RuntimeError('source archive missing or extra files')
  for path,oid in expected.items():
   data=(root/path).read_bytes()
   if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()!=oid:raise RuntimeError('source archive mismatched')
 head=EXPECTED_OLD
 cases=read(EVENTS)
 if len(cases)!=12 or len({e['id'] for e in cases})!=12 or len({e['target'].strip().casefold() for e in cases})!=12:raise ValueError('Need exactly 12 unique cases and issuers')
 for e in cases:
  if not all(e.get(k) for k in ('id','target','industry','as_of','source_title','source_quote','url')):raise ValueError('Missing source metadata')
  if e.get('source_access') not in ('opened','opened_via_web_retrieval') or e.get('quote_kind') not in ('verbatim_fragment','verbatim_fragment_whitespace_normalized','verbatim_short_fragment'):raise ValueError('Source is not a verified direct quote')
  from urllib.parse import urlsplit
  u=urlsplit(e['url'])
  if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:raise ValueError('Source URL must be a public https URL without query credentials')
  published=datetime.fromisoformat(e['as_of']+'T23:59:59+00:00')
  if published>datetime.now(timezone.utc):raise ValueError('Source publication date is not safely in the past')
  if e.get('supporting_quote'):
   from urllib.parse import urlsplit
   u2=urlsplit(e.get('supporting_url',e['url']))
   if u2.scheme!='https' or not u2.hostname or u2.username or u2.password or u2.query or u2.fragment:raise ValueError('Supporting URL invalid')
   pub2=datetime.fromisoformat(e.get('supporting_as_of',e['as_of'])+'T23:59:59+00:00')
   if pub2>published:raise ValueError('Supporting document publication date is later than event cutoff')
   if pub2>datetime.now(timezone.utc):raise ValueError('Supporting document publication date is not safely in the past')
 write(HERE/'collection.json',{'collected_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'publication_time_precision':'date only; conservative end of date in UTC'})
 packets={}
 metric_cases=[]
 for e in cases:
  old=call_worker(e,'old','packet')['packet'];new=call_worker(e,'new','packet')['packet']
  if old!=new:raise RuntimeError('STOP: old and new model-visible packets differ for '+e['id'])
  packets[e['id']]=old
  if old.get('visible_metric_candidates'):metric_cases.append(e['id'])
 # Empty visible metrics are reported as a limitation, never fabricated.
 write(HERE/'frozen_packets.json',packets)
 meta={'old_commit':head,'main_commit':EXPECTED_MAIN,'hashes':snap(),'n':len(cases),'model':os.environ.get('RESEARCH_CODEX_MODEL','gpt-6.2-astra'),'sectors':sorted({e['industry'] for e in cases}), 'qualification':{'input':INPUT_LIMIT,'output':OUTPUT_LIMIT,'semantics':'ex-post only, not actual cap'},'pairings':PAIRS,'random_seed':SEED,'verified_visible_metric_case_ids':metric_cases,'environment':runtime()}
 write(HERE/'freeze.json',meta);print('frozen:',len(cases),'cases; all old/new model-visible packets match',flush=True)

def get_store():
 s=Store(HERE/'journal');s.bind(sha(HERE/'freeze.json'));return s

def validate_generation(r,event,arm):
 if not isinstance(r,dict) or r.get('id')!=event['id'] or r.get('arm')!=arm:raise UnresolvedAttempt('invalid_generation_identity')
 if r.get('packet') is not None and r['packet']!=read(HERE/'frozen_packets.json')[event['id']]:raise UnresolvedAttempt('packet_mismatch')
 if 'card' in r:
  if r.get('packet')!=read(HERE/'frozen_packets.json')[event['id']] or r.get('answer_presence')!='yes' or r.get('model_turn_count')!=1 or r.get('error'):raise UnresolvedAttempt('card_without_verified_completed_turn')
  card=r['card']; fields=('question','mechanism','rival','expected','alternative','check')
  if not isinstance(card,dict) or set(card)!=set(fields) or not all(isinstance(card[k],str) and card[k].strip() for k in fields):raise UnresolvedAttempt('invalid_card')
 if not isinstance(r.get('usage'),list):raise UnresolvedAttempt('invalid_usage')
 return r

def generate_one(task):
 event,arm=task;key=event['id']+'_'+arm;path=HERE/(key+'.json');store=get_store()
 state,prior=store.inspect(key)
 if state=='finished':
  r=validate_generation(prior,event,arm)
 else:
  store.begin(key,'generation')
  try:r=call_worker(event,arm,'generate')
  except Exception:r={'id':event['id'],'arm':arm,'error':'worker_or_infrastructure_error','model_turn_count':None,'usage':[],'elapsed_seconds':None,'answer_presence':'unknown'}
  validate_generation(r,event,arm);store.finish(key,r);r=store.inspect(key)[1]
 if path.exists():
  if read(path)!=r:raise UnresolvedAttempt('export_mismatch')
 else:write(path,r)
 print(event['id'],arm,'usable' if 'card' in r else 'failure',flush=True)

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
 if out.exists():raise RuntimeError('Ledger already exists; preserve original')
 rows=[]
 for e in read(EVENTS):
  d={'id':e['id'],'arms':{}}
  for arm in ARMS:
   p=HERE/f"{e['id']}_{arm}.json";r=read(p)
   phase,stored=get_store().inspect(e['id']+'_'+arm)
   if phase!='finished' or stored!=r:raise UnresolvedAttempt('generation_export_not_journaled')
   validate_generation(r,e,arm)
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

def immutable_text(path,text):
 if path.exists():
  if path.read_text()!=text:raise UnresolvedAttempt('immutable_artifact_mismatch')
 else:
  with path.open('x') as f:f.write(text);f.flush();os.fsync(f.fileno())

def immutable_json(path,value):
 immutable_text(path,json.dumps(value,ensure_ascii=False,indent=2)+'\n')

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
   immutable_text(HERE/f'judge_prompt_{key}_{rep}.txt',prompt+'\n');tasks.append((key,rep,prompt))
 immutable_json(HERE/'judge_freeze.json',{'pairs':private,'prompt_sha256':{f'{k}_{i}':sha(HERE/f'judge_prompt_{k}_{i}.txt') for k,i,_ in tasks},'seed':SEED})
 def go(t):
  key,rep,prompt=t;store=get_store();attempt='judge_'+key+'_'+str(rep)
  state,prior=store.inspect(attempt)
  if state=='finished':
   if prior.get('attempt_phase')!='judge' or prior.get('prompt_sha256')!=hashlib.sha256(prompt.encode()).hexdigest():raise UnresolvedAttempt('judge_identity_mismatch')
   r=prior
  else:
   store.begin(attempt,'judge')
   try:r=judge_call(prompt)
   except Exception:r={'error':'judge_infrastructure_error','usage':None}
   r['prompt_sha256']=hashlib.sha256(prompt.encode()).hexdigest();store.finish(attempt,r);r=store.inspect(attempt)[1]
  immutable_json(HERE/f'judge_{key}_{rep}.json',r);print('judge',key,rep,flush=True);return (key,rep,r)
 with ThreadPoolExecutor(1) as ex:results=list(ex.map(go,tasks))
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
 immutable_json(HERE/'summary.json',summaries)
 print(json.dumps(summaries,ensure_ascii=False,indent=2))

if __name__=='__main__':
 mode=sys.argv[1]
 if mode=='freeze':freeze()
 elif mode=='generate':
  assert_freeze();assert_published();cases=read(EVENTS)
  with exclusive_run(HERE/'journal'):
   with ThreadPoolExecutor(1) as ex:list(ex.map(generate_one,[(e,a) for e in cases for a in ARMS]))
  assert_freeze()
 elif mode=='budget':
  with exclusive_run(HERE/'journal'):budget()
 elif mode=='judge':
  assert_published()
  with exclusive_run(HERE/'journal'):judge()
 else:raise ValueError(mode)
