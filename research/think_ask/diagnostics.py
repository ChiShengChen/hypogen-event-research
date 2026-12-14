import numpy as np, csv, gzip, json, hashlib
from pathlib import Path
from collections import defaultdict
import matplotlib.pyplot as plt
with open('preprocessing.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['year','region','grid','changed','raw_winners','grid_winners'])
    for r in csv.DictReader(open('kwr.csv')):
        x=np.array([int(r[k]) for k in 'PVF'])
        z=x.clip(-4,4)
        def winners(x): return ''.join(k for k,a in zip('PVF',x) if abs(a)==abs(x).max())
        w.writerow([r['year'],r['region'],z.tolist(),(x!=z).any(),winners(x),winners(z)])
with open('usage.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['file','model','seconds','input','cached','output','reasoning','usd','sha256'])
    for p in sorted(Path('.').glob('*.json')):
        a=json.loads(p.read_text())
        t=a['cost']['usage']
        w.writerow([p,a['model'],a['cost']['seconds'],t['input_tokens'],t['cached_input_tokens'],t['output_tokens'],t['reasoning_output_tokens'],'unknown',hashlib.sha256(p.read_bytes()).hexdigest()])
res=defaultdict(lambda:defaultdict(dict))
with gzip.open('paths.csv.gz','rt') as f:
    for r in csv.DictReader(f):
        res[r['domain']][r['seed'],r['id']][r['method']]=float(r['utility'])
with open('external.csv','w') as f:
    w=csv.writer(f,lineterminator='\n')
    w.writerow(['domain','comparator','delta','lower','upper'])
    for ds in ['iris','wine']:
        g=list(res[ds].values())
        idx=np.random.default_rng(803).integers(len(g),size=(10000,len(g)))
        for m in g[0]:
            d=np.array([r['proposed']-r[m] for r in g])
            w.writerow([ds,m,*np.round([d.mean(),*np.quantile(d[idx].mean(1),[.025,.975])],8)])
a=np.loadtxt('centers.csv',skiprows=1,delimiter=',')
fig,ax=plt.subplots(figsize=(6.6,2.55),layout='constrained')
ax.bar(a[:,0],100*a[:,7],color='#12695d')
ax.axhline(1,ls='--',color='#b4491f')
ax.text(0,.87,'Planning price',ha='center',color='#b4491f')
ax.set(xticks=[-13,-10,-7,-4,0,4,7,10,13],xlabel='Observed sum center',ylabel='Planning gain (points)',ylim=(0,1.22))
fig.savefig('paper/gain.png',dpi=230)
