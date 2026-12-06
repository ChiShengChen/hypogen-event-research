import csv,json,hashlib,statistics
from pathlib import Path
import numpy as np
from scipy.stats import binomtest
P=Path(__file__).resolve().parent;g=P/'generation'
def read(p):return json.loads(p.read_text())
def obj(k):return read(g/(k+'.json'))
def csvout(name,rows):
 with (P/name).open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def extract(p):
 actions=[];usage=[]
 for line in p.open():
  try:r=json.loads(line)
  except ValueError:continue
  if r.get('type')=='turn.completed':usage.append(r['usage'])
  if r.get('type')=='item.completed' and r.get('item',{}).get('type')=='web_search':actions.append(r['item']['action'])
 return dict(actions=actions,usage=usage)
logs=list(g.glob('*.log'))
if logs:(P/'receipts.json').write_text(json.dumps({f.stem:extract(f) for f in logs}))
receipts=read(P/'receipts.json')
def timing(k):return read(g/(k+'.timing'))
def searches(k):
 return sum(len(act.get('queries') or [act.get('query','')]) for act in receipts[k]['actions'] if act.get('type')=='search')
rows=[];events=read(P/'inputs/events.json');changes=0
for e in events:
 i=e['id'];sel=obj(i+'-allocation');changes+=int(sel['old_id']!=sel['new_id'])
 assert sel['old_id']==sel['pool'][0] and sel['new_id'] in sel['pool']
 for arm,h in sel['arms'].items():
  pri=obj(h+'-prior');audit=obj(h+'-audit');check=obj(h+'-check');elapsed=timing(h+'-check')[1]-timing(h+'-prior')[0]
  assert type(audit['success'])==bool
  wc=len(receipts[h+'-check']['actions']);wa=len(receipts[h+'-audit']['actions']);num=searches(h+'-check')
  ok=int(bool(audit['success'] and audit.get('verified_url') and wc and wa and 0<elapsed<=3600))
  rows.append(dict(case=i,issuer=e['target'],arm=arm,card=h,success=ok,strict_six=ok*int(num<=6),queries=num,search_actions=wc,audit_actions=wa,seconds=round(elapsed,2),before=pri.get('before'),condition=pri.get('change_condition'),reason=audit.get('reason'),url=audit.get('verified_url'),locator=audit.get('data')))
csvout('cases.csv',rows);ix={(r['case'],r['arm']):r for r in rows}
names={'A':'V12 原排序','B':'競爭解釋與可查觀測排序','T':'Terra 一般反思'}
lines=['# 固定候選，改變 Hypogen 的首選規則','','12 家不同發行人的 2024 年歷史 SEC 10-Q，輸入僅含公告日、來源、當季與對應去年單季營業利益。觀察期 180 日。三組使用相同的查證和盲核程序。同家公司、相同題面共用查證；不同題面各自先鎖定改判門檻。','','|方法|一小時內可覆核改判|命中率（精確 95% CI）|查證中位秒數|','|---|---:|---:|---:|']
for a,name in names.items():
 sub=[r for r in rows if r['arm']==a];n=len(sub);s=sum(r['success'] for r in sub);c=binomtest(s,n).proportion_ci()
 lines.append(f"|{name}|{s}/{n}|{s/n:.1%} [{c.low:.1%}, {c.high:.1%}]|{statistics.median(r['seconds'] for r in sub):.0f}|")
lines+=['','## 同公司配對','','|新排序對照|僅新排序命中|僅對照命中|命中率差，百分點 [95% CI]|精確雙側 p|','|---|---:|---:|---:|---:|']
pairs=[]
for a in 'AT':
 d=np.array([ix[e['id'],'B']['success']-ix[e['id'],a]['success'] for e in events]);w=int(sum(d==1));l=int(sum(d==-1));lo,hi=np.quantile(np.random.default_rng(5406).choice(d,(20000,len(d))).mean(1),[.025,.975]);p=binomtest(w,w+l).pvalue if w+l else 1.
 pairs.append(dict(control=a,wins=w,losses=l,delta_pp=100*d.mean(),lo_pp=100*lo,hi_pp=100*hi,p=p))
 lines.append(f"|{names[a]}|{w}|{l}|{100*d.mean():+.1f} [{100*lo:+.1f}, {100*hi:+.1f}]|{p:.4f}|")
