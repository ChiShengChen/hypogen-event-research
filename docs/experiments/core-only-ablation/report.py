import csv,json
from pathlib import Path
from scipy.stats import binomtest
P=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def write(name,rows):
 with (P/name).open('w') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
base=P.parent/'coretrial'
records=list(csv.DictReader((base/'cases.csv').open()));cases=[]
for old in (r for r in records if r['arm']=='C'):
 i=old['id'];f=P/'results'/f'{i}.O.v.json';changed=f.exists()
 v=read(f)['result']['label'] if changed else old['prediction']
 s=read(P/'results'/f'{i}.O.s.json')['result'] if changed else dict(sufficient=int(old['sufficient']),reason=old['reason'])
 w=next(r for r in records if r['id']==i and r['arm']=='W')
 cases.append(dict(id=i,label=old['label'],changed=changed,Wcorrect=int(w['correct']),Ccorrect=int(old['correct']),Ocorrect=int(v==old['label']),Csufficient=int(old['sufficient']),Osufficient=int(s['sufficient']),Cverdict=old['prediction'],Overdict=v,Creason=old['reason'],Oreason=s['reason']))
assert len(cases)==24 and sum(r['changed'] for r in cases)==9
write('cases.csv',cases)
cost=[]
for arm in ['core','extra']:
 us=[read(f)['receipt']['usage'] for f in (base/'results').glob(f'*.{arm}.json')]
 u={k:sum(x[k] for x in us) for k in ('input_tokens','cached_input_tokens','cache_write_input_tokens','output_tokens')}
 assert u['cache_write_input_tokens']==0 and all(x['input_tokens']<272000 for x in us)
 usd=(u['input_tokens']-.95*u['cached_input_tokens']+5*u['output_tokens'])/1e6
 cost.append(dict(stage=arm,calls=len(us),**u,standard_usd=usd))
write('cost.csv',cost)
summary=[]
for k in ('correct','sufficient'):
 a=[r['O'+k]-r['C'+k] for r in cases];w=a.count(1);l=a.count(-1)
 summary.append(dict(metric=k,full=sum(r['C'+k] for r in cases),core_only=sum(r['O'+k] for r in cases),wins=w,losses=l,p=binomtest(w,w+l).pvalue if w+l else 1))
write('paired.csv',summary)
out=['# 移除限定句的配對消融','','PR #52 的 24 案沿用凍結核心句與找不到核心句時的原始詞窗。9 案移除共 12 個限定句與其對應網址，再由原版 Terra V1、Sol 分開盲評。其餘 15 案證據相同，沿用原評分。歷史 C 與本次 O 各一個樣本，模型取樣及服務時點也可能影響翻轉；回放不足以證明等效。','','|指標|含限定句|只保留核心句|改善／退步|配對精確雙側 p|','|---|---:|---:|---:|---:|']
for r in summary:out.append(f"|{r['metric']}|{r['full']}/24|{r['core_only']}/24|{r['wins']}/{r['losses']}|{r['p']:.4f}|")
out+=['','## 原有效果保留情形','']
for name,pred,k in [('原先比等詞數固定詞窗多判對的 8 案',lambda r:r['Ccorrect']>r['Wcorrect'],'Ocorrect'),('原先充分的 4 案',lambda r:r['Csufficient'],'Osufficient')]:
 subset=[r for r in cases if pred(r)];loss=[r['id'] for r in subset if not r[k]]
 out.append(f"- {name}，保留 {len(subset)-len(loss)}/{len(subset)}。失去的案例："+('、'.join(loss) or '無')+'。')
out+=['','## 選句成本','','|步驟|回條數|輸入 tokens|其中快取讀取|輸出 tokens|估算 USD|','|---|---:|---:|---:|---:|---:|']
for r in cost:out.append('|{stage}|{calls}|{input_tokens}|{cached_input_tokens}|{output_tokens}|{standard_usd:.5f}|'.format(**r))
out+=['',f"刪除 extra 約減少 {100*cost[1]['standard_usd']/sum(r['standard_usd'] for r in cost):.1f}% 選句費用。按 Terra 標準短上下文每百萬 tokens 一般輸入 $1、快取讀取 $0.05、輸出 $5 換算。此估算採成功回條，排除判定及評審；服務帳單與端到端成本未量測。[官方單價](https://developers.openai.com/api/docs/models/gpt-6.1-terra)",'','[逐案前後標籤與盲評理由](cases.csv) · [配對比較](paired.csv) · [成本](cost.csv) · [重現資料](audit.zip)']
(P/'README.md').write_text('\n'.join(out)+'\n')
with (P/'README.md').open('a') as f:
 f.write("""
## 版本決策

停止例行補限定句可省下約三分之一選句成本，但本輪未達原先要求的逐案保留條件。av-342 的盲評理由指出刪除後的摘錄缺少廣告對象身分；av-260 則出現分歧，移除後 Terra 判錯、Sol 反而認為證據充分。單次模型判讀不足以確立刪句造成的因果機制。保留現行預設，將「只有主張所需對象或範圍仍缺失時才補句」列為新案例的候選策略。
""")
