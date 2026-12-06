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
 e=item['packet']['event'];i=item['id'];arms=obj(i+'-arms');pack={a:obj(k+'-packet') for a,k in arms.items()}
 assert pack['R']==pack['L']==item['packet']
 assert obj(arms['L']+'-rule')['change_condition']==(item['packet'].get('observable_at_filing') or obj(arms['R']+'-rule')['change_condition'])
 for a,key in arms.items():
  rule=obj(key+'-rule');check=obj(key+'-check');aud=obj(key+'-audit');feas=obj(key+'-feas')
  acts=rc[key+'-check']['actions'];ads=rc[key+'-audit']['actions']
  q=sum(len(v.get('queries') or [v.get('query')]) for v in acts if v.get('type')=='search')
  elapsed=read(g/(key+'-check.timing'))[1]-read(g/(key+'-check.timing'))[0]
  matched=bool(aud['verified_url']) and norm(aud['verified_url']) in {norm(s['url']) for s in check['sources']}
  broad=bool(aud['success'] and matched and acts and ads and 0<elapsed<=3600)
  r=dict(id=i,issuer=e['target'],arm=a,key=key,before=pack[a]['before'],prediction=pack[a]['prediction_180d'],observable=pack[a].get('observable_at_filing'),rule=rule['change_condition'],feasible=int(feas['feasible']),feasibility_reason=feas['reason'],queries=q,web_actions=len(acts),audit_actions=len(ads),seconds=round(elapsed,2),researcher_changed=int(check['changed']),audit_success=int(aud['success']),verified_url=aud['verified_url'],url_matched=int(matched),reason=aud['reason'],locator=aud['locator'],uncapped=int(broad),success=int(broad and q<=6))
  rs.append(r);ix[i,a]=r
csvout('cases.csv',rs)
lines=['# Hypogen 封存改判條件：新公司配對重現','','本輪重新抽選 12 家發行人。每家公司由釘版 V12 產生首選，再離線產生共用的 180 天預測、固定暫判和公告日觀測。L 將原始觀測逐字填入正式改判條件；R 讀到相同材料後自行重寫。兩組重新查證，不使用歷史票。原始觀測如為空白，兩臂共用同一新條件和結果，仍計入主要分母。','','|方法|一小時內可覆核改判|命中率及精確 95% CI|條件被判當日可查|','|---|---:|---:|---:|']
for a,name in [('R','查證員重寫'),('L','直接沿用')]:
 gr=[r for r in rs if r['arm']==a];s=sum(r['success'] for r in gr);lines.append(f"|{name}|{s}/{n}|{interval(s,n)}|{sum(r['feasible'] for r in gr)}/{n}|")
pairs=[]
for cohort,ids in [('all',[e['id'] for e in cards]),('eligible',[e['id'] for e in cards if e['packet'].get('observable_at_filing')])]:
 for metric in ['success','feasible','uncapped']:
  dif=[ix[i,'L'][metric]-ix[i,'R'][metric] for i in ids];w=dif.count(1);l=dif.count(-1);p=binomtest(w,w+l).pvalue if w+l else 1.
  pairs.append(dict(cohort=cohort,metric=metric,n=len(ids),L=sum(ix[i,'L'][metric] for i in ids),R=sum(ix[i,'R'][metric] for i in ids),wins=w,losses=l,delta_pp=100*(w-l)/len(ids),p=p))
csvout('paired.csv',pairs)
lines+=['','|比較（L−R）|直接沿用／重寫|改善／退步|差值，百分點|雙側精確 p|','|---|---:|---:|---:|---:|']
for r in pairs:
 if r['cohort']!='all' and r['metric']!='success':continue
 lines.append(f"|{r['cohort']} · {r['metric']}|{r['L']}/{r['n']}、{r['R']}/{r['n']}|{r['wins']}／{r['losses']}|{r['delta_pp']:+.1f}|{r['p']:.4f}|")
unique={r['key']:r for r in rs};exc=sum(r['queries']>6 for r in unique.values())
lines+=['','## 執行與逐案差異','',f"實際 {len(unique)} 組不同查證封包，{exc} 組超過六次查詢，{sum(not (r['web_actions'] and r['audit_actions']) for r in unique.values())} 組缺查證或覆核工具回條。查證中位 {statistics.median(r['seconds'] for r in unique.values()):.1f} 秒。覆核另計。主要終點須有既定門檻、新的當時一手證據、可核對的同一來源 URL，以及實質改判。次要可行性由獨立模型回合在查證前評分。",'']
for e in cards:
 i=e['id'];l,r=ix[i,'L'],ix[i,'R']
 if l['success']!=r['success']:
  lines.append(f"- {i} {l['issuer']}：沿用 {l['success']}、重寫 {r['success']}。沿用覆核理由：{l['reason']} 重寫覆核理由：{r['reason']}")
lines+=['','## 解讀範圍','','這批公司在本研究系列的既有事件清單中未使用過，與舊樣本屬同一季的歷史申報。使用相同模型家族及資料來源可能造成共同偏差。判定器、查證與覆核都各自使用一次模型抽樣；未進行真人複核。「當日可查」只代表在期限內可檢驗，並不表示找到支持改判的資料。比較結果不得解讀為預測準確率；此實驗只更換正式條件的產生方式。','','[逐案條件、盲評、證據與來源](cases.csv) · [配對統計](paired.csv) · [封存規則](protocol.md) · [完整紀錄](audit.zip)']
(P/'README.md').write_text('\n'.join(lines)+'\n')

prior=read(P/'inputs/comparison.json')
with (P/'README.md').open('a') as f:
 f.write('\n## 與上一輪比較\n\n|終點|PR56 沿用／重寫|新公司沿用／重寫|新公司改善／退步|新公司雙側 p|\n|---|---:|---:|---:|---:|\n')
 for metric,name in [('success','可覆核改判'),('feasible','當日可查')]:
  a=next(x for x in pairs if x['cohort']=='all' and x['metric']==metric);b=prior[metric]
  f.write(f"|{name}|{b['L']}/12、{b['R']}/12|{a['L']}/12、{a['R']}/12|{a['wins']}／{a['losses']}|{a['p']:.4f}|\n")
 a=pairs[0];direction='同方向' if a['delta_pp']>0 else '未呈現相同方向'
 f.write(f"\n新公司主要終點{direction}。新公司單獨配對檢定"+('達到' if a['p']<.05 else '未達')+'事前指定的 0.05 門檻。主結論只依新樣本，兩批樣本未合併檢定。\n')
with (P/'README.md').open('a') as f:
 f.write("""
## 這次重現了什麼

兩輪都多出四個依封存口徑獲獨立模型接受的改判，同樣沒有只在重寫組成功的公司。本輪 PetMed 兩組均成功；差異來自 EchoStar、Doma、iCoreConnect、ChromaDex。閱讀覆核理由可見，這四案主要是更新成本、虧損來源、改善幅度或能否外推，不能一概視為翻轉營運預測方向。建議在擴大採用前由真人盲核這四份配對材料，另分「驅動機制更新」與「預測方向或量級更新」。當日可查性的優勢亦同方向，但 PR56 的名義顯著性未在新樣本重現。本輪未更動預設流程。
""")
