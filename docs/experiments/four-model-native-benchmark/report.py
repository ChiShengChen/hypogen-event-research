from pathlib import Path
import csv,itertools,json
import numpy as np
from bench import rows,score,models,gen,key
P=Path(__file__).resolve().parent
def save(n,rs):
 with (P/n).open('w') as f:
  w=csv.DictWriter(f,fieldnames=rs[0]);w.writeheader();w.writerows(rs)
votes=[]
for j,r in enumerate(rows):
 ballots=[score((j,f)) for f in (0,1)]
 for m in models:
  ds=[b[m+'D'] for b in ballots];hs=[b[m+'H'] for b in ballots]
  votes.append(dict(group=r['group'],case=r['id'],model=m,ref_count=len(r['refs']),D=np.mean(ds),H=np.mean(hs),delta0=hs[0]-ds[0],delta1=hs[1]-ds[1],delta=np.mean(hs)-np.mean(ds)))
save('cases.csv',votes)
stats=[]
for group in dict.fromkeys(r['group'] for r in rows):
 for m in models:
  rs=[r for r in votes if r['group']==group and r['model']==m];n=len(rs);diff=np.array([r['delta'] for r in rs])
  signs=np.array(list(itertools.product([-1,1],repeat=n)),dtype=np.int8)
  perm=(signs*diff).mean(axis=1);p=np.mean(abs(perm)>=abs(diff.mean())-1e-12)
  b=np.random.default_rng(5906).choice(diff,(20000,n)).mean(axis=1);lo,hi=np.quantile(b,[.025,.975])
  stats.append(dict(group=group,model=m,n=n,D=np.mean([r['D'] for r in rs]),H=np.mean([r['H'] for r in rs]),delta=diff.mean(),lo=lo,hi=hi,p=p,holm=0.,order1=np.mean([r['delta0'] for r in rs]),order2=np.mean([r['delta1'] for r in rs])))
last=0.
for i,r in enumerate(sorted(stats,key=lambda r:r['p'])):
 last=max(last,min(1,r['p']*(len(stats)-i)));r['holm']=last
save('comparisons.csv',stats)
lines=['# 四種模型搭配 Hypogen 的公開提問 benchmark','','同一案例、同一模型，配對比較直接提問（D）與 Hypogen 多立場提問（H）。分數是人工參考問題的平均覆蓋率。','','|資料集|模型|直接|Hypogen|差值百分點 [95% CI]|Holm p|','|---|---|---:|---:|---:|---:|']
for r in stats:
 lines.append(f"|{r['group']}|{r['model']}|{r['D']:.1%}|{r['H']:.1%}|{100*r['delta']:+.1f} [{100*r['lo']:+.1f}, {100*r['hi']:+.1f}]|{r['holm']:.4f}|")
resources=[]
for m in models:
 for a in 'DH':
  records=[gen((j,m,a)) for j in range(len(rows))]
  receipts=[c['receipt'] for r in records for c in r['calls']]
  resources.append(dict(model=m,arm=a,valid=sum(r['error'] is None for r in records),bundles=len(records),calls=len(receipts),mean_seconds=sum(c['seconds'] for c in receipts)/len(records),mean_input_tokens=sum(c['usage']['input_tokens'] for c in receipts)/len(records),mean_output_tokens=sum(c['usage']['output_tokens'] for c in receipts)/len(records)))
save('resources.csv',resources)
lines+=['','## 實驗設計與限制','',(P/'protocol.md').read_text(),'','## 產生完整三組提問的資源用量','','|模型|組別|通過驗證 / 48|呼叫次數|平均秒數|平均輸入 tokens|平均輸出 tokens|','|---|---|---:|---:|---:|---:|---:|']
for r in resources:
 lines.append(f"|{r['model']}|{r['arm']}|{r['valid']}|{r['calls']}|{r['mean_seconds']:.1f}|{r['mean_input_tokens']:.0f}|{r['mean_output_tokens']:.0f}|")
(P/'README.md').write_text('\n'.join(lines)+'\n')
