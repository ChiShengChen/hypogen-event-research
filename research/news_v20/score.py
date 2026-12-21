"""Replay locked correction policy against a single frozen native answer."""
import json,time
from statistics import mean
from random import Random
from research.news_v20.trial import ROOT,read,build,jobs,digest,CAP
from research.news_v20.gate import calibrate
from research.news_v19.score import loss,cost
from research.news_v19.sources import packet
from research_app.news_v14 import verify,midpoint,mix
from research_app.news_v15 import regime
from research_app.news_v16 import history
from research_app.news_v19 import forecast

def score():
 import tiktoken
 enc=tiktoken.get_encoding('o200k_base')
 m=read('manifest.json'); data=read('releases.json'); prompts,labels=build(data); raw=read('seal.json')
 for f,h in m['files'].items():
  if digest((ROOT/f).read_text())!=h:raise ValueError(f)
 if prompts!=read('prompts.json') or set(raw)!=set(jobs(prompts)):raise ValueError('archive')
 if len({r['thread_hash'] for r in raw.values()})!=len(raw):raise ValueError('session')
 if calibrate()!=read('calibration.json'):raise ValueError('calibration')
 decoded={}
 for key,v in raw.items():
  k,model,j=key.split('-')
  if v['sha']!=digest(prompts[k]) or v['model']!=model or v['tokens']!=len(enc.encode_ordinary(v['reply'])):raise ValueError(key)
  try:r=json.loads(v['reply']) if v['allowed'] and v['tokens']<=CAP else None
  except ValueError:r=None
  decoded[key]=r if type(r)==list and len(r)==6 else [None]*6
 out=[]; time_ns=0
 for row in labels:
  firm=data[row['symbol']];i=row['i']; f=packet(firm,i); origin,target=firm['rows'][i:i+2]
  if origin['date']<'2026-01-01' or origin['date']>=target['date']:raise ValueError('time')
  key=row['keys']['native']+'-astra-0'; answer=decoded[key][row['pos']]
  try:d=verify(answer);invalid=False
  except (ValueError,TypeError,ArithmeticError):d=[(1.,midpoint(f['history'][-1]))];invalid=True
  t=time.perf_counter_ns(); state='shift' if regime(history(f))['alert'] else 'stable'; enabled=read('calibration.json')[state]['enabled'] and not invalid
  new=mix(d,forecast(f)['final'],.25) if enabled else d
  time_ns+=time.perf_counter_ns()-t
  y=100*target['sales']/origin['sales']
  out.append(dict(**row,cut=origin['date'],published=target['date'],actual=y,answer=answer,invalid=invalid,state=state,intervened=enabled,astra=loss(d,y),hypogen=loss(new,y),source=target['url']))
 groups={t:[r for r in out if r['symbol']==t] for t in data}
 delta=[mean(r['astra']-r['hypogen'] for r in rs) for rs in groups.values()]
 rng=Random(2020); boot=sorted(mean(rng.choices(delta,k=len(delta))) for _ in range(10000)); a=mean(r['astra'] for r in out); h=mean(r['hypogen'] for r in out); n=len(out); k=max(1,n//10)
 return dict(n=n,companies=len(groups),astra=a,hypogen=h,gain=a-h,ci=[boot[249],boot[9749]],interventions=sum(r['intervened'] for r in out),invalid=sum(r['invalid'] for r in out),worst_astra=mean(sorted(r['astra'] for r in out)[-k:]),worst_hypogen=mean(sorted(r['hypogen'] for r in out)[-k:]),model_calls=len(raw),estimated_api_usd=sum(cost(v) for v in raw.values()),input_tokens=sum(v['usage']['input_tokens'] for v in raw.values()),output_tokens=sum(v['usage']['output_tokens'] for v in raw.values()),rows=out)
if __name__=='__main__':print(json.dumps(score(),ensure_ascii=False,allow_nan=False,separators=(',',':')))
