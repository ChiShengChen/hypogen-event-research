import os,json,subprocess,tempfile,time,hashlib,concurrent.futures,random,re,sys
from pathlib import Path
from research_app import auto_questions as aq
D=Path(__file__).resolve().parent
cases=[
('S01','SkyWater','半導體','2025-02-26','SkyWater Technology agreed to purchase Infineon’s Austin 200 mm fab and establish a long-term supply agreement.','https://www.infineon.com/press-release/2025/infxx202502-066'),
('S02','OPKO Health','生物科技','2025-10-29','ModeX Therapeutics, an OPKO Health company, entered a license and collaboration agreement with Regeneron to discover and develop multispecific antibodies.','https://www.opko.com/investors/news-events/press-releases/detail/532/opko-healths-modex-therapeutics-enters-into-research-collaboration-with-regeneron-to-develop-multispecific-antibodies-for-select-therapeutic-indications'),
('S03','United Airlines','航空','2025-09-26','The FAA certified United’s first mainline aircraft equipped with Starlink; the first commercial flight was planned for October 15.','https://united.mediaroom.com/2025-09-26-United-Receives-FAA-Certification-for-First-Starlink-Equipped-Mainline-Aircraft'),
('S04','Baker Hughes','能源設備','2025-07-29','Baker Hughes agreed to acquire Chart Industries for $210 per share in cash, with an enterprise value of $13.6 billion.','https://investors.bakerhuges.com/news/press-releases/news-details/2025/Baker-Hughes-to-Acquire-Chart-Industries-Accelerating-Energy-Industrial-Technology-Strategy-07-29-2025/default.aspx'),
('S05','nbkc bank','金融服務','2025-10-23','nbkc bank announced a strategic partnership with payments technology company Interchecks to expand its banking-as-a-service suite.','https://www.nbkc.com/in-the-news/nbkc-bank-expands-banking-service-suite-interchecks'),
('S06','Bristol Myers Squibb','製藥','2025-10-10','Bristol Myers Squibb announced the acquisition of Orbital Therapeutics, including investigational cell therapy OTX-201.','https://news.bms.com/news/details/2025/Bristol-Myers-Squibb-Strengthens-and-Diversifies-Cell-Therapy-Portfolio-with-Acquisition-of-Orbital-Therapeutics/default.aspx'),
('S07','ABM','設施服務','2025-12-17','ABM announced a definitive agreement to acquire WGNSTAR, a semiconductor workforce and equipment support company, for approximately $275 million in cash.','https://www.abm.com/news-events/semiconductor-acquisition-wgnstar'),
('S08','Cadence','電子設計自動化','2025-04-16','Cadence announced plans to acquire Arm’s Artisan foundation IP business via an asset purchase and concurrent technology license.','https://www.cadence.com/en_US/home/company/newsroom/press-releases/pr/2025/cadence-to-acquire-arm-artisan-foundation-ip-business.html')]
cases=[dict(id=i,target=t,industry=s,as_of=d,event_text=e,url=u) for i,t,s,d,e,u in cases]
(D/'cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2)+'\n')
protocol='''# Frozen protocol: fresh event hypothesis blind comparison\n\nBase bf024bf5d3880330708a6b3a45fadff38466c51a. Eight source-dated 2025 announcements across sectors, selected before generation. English event descriptions are concise paraphrases, not source quotations. Public data can be in model training; this is not a prospective test. Same event packet and one fresh gpt-6.2-astra CLI invocation per arm and case; tools and web disabled, reasoning low. Each arm is asked for one question card, with a 1,800-word ceiling; that ceiling is an instruction, not a server-enforced token cap. Hypogen uses production V18 PROMPT, Candidate and AutoBatch validation, then compile_batch(limit=1). Native Astra receives a direct instruction for the same analytical outcome. Prompts differ in length and schema, so actual token/dollar budgets are not precisely matched; log input/output usage. No retry for content failure; one retry only for transport failure without any model message. Omission, schema error or rejection is a failure and remains counted.\n\nBlind judge gets identical event and anonymized cards; two independently randomized orientations and fresh sessions using Astra, both votes must agree for decisive win, otherwise undecided. Judge rubric: correct grounding, economic mechanism and rival, actionable public check, decision-relevant falsification; no inferred outcomes or protected method identities. Score coverage separately. Small convenience sample, model-judged; not significance or CRPS and cannot establish improvement vs previous version. No event outcome labels.\n'''
(D/'PROTOCOL.md').write_text(protocol)
cmd=['codex','exec','-m','gpt-6.2-astra','--ephemeral','--skip-git-repo-check','--sandbox','read-only','-c','project_doc_max_bytes=0','-c','features.shell_tool=false','-c','web_search="disabled"','-c','model_reasoning_effort="low"','--json','-']
def cli(prompt):
 for trial in range(2):
  with tempfile.TemporaryDirectory() as wd:
   try: r=subprocess.run(cmd,cwd=wd,env=dict(os.environ,CODEX_HOME='/tmp/hblind/config'),input=prompt,capture_output=True,text=True,timeout=450)
   except subprocess.TimeoutExpired: return {'error':'timeout'}
  ev=[]
  for l in r.stdout.splitlines():
   try: ev.append(json.loads(l))
   except: pass
  msg=[x['item']['text'] for x in ev if x.get('type')=='item.completed' and x.get('item',{}).get('type')=='agent_message']
  if msg or r.returncode==0: break
  time.sleep(3)
 return {'raw': '\n'.join(msg),'exit':r.returncode,'usage':next((x.get('usage') for x in reversed(ev) if x.get('type')=='turn.completed'),None),'thread_sha256':hashlib.sha256(next((x.get('thread_id','') for x in ev if x.get('type')=='thread.started'),'').encode()).hexdigest(),'stderr':r.stderr[-400:] if r.returncode else ''}
def parse(s):
 s=s.strip();s=re.sub(r'^```(?:json)?\s*','',s);s=re.sub(r'\s*```$','',s)
 return json.loads(s)
def one(arg):
 c,arm=arg; fn=D/f'{c["id"]}_{arm}.json'
 if fn.exists(): return
 data=dict(event_text=c['event_text'],target=c['target'],as_of=c['as_of'],horizon='事件後一年',evidence=[dict(id='E1',quote=c['event_text'])],reviewed=[],finance={'calculations':[]},market=[],candidate_limit=1)
 packet=json.dumps(data,ensure_ascii=False,separators=(',',':'))
 if arm=='hypogen':
  prompt=aq.PROMPT+'\n輸出唯一 JSON，符合以下 JSON Schema。只出 1 題，限 1800 字以內。資料：'+packet+'\nSchema:'+json.dumps(aq.AutoBatch.model_json_schema(),ensure_ascii=False,separators=(',',':'))
 else:
  prompt='你是公司基本面研究員，使用繁體中文，只根據提供資料提出一個有經濟意義、可公開查核且答案會改變公司營運判斷的研究問題。提出假說機制、競爭解釋、各自可觀察結果、查核指標與來源。不得使用外部資料或事後資訊、杜撰數字；缺資料請明說。輸出唯一 JSON：{"question":"...","mechanism":"...","rival":"...","expected":"...","alternative":"...","check":"..."}。限 1800 字以內。資料：'+packet
 out=cli(prompt);out['prompt']=prompt
 try:
  obj=parse(out.get('raw',''))
  if arm=='hypogen':
   batch=aq.AutoBatch.model_validate(obj); compiled=aq.compile_batch(batch,data,1);out['compiled']=compiled
   if compiled['selected']:
    x=compiled['selected'][0];out['card']={k:x[k] for k in ['question','mechanism','rival','expected','alternative']};out['card']['check']=x['metric']+'；'+x['source']+'；'+x['period']
   else:out['error']='no selected candidate'
  else:
   out['card']={k:obj[k] for k in ('question','mechanism','rival','expected','alternative','check')}
   if not all(isinstance(v,str) and v.strip() for v in out['card'].values()):raise ValueError('empty card')
 except Exception as e:out['error']=str(e)
 fn.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print(c['id'],arm,'OK' if 'card' in out else 'FAIL',flush=True)
def judge(rep):
 rng=random.Random(482101+rep); rows=[]; mapping={}
 for c in cases:
  n=json.loads((D/f'{c["id"]}_native.json').read_text());h=json.loads((D/f'{c["id"]}_hypogen.json').read_text())
  if 'card' not in n or 'card' not in h:continue
  flip=rng.randrange(2);mapping[c['id']]=flip
  a,b=(n['card'],h['card']) if not flip else (h['card'],n['card'])
  rows.append({'id':c['id'],'event':c['event_text'],'A':a,'B':b})
 prompt='你是獨立盲評員，不猜系統身分。逐題只根據事件資料評估 A、B 的假說卡，依序考量：證據是否確實、機制與競爭解釋是否區別、公開查核是否可行、問題能否改變經營判斷。不可用事後知識。兩者差不多請 tie。只輸出 JSON 陣列，每列 {"id":"...","winner":"A 或 B 或 tie","reason":"具體一句話"}。\n'+json.dumps(rows,ensure_ascii=False)
 out=cli(prompt);out['prompt']=prompt;out['mapping']=mapping
 try:out['votes']=parse(out['raw'])
 except Exception as e:out['error']=str(e)
 (D/f'judge_{rep}.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n');print('judge',rep,flush=True)
if __name__=='__main__':
 if sys.argv[1]=='generate':
  with concurrent.futures.ThreadPoolExecutor(4) as ex:list(ex.map(one,[(c,a) for c in cases for a in ('native','hypogen')]))
 elif sys.argv[1]=='judge':
  with concurrent.futures.ThreadPoolExecutor(2) as ex:list(ex.map(judge,range(2)))
