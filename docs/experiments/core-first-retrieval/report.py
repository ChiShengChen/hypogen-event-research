import collections,csv,json,hashlib,statistics
from pathlib import Path
from scipy.stats import binomtest
P=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_text())
def csvout(name,rows):
 with (P/name).open('w') as f:
  writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
def ci(k,n):
  c=binomtest(k,n).proportion_ci()
  return f'{k}/{n} [{100*c.low:.1f}, {100*c.high:.1f}]'
rows=[];modes=collections.Counter();meta=[];select_usage=[];calls=0;extras_present=0
manifest=read(P/'manifest.json')
for r in manifest:
 i=r['id'];folder=P/'results'
 if (folder/f'{i}.packets.json').exists():
  b=read(folder/f'{i}.packets.json');info={'modes':b['modes'],'arms':{}}
  for a,items in b['arms'].items():
   info['arms'][a]=[dict(question=q['question'],url=q['url'],words=len(q['passage'].split()),digest=hashlib.sha256(q['passage'].encode()).hexdigest()) for q in items]
 else:info=read(folder/f'{i}.metadata.json')
 for step in ('core','extra'):
  f=folder/f'{i}.{step}.json'
  if f.exists():select_usage.append(read(f)['receipt'])
 modes.update(info['modes']);extras_present+=int('qualified' in info['modes'])
 distinct=set()
 for j in range(3):
  w,c=info['arms']['W'][j],info['arms']['C'][j]
  assert (w['question'],w['words'])==(c['question'],c['words'])
 for a,items in info['arms'].items():
  distinct.add(tuple((q['digest'],q['url']) for q in items))
  for j,q in enumerate(items):meta.append(dict(id=i,arm=a,slot=j,mode=info['modes'][j],**q))
  s=read(folder/f'{i}.{a}.s.json')['result'];v=read(folder/f'{i}.{a}.v.json')['result']
  rows.append(dict(id=i,arm=a,label=r['label'],correct=int(v['label']==r['label']),prediction=v['label'],sufficient=int(s['sufficient']),words=sum(q['words'] for q in items),reason=s['reason']))
 calls+=2*len(distinct)
csvout('cases.csv',rows);csvout('packet-index.csv',meta);n=len(manifest);ix={(r['id'],r['arm']):r for r in rows}
lines=['# 保留核心原句後補限定條件：新案例配對盲測','','本輪 24 個 AVeriTeC 新 ID，支持及反駁各 12 案。排除歷次 ID、同篇查核報告及達到字元相似度門檻的近重複，其他兩類沒有通過篩選的剩餘案例。每案各組使用相同三題。W 與 C 逐題實際詞數完全相同。','','|方法|Sol 判證據充分（95% CI，%）|Terra V1 判對（95% CI，%）|支持召回|反駁召回|每案平均詞數|','|---|---:|---:|---:|---:|---:|']
for a,name in [('W','固定詞窗，等詞數'),('C','核心原句＋可選限定句'),('F','固定詞窗，原始長度')]:
 group=[r for r in rows if r['arm']==a];by=[sum(r['correct'] for r in group if r['label']==k) for k in ['Supported','Refuted']]
 lines.append(f"|{name}|{ci(sum(r['sufficient'] for r in group),n)}|{ci(sum(r['correct'] for r in group),n)}|{by[0]}/12|{by[1]}/12|{statistics.mean(r['words'] for r in group):.1f}|")
lines+=['','## 逐案配對差值','','改善與退步均以同案的兩個二元結果計算。主要終點為 C 相對 W 的充分性。邊際比率區間採 Clopper–Pearson，配對比較用雙側精確 McNemar。','','|對照|指標|改善|退步|差值（百分點）|p|','|---|---|---:|---:|---:|---:|']
pairs=[]
for a in 'WF':
 for metric,name in [('sufficient','充分性'),('correct','判對')]:
  diff=[ix[r['id'],'C'][metric]-ix[r['id'],a][metric] for r in manifest];wins=diff.count(1);loss=diff.count(-1)
  pv=binomtest(wins,wins+loss).pvalue if wins+loss else 1.
  pairs.append(dict(control=a,metric=metric,wins=wins,losses=loss,delta_pp=100*(wins-loss)/n,p=pv))
  lines.append(f'|C−{a}|{name}|{wins}|{loss}|{100*(wins-loss)/n:+.1f}|{pv:.4f}|')
csvout('paired.csv',pairs)
tokens=sum(r['usage'].get('input_tokens',0) for r in select_usage);completion=sum(r['usage'].get('output_tokens',0) for r in select_usage)
lines+=['','## 實際選取與成本','',f"共 {3*n} 題，{modes['core-only']} 題只保留核心句，{modes['qualified']} 題在核心句後補限定句（涉及 {extras_present} 案），{modes['fallback']} 題因找不到直接對應的原句而使用原始詞窗。語意選句額外呼叫 Terra {len(select_usage)} 次，成功回條記錄 {tokens:,} 個輸入與 {completion:,} 個輸出 tokens（含回條計入的快取輸入）。盲評與判定實際有 {calls} 次獨立呼叫；同案完全相同的證據包共用評分。",'','## 實驗方法與限制','','先用凍結的 BM25 候選與最多 18 個原句選核心，選句器只能回傳索引或棄選。程式鎖定核心索引，再以第二次獨立推論從剩餘字數內選取同一主張的限定、範圍或反證；找不到則留白。核心句逐字依原順序保留（空白正規化）。實驗組沒有外加生成的事實。各臂分開盲呈，評審只看到題面、摘錄與網址。評審是模型，且各臂只評一次。已知詞窗長度可能因配平而受損，所以另列未縮短詞窗 F。兩類小樣本只能衡量此整套檢索；無法單獨歸因於限定句。未對第三方知識庫逐頁重新核對時點。','','[逐案判定及盲評理由](cases.csv) · [配對差值](paired.csv) · [證據索引](packet-index.csv) · [封存規則](protocol.md) · [重現封存包](audit.zip)']
(P/'README.md').write_text('\n'.join(lines)+'\n')
with (P/'README.md').open('a') as f:
 f.write("""
## 結論與判讀

相同逐題詞數下，核心句策略多判對八案、零案退步；和未裁短詞窗相比仍多判對七案。判對是次要終點，表中 p 值未作多重比較校正。主要終點僅新增四個充分證據包，配對檢定未達 0.05。八個新增判對中，只有 av-140、av-364 同時從證據不足變成充分。其餘六案的判定仍欠缺盲審對證據充分性的認可。這輪支持將方法納入更大盲測；正式替換預設或宣稱限定句有獨立效果，還需額外驗證。下一個可區分機制的對照，是固定同一核心句，只切換「補限定句」與「不補」，並將成功取回核心句與沒有取回的案例預先分層。
""")
