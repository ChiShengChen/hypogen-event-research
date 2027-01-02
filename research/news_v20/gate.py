"""V19 calibration, frozen before new outcomes."""
from collections import defaultdict
from random import Random
from statistics import mean
from research.news_v19.score import verified,replay
from research.news_v19.sources import packet
from research_app.news_v15 import regime
from research_app.news_v16 import history

def calibrate():
 data,labels,raw,decoded=verified()
 rows,_=replay(data,labels,raw,decoded,'token')
 bins=defaultdict(lambda:defaultdict(list))
 for r in rows:
  if r['published']>='2026-01-01':continue
  f=packet(data[r['symbol']],r['i'])
  key='shift' if regime(history(f))['alert'] else 'stable'
  bins[key][r['symbol']].append(r['scores']['astra']-r['scores']['det'])
 out={}
 for key in ('stable','shift'):
  a=[mean(v) for v in bins[key].values()]
  rng=Random(2020)
  draws=sorted(mean(rng.choices(a,k=len(a))) for _ in range(10000)) if a else []
  lower=draws[249] if draws else None
  out[key]=dict(companies=len(a),cases=sum(len(v) for v in bins[key].values()),gain=mean(a) if a else None,lower=lower,enabled=bool(len(a)>=10 and lower>0))
 return out
if __name__=='__main__':
 import json
 print(json.dumps(calibrate(),indent=2))