csvout('paired.csv',pairs)
uniq={r['card']:r for r in rows};over=[k for k,r in uniq.items() if r['queries']>6];no_web=[k for k,r in uniq.items() if not r['search_actions'] or not r['audit_actions']]
lines+=['','## 選擇與資源','','新選擇規則只可從同一組 V12 入圍 ID 中選擇；查證員收不到排序理由。Terra 一般反思組自行生成三題再反思排序。',f"新規則改選 {changes}/{len(events)} 案。三組共 {len(uniq)} 個不同題面，每個題面只查一次。額外排序共 {len(events)} 次 Terra 呼叫。查證時限從事前判斷開始到查證輸出，覆核耗時另計。{len(over)} 個題面超過建議六查詢；{len(no_web)} 個題面缺少查證或覆核 web 操作回條。六查詢硬上限的敏感度（超過算失敗）："+'、'.join(f"{a} {sum(r['strict_six'] for r in rows if r['arm']==a)}/12" for a in 'ABT')+'。','','## 解讀範圍','','主要比較 B 對 A；B 對 T 為次要。配對區間按發行人 bootstrap 20,000 次；p 值為雙側精確 McNemar。歷史申報回放、單次模型生成與模型盲核，不能排除模型事前熟悉歷史結果。資料不是即時前瞻試驗。這次測試只更換排名，無法估計改寫假說或更換檢索器的效果。題卡、鎖定門檻、來源定位及逐案票均可從封存包複算。']
(P/'README.md').write_text('\n'.join(lines)+'\n')
selector_turns=[turn for e in events for turn in receipts[e['id']+'-rank']['usage']]
usage={k:sum(t.get(k,0) for t in selector_turns) for k in ['input_tokens','cached_input_tokens','output_tokens']}
with (P/'README.md').open('a') as f:
 f.write('\n## 額外排序用量與逐案改選\n\n')
 seconds=[timing(e['id']+'-rank')[1]-timing(e['id']+'-rank')[0] for e in events]
 f.write(f"新排序器共 {len(selector_turns)} 次完成回條；輸入 {usage['input_tokens']:,} tokens（其中快取讀取 {usage['cached_input_tokens']:,}），輸出 {usage['output_tokens']:,} tokens；每案額外排序中位耗時 {statistics.median(seconds):.1f} 秒。\n\n")
 for e in events:
  i=e['id'];r=obj(i+'-allocation')
  if r['old_id']!=r['new_id']:
   old=ix[i,'A'];new=ix[i,'B']
   f.write(f"- {e['target']}：原排序 {old['success']}、新排序 {new['success']}。新題查證覆核理由：{new['reason']}\n")
# Post-hoc qualitative coding of the frozen pre-search conditions, distinct from the outcome.
today={'485e9f9f04f78e54','51c6d2b50b8cf0fb','daba366c364b8c64'}
other={'27cd50c486186f73','0b48c9261209a986'}
codes=[]
for h,r in uniq.items():
 kind='當日資料可計算' if h in today else '其他未來事件或披露' if h in other else '依賴後續季報或季度結果'
 codes.append(dict(card=h,issuer=r['issuer'],classification=kind,condition=r['condition']))
csvout('thresholds.csv',codes)
with (P/'README.md').open('a') as f:
 f.write('\n## 事後診斷與版本決策\n\n31 個獨立的事前改判條件中，逐條判讀有 26 個要求後續季報或季度結果，2 個指向其他未來事件或披露，3 個允許用當日已公開資料計算。此分類是事後單次判讀，見 thresholds.csv。當日尚未產生的數字無法由限時搜尋找回。這同時涉及候選題的預測時距、題卡只傳遞四個欄位，以及下游設定門檻時未明確要求使用當日觀測；本輪無法單獨歸因於排序器。三組皆零命中，配對 bootstrap 區間退化，不能證明等效。維持 V12 預設。下一版應分欄封存「180 天預測」及「公告日已可觀察且足以改判的訊號」，並把後者傳給查證員；若全部候選都缺當日訊號，允許棄選。這牽涉題卡與流程，需另行對照。\n')
