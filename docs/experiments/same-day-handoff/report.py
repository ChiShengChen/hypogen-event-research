import csv,json,statistics
from pathlib import Path
from urllib.parse import urlsplit
from scipy.stats import binomtest
P=Path(__file__).resolve().parent;g=P/'generation'
read=lambda p:json.loads(p.read_text())
def obj(k):return read(g/(k+'.json'))
def csvout(name,rs):
 with (P/name).open('w') as f:
  w=csv.DictWriter(f,fieldnames=rs[0]);w.writeheader();w.writerows(rs)
def receipt(f):
 actions=[];usage=[]
 for l in f.open():
  try:r=json.loads(l)
  except ValueError:continue
  v=r.get('item',{})
  if r.get('type')=='item.completed' and v.get('type')=='web_search':actions.append(v['action'])
  if r.get('type')=='turn.completed':usage.append(r['usage'])
 return dict(actions=actions,usage=usage)
if list(g.glob('*.log')):
 (P/'receipts.json').write_text(json.dumps({f.stem:receipt(f) for f in g.glob('*.log')}))
rc=read(P/'receipts.json')
def norm(u):
 p=urlsplit(u.strip());return (p.netloc.lower().removeprefix('www.'),p.path.rstrip('/'),p.query)
def interval(s,n):
 c=binomtest(s,n).proportion_ci();return f'{s/n:.1%} [{c.low:.1%}, {c.high:.1%}]'
cards=read(P/'inputs/cards.json');rs=[];n=len(cards);ix={}
for item in cards:
 e=item['event'];i=e['id'];arms=obj(i+'-arms');pack={a:obj(k+'-packet') for a,k in arms.items()}
 assert {k:v for k,v in pack['T'].items() if k!='observable_at_filing'}==pack['C']
 for a,key in arms.items():
  rule=obj(key+'-rule');check=obj(key+'-check');aud=obj(key+'-audit');feas=obj(key+'-feas')
  acts=rc[key+'-check']['actions'];ads=rc[key+'-audit']['actions']
  q=sum(len(v.get('queries') or [v.get('query')]) for v in acts if v.get('type')=='search')
  elapsed=read(g/(key+'-check.timing'))[1]-read(g/(key+'-rule.timing'))[0]
  matched=bool(aud['verified_url']) and norm(aud['verified_url']) in {norm(s['url']) for s in check['sources']}
  broad=bool(aud['success'] and matched and acts and ads and 0<elapsed<=3600)
  r=dict(id=i,issuer=e['target'],arm=a,key=key,before=pack[a]['before'],prediction=pack[a]['prediction_180d'],observable=pack[a].get('observable_at_filing'),rule=rule['change_condition'],feasible=int(feas['feasible']),feasibility_reason=feas['reason'],queries=q,web_actions=len(acts),audit_actions=len(ads),seconds=round(elapsed,2),researcher_changed=int(check['changed']),audit_success=int(aud['success']),verified_url=aud['verified_url'],url_matched=int(matched),reason=aud['reason'],locator=aud['locator'],uncapped=int(broad),success=int(broad and q<=6))
  rs.append(r);ix[i,a]=r
csvout('cases.csv',rs)
lines=['# 同一個 Hypogen 首選題，傳遞公告日觀測是否有用？','','重跑 PR #54 的 12 家歷史發行人。每案均沿用 V12 原本第一名，兩組共享同一題卡、180 天預測及先寫好的營運暫判。實驗組只多收到一個離線生成的「公告日可查觀測」欄位。兩組都重新鎖定條件、查證並盲核。','','|查證員收到的題面|一小時內可覆核改判|命中率（精確 95% CI）|事前條件被判當日可查|','|---|---:|---:|---:|']
for a,name in [('C','原題＋180 天預測'),('T','再加公告日可查觀測')]:
 arm=[r for r in rs if r['arm']==a];s=sum(r['success'] for r in arm);lines.append(f"|{name}|{s}/{n}|{interval(s,n)}|{sum(r['feasible'] for r in arm)}/{n}|")
pairs=[]
for metric in ('success','feasible','uncapped'):
 dif=[ix[e['event']['id'],'T'][metric]-ix[e['event']['id'],'C'][metric] for e in cards]
 w=dif.count(1);l=dif.count(-1);p=binomtest(w,w+l).pvalue if w+l else 1.
 pairs.append(dict(metric=metric,win=w,loss=l,delta_pp=100*(w-l)/n,p=p))
csvout('paired.csv',pairs)
lines+=['','## 配對差值','','|指標|改善|退步|差（百分點）|雙側精確 McNemar p|','|---|---:|---:|---:|---:|']
for r,label in zip(pairs,['可覆核改判（主要）','當日可查（次要）','不計查詢次數上限之敏感度']):
 lines.append(f"|{label}|{r['win']}|{r['loss']}|{r['delta_pp']:+.1f}|{r['p']:.4f}|")
unique={r['key']:r for r in rs};excess=sum(r['queries']>6 for r in unique.values())
lines+=['','## 方法與限制','',f"實際有 {len(unique)} 份查證題面，{excess} 份超過六查詢；有 {sum(not (r['web_actions'] and r['audit_actions']) for r in unique.values())} 份缺查證或覆核的 web 回條。查證時間中位數 {statistics.median(r['seconds'] for r in unique.values()):.1f} 秒。以一小時與六查詢為上限，可提早結束。成功須由獨立 Astra 回合查核原始來源，支持查證員事先找到且跨越門檻的新證據；覆核的 URL 必須出現在原查證紀錄。查詢次數依工具回條計。",'','可查性由另一個看不到搜尋結果的 Astra 回合依題面日期及鎖定條件判定，衡量可行性而非實際命中。額外觀測由 Terra 根據題面推導，未查證前不視為事實。兩組查證員能看到自己的題面，審核員看不到分組名或額外欄位，但可能從改判條件推知方法。這是前次實驗後做的開發集回放，各組單次取樣；尚無跨新公司驗證或真人覆核。','']
for e in cards:
 i=e['event']['id'];t=ix[i,'T'];c=ix[i,'C']
 if t['success']!=c['success']:
  lines.append(f"- {t['issuer']}（{i}）：對照 {c['success']}，傳遞觀測 {t['success']}。實驗組盲核：{t['reason']}")
lines+=['','[逐案盲審及來源](cases.csv) · [配對結果](paired.csv) · [封存協定](protocol.md) · [可重現紀錄](audit.zip)']
(P/'README.md').write_text('\n'.join(lines)+'\n')
with (P/'README.md').open('a') as f:
 f.write("""
## 結論與失敗案例

傳遞欄位後多出四個被評為公告日可查的門檻，只有一個實際觸發。其餘三案中，SolarMax 與 Liquidia 未揭露足以按鎖定口徑拆分的費用；Wilhelmina 則能查到可比數字，但結果支持維持原判。另有兩家公司產不出忠於原題的當日觀測，保留於分母。10 個收到非空觀測的案例中仍有 6 個條件被判當日不可查。例如 Verano 提供當期費用比較，查證員卻把正式改判門檻寫成等待下一季結果。可執行的下一個單一變更，是直接封存並沿用當日改判條件，同時獨立保存 180 天預測的驗證條件。兩項配對差異均未達顯著，預設流程維持原版。
""")
