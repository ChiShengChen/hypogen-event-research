"""Reconstruct all tables from saved generations and blinded ballots."""
import csv, itertools, json
from pathlib import Path
from statistics import median
import numpy as np

root=Path(__file__).resolve().parent
inputs=json.loads((root/'inputs.json').read_text())
levels=['Sol']
rng=np.random.default_rng(4406)
def read(i,m,a):
    p=root/'records'/f'{i}-{m}-{a}.json'
    return json.loads(p.read_text()) if p.exists() else None
def csvout(name,rows):
    with (root/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def exact(x):
    deviations=np.array(x)-.5
    flips=np.array(list(itertools.product([-1,1],repeat=len(x))))
    return np.mean(np.abs(flips@deviations)>=abs(deviations.sum())-1e-12)
def interval(x):
    return np.quantile(rng.choice(x,size=(20000,len(x))).mean(axis=1),[.025,.975])
pairs=[]; results=[]; resources=[]
for m in levels:
    data=[]
    for i in inputs:
        a,b=read(i,m,'dh'),read(i,m,'hd')
        if not (a and b):continue
        v=[{'left':0,'tie':.5,'right':1}[a['ballot']['choice']],
           {'left':1,'tie':.5,'right':0}[b['ballot']['choice']]]
        row=dict(event=i,issuer=inputs[i]['target'],model=m,direct_left=v[0],hypogen_left=v[1],score=sum(v)/2)
        data.append(row);pairs.append(row)
    x=[r['score'] for r in data]
    if not x: continue
    lo,hi=interval(x)
    results.append(dict(model=m,n=len(x),preference=np.mean(x),lo=lo,hi=hi,
                        wins=x.count(1),ties=sum(r['direct_left']==r['hypogen_left']==.5 for r in data),
                        losses=x.count(0),order_disagreements=sum(r['direct_left']!=r['hypogen_left'] for r in data),
                        p=exact(x)))
    for arm in ['direct','hypogen']:
        rec=[v for i in inputs if (v:=read(i,m,arm))]
        def usage(r,k):return sum(c['usage'][k] for c in r['calls'])
        resources.append(dict(model=m,arm=arm,n=len(rec),valid=sum(r['valid'] for r in rec),
                              calls=sum(len(r['calls']) for r in rec),
                              median_seconds=median(sum(c['seconds'] for c in r['calls']) for r in rec),
                              mean_input=np.mean([usage(r,'input_tokens') for r in rec]),
                              mean_cached=np.mean([usage(r,'cached_input_tokens') for r in rec]),
                              mean_output=np.mean([usage(r,'output_tokens') for r in rec])))
assert len(pairs)==12
csvout('issuer_pairs.csv',pairs)
csvout('preferences.csv',results)
csvout('resources.csv',resources)
