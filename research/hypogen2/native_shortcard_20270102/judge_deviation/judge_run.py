"""Pre-register a judge-only configuration deviation, then verify remote before use."""
import hashlib,json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
STUDY=ROOT.parent/'native-study-runner'
sys.path.insert(0,str(STUDY))
import run_benchmark as r
from state import Store, exclusive_run
original_get_store=r.get_store
FREEZE=ROOT/'judge_freeze.json'
def digest(p):return r.sha(p)
def paths():
 ret={}
 for e in r.read(r.EVENTS):
  for arm in r.ARMS:
   key=e['id']+'_'+arm
   for path in (STUDY/(key+'.json'),STUDY/'journal'/(key+'.attempt.json'),STUDY/'journal'/(key+'.result.json')):
    ret[str(path.relative_to(STUDY))]=digest(path)
 return ret
def assert_generation():
 original=r.read(STUDY/'freeze.json')
 if original['hashes']!=r.snap():raise RuntimeError('generation freeze content changed')
 for e in r.read(r.EVENTS):
  for arm in r.ARMS:
   key=e['id']+'_'+arm;state,x=original_get_store().inspect(key)
   if state!='finished' or x!=r.read(STUDY/(key+'.json')):raise RuntimeError('generation journal mismatch')
   r.validate_generation(x,e,arm)
def assert_judge_freeze():
 f=r.read(FREEZE);assert_generation()
 if f['generation_freeze_sha256']!=digest(STUDY/'freeze.json') or f['records']!=paths():raise RuntimeError('generation changed')
 if f['ledger_sha256']!=digest(STUDY/'budget_ledger.json') or f['ledger_sha256']!=digest(ROOT/'budget_ledger.json'):raise RuntimeError('budget ledger changed')
 if f['judge_runner_sha256']!=digest(Path(__file__)) or f['judge_protocol_sha256']!=digest(ROOT/'PROTOCOL.md'):raise RuntimeError('judge protocol changed')
 if f['judge_runtime']!=r.runtime():raise RuntimeError('judge runtime changed')
def freeze():
 if FREEZE.exists():raise RuntimeError('refuse freeze overwrite')
 if (ROOT/'judge_journal').exists():raise RuntimeError('judge journal already exists')
 assert_generation()
 # Budget classification does not call a model and preserves every case.
 r.assert_freeze=assert_generation
 with exclusive_run(STUDY/'journal'):
  if not (STUDY/'budget_ledger.json').exists():r.budget()
  else:
   ledger=r.read(STUDY/'budget_ledger.json')
   for row in ledger['rows']:
    for arm in r.ARMS:
     path=STUDY/(row['id']+'_'+arm+'.json');expected={'record_sha256':digest(path),**r.status(r.read(path))}
     if row['arms'][arm]!=expected:raise RuntimeError('ledger mismatch')
 (ROOT/'budget_ledger.json').write_bytes((STUDY/'budget_ledger.json').read_bytes())
 f={'purpose':'judge-only environment deviation; generation freeze unchanged',
    'generation_freeze_sha256':digest(STUDY/'freeze.json'), 'records':paths(),
    'ledger_sha256':digest(STUDY/'budget_ledger.json'),
    'judge_runner_sha256':digest(Path(__file__)),'judge_protocol_sha256':digest(ROOT/'PROTOCOL.md'),
    'judge_runtime':r.runtime(),'original_judge_rules':'original run_benchmark.py judge(), paired anonymized six-field cards with swapped positions and single concurrency',
    'seed':r.SEED,'old_environment_deviation':'judge config hash differs from generation pre-registration'}
 with FREEZE.open('x') as fh:json.dump(f,fh,ensure_ascii=False,indent=2);fh.write('\n');fh.flush();os.fsync(fh.fileno())
 print('judge freeze prepared; no model calls')
def published():
 remote=os.environ.get('HYP_STUDY_REMOTE','https://github.com/ChiShengChen/hypogen-event-research.git')
 branch=os.environ['HYP_STUDY_FREEZE_BRANCH'];folder=os.environ['HYP_JUDGE_REMOTE_PATH']
 # Reuse original branch/domain validation and published generation freeze gate.
 generation_head=r.assert_published()
 ref='refs/heads/'+branch;env=dict(os.environ,GIT_TERMINAL_PROMPT='0')
 if env.get('CODEX_PROXY_CERT'):env['GIT_SSL_CAINFO']=env['CODEX_PROXY_CERT']
 with tempfile.TemporaryDirectory(prefix='hyp-judge-verify-') as d:
  subprocess.run(['git','init','--bare','-q',d],check=True,env=env)
  subprocess.run(['git','--git-dir',d,'fetch','--depth=1','--filter=blob:none',remote,ref],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env,timeout=120)
  head=subprocess.check_output(['git','--git-dir',d,'rev-parse','FETCH_HEAD'],text=True,env=env).strip()
  if head!=generation_head:raise RuntimeError('branch changed between freeze checks')
  for name in ('PROTOCOL.md','judge_run.py','judge_freeze.json','budget_ledger.json'):
   blob=subprocess.check_output(['git','--git-dir',d,'show',f'{head}:{folder}/{name}'],env=env,timeout=60)
   if hashlib.sha256(blob).hexdigest()!=digest(ROOT/name):raise RuntimeError('published judge freeze mismatch '+name)
  print('verified published judge freeze commit',head,flush=True)
def judge():
 assert_judge_freeze();published();r.assert_freeze=assert_judge_freeze
 def get_judge_store():
  store=Store(ROOT/'judge_journal');store.bind(digest(FREEZE));return store
 r.get_store=get_judge_store
 with exclusive_run(ROOT/'judge_journal'):r.judge()
 assert_judge_freeze()
if __name__=='__main__':
 if len(sys.argv)!=2:raise SystemExit('expected freeze or judge')
 if sys.argv[1]=='freeze':freeze()
 elif sys.argv[1]=='judge':judge()
 else:raise SystemExit('unknown command')
