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
lines=['# Hypogen 多立場提問在三個公開資料集的跨模型比較','','每套取 16 個案例，每案每臂產生三個英文主問。主要指標為人工參考問題中，能被三個主問涵蓋的比例（逐案平均）。Sol 依「回答這個問題能否回答參考問題的核心」判定，全體候選匿名打散、反序再評，兩次取平均。參考題每案至少二題、至多六題。','','|資料集|模型|直接提問|Hypogen|差值，百分點 [配對 95% CI]|Holm p|','|---|---|---:|---:|---:|---:|']
for r in stats:lines.append(f"|{r['group']}|{r['model']}|{r['D']:.1%}|{r['H']:.1%}|{100*r['delta']:+.1f} [{100*r['lo']:+.1f}, {100*r['hi']:+.1f}]|{r['holm']:.4f}|")
lines+=['','## 適用範圍','','直接臂與 Hypogen 臂有相同語言、主問數、輸出格式、模型與資料，皆不開檢索。Hypogen 臂使用專案多立場提示的英文適配，將反問、替代機制等設計要求在內部使用。本表不評完整 V12、回答正確率、查證結果、論文新穎性或成本。通用直接提示是一個基線，不能代表所有加強提示。每案每臂一次生成，兩次次序盲評都由同一評審模型完成；每批四案共享推論。一套只抽 16 案，公開資料可能被模型看過。人類寫的參考問題未必窮盡有用提問，較深入但偏離參考焦點的問題也可能低分。','','統計使用逐案配對的完整符號置換、九格 Holm 校正與兩萬次逐案例 bootstrap；區間是逐格未校正區間。次序敏感性保存在 comparisons.csv。既有 12 家公告盲測衡量評審偏好，不能將其勝率與本表覆蓋率合併。','',
'[ClaimDecomp 論文](https://aclanthology.org/2022.emnlp-main.229/) · [AVeriTeC](https://fever.ai/dataset/averitec.html) · [Qasper 論文](https://aclanthology.org/2021.naacl-main.365/) · [PR #45](https://github.com/ChiShengChen/hypogen-event-research/pull/45)']
(P/'README.md').write_text('\n'.join(lines)+'\n')
resources=[]
for group in dict.fromkeys(r['group'] for r in rows):
 indices=[j for j,r in enumerate(rows) if r['group']==group]
 for m in models:
  for a in 'DH':
   records=[json.loads((P/'records'/f'g{j}_{m}_{a}.json').read_text()) for j in indices[::4]]
   qs=[q for rec in records for x in rec['result']['rows'] for q in x['questions']]
   resources.append(dict(group=group,model=m,arm=a,questions=len(qs),over_30_words=sum(len(q.split())>30 for q in qs),input_tokens=sum(rec['receipt']['usage']['input_tokens'] for rec in records),output_tokens=sum(rec['receipt']['usage']['output_tokens'] for rec in records)))
save('resources.csv',resources)
with (P/'README.md').open('a') as f:
 pos=sum(r['delta']>1e-12 for r in stats);neg=sum(r['delta']< -1e-12 for r in stats)
 better=sum(r['delta']>0 and r['holm']<.05 for r in stats);worse=sum(r['delta']<0 and r['holm']<.05 for r in stats)
 f.write(f'\n\n## 本輪結論\n\n九組中 {pos} 組點估計較高、{neg} 組較低；校正後顯著較高 {better} 組，顯著較低 {worse} 組。不要以九格的結果推論跨模型絕對排名。每臂目標每問最多 30 個英文詞；實際有 {sum(r["over_30_words"] for r in resources)}/864 個問題超過，保留原始輸出計分。\n')
with (P/'README.md').open('a') as f:
 f.write('\nQasper 整體覆蓋偏低。例如一篇表格轉文字論文的人類提問關心最強模型及比較基線，Hypogen＋Luna 的首題則追問移除歷史資料後的消融與時間洩漏。後者可作研究追問，也可能完全錯過參考清單。角色偏好與特定參考覆蓋應分別呈現。\n\n[逐案分數](cases.csv) · [配對統計](comparisons.csv) · [資源回條摘要](resources.csv) · [完整封存](audit.zip)\n')
