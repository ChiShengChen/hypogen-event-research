import csv,json,hashlib
from pathlib import Path
from scipy.stats import binomtest
P=Path(__file__).resolve().parent
read=lambda f:json.loads(f.read_text())
manifest=read(P/'manifest.json')
def write(name,rows):
 with (P/name).open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
data=[];packets=[]
for row in manifest:
 i=row['id'];p=P/'results'/f'{i}.packets.json'
 if p.exists():
  pack=read(p)
  meta={arm:[dict(question=r['question'],url=r['url'],words=len(r['passage'].split()),sha=hashlib.sha256(r['passage'].encode()).hexdigest()) for r in passage] for arm,passage in pack['arms'].items()}
 else:meta=read(P/'results'/f'{i}.metadata.json')
 for j in range(3):
  assert len({(meta[a][j]['words'],meta[a][j]['question']) for a in 'WSQ'})==1
 for arm in 'WSQ':
  rec=lambda k:read(P/'results'/f'{i}.{arm}.{k}.json')['result']
  s,v=rec('s'),rec('v');data.append(dict(**row,arm=arm,verdict=v['label'],correct=int(v['label']==row['label']),sufficient=int(s['sufficient']),words=sum(q['words'] for q in meta[arm]),reason=s['reason']))
  for j,r in enumerate(meta[arm]):packets.append(dict(id=i,split=row['split'],arm=arm,slot=j,**r))
write('cases.csv',data);write('packet-index.csv',packets)
ix={(r['id'],r['arm']):r for r in data};names={'W':'固定詞窗','S':'完整句','Q':'完整句＋限定條件查詢'}
lines=['# 等詞數檢索實驗：保留完整句與補查限定條件','','將 Terra V1、題面與每題實際證據詞數固定。20 案來自 PR #49，排除已用於調整檢索的 PR #50 案例；四類各 5 案。另抽 10 個過去實驗未用過的 ID，支持與反駁各 5 案。兩組個別報告。Sol 僅依一個證據包評估能否作實質判定。','','|案例組|方法|證據充分|V1 判對|每案平均證據詞數|','|---|---|---:|---:|---:|']
contrasts=[]
for split in ['replay','fresh']:
 ids=[r['id'] for r in manifest if r['split']==split];n=len(ids)
 for arm in 'WSQ':
  ar=[ix[i,arm] for i in ids];lines.append(f"|{split}|{names[arm]}|{sum(r['sufficient'] for r in ar)}/{n}|{sum(r['correct'] for r in ar)}/{n}|{sum(r['words'] for r in ar)/n:.1f}|")
 for a,b in [('W','Q'),('W','S'),('S','Q')]:
  for outcome in ['sufficient','correct']:
   dif=[ix[i,b][outcome]-ix[i,a][outcome] for i in ids];win=dif.count(1);loss=dif.count(-1)
   contrasts.append(dict(split=split,contrast=b+'-'+a,metric=outcome,wins=win,losses=loss,change_pp=100*(win-loss)/n,p=binomtest(win,win+loss).pvalue if win+loss else 1))
write('paired.csv',contrasts)
lines+=['','## 預先指定的主要對照','','完整句加限定查詢（Q）相對於固定詞窗（W）的證據充分性。p 值為雙側精確 McNemar 檢定。','']
for r in contrasts:
 if r['contrast']=='Q-W' and r['metric']=='sufficient':
  lines.append(f"- {r['split']}：改善 {r['wins']} 案、退步 {r['losses']} 案；差 {r['change_pp']:+.1f} 個百分點，p = {r['p']:.3f}。")
lines+=['','## 檢索實際改變多少','','W 重用 PR #50 的主張與問題 BM25 融合排名及固定詞窗，再裁到三組共同可達的長度。S 使用相同排名，找出長度可容納且含關鍵字的完整標點句，最多兩句。Q 加入須匹配主張詞且含轉折、範圍或否定詞的查詢，以相同總詞數重選句子。此處完整句依大小寫和結尾標點辨認，無法保證語意完整。字數只計正文，網址另計。','']
for split in ['replay','fresh']:
 group=[r for r in packets if r['split']==split];ixp={(r['id'],r['arm'],r['slot']):r for r in group};ss=[r for r in group if r['arm']=='S']
 changes=sum(r['sha']!=ixp[r['id'],'Q',r['slot']]['sha'] for r in ss);empty=sum(r['words']==0 for r in ss)
 lines.append(f"- {split}：{len(ss)} 個題位中，Q 與 S 實際摘錄有 {changes} 個不同。三組共同空白 {empty} 個題位。")
lines+=['','## 限制與逐案資料','','案例數有限，fresh 僅能檢查支持與反駁兩類。以模型代替真人檢查證據充分性，服務端取樣可能造成差異。判對代表最終類別與標註一致；充分代表段落足以支持實質判讀，兩者各有獨立用途。按實際詞數配平會裁短 W，故 W 絕對表現不能直接與 PR #50 相減。完整配對與盲審理由見 cases.csv、paired.csv、packet-index.csv。']
(P/'README.md').write_text('\n'.join(lines)+'\n')
classrows=[]
for cohort in ['replay','fresh']:
 for label in dict.fromkeys(r['label'] for r in manifest if r['split']==cohort):
  for a in 'WSQ':
   subset=[r for r in data if (r['split'],r['label'],r['arm'])==(cohort,label,a)]
   classrows.append(dict(split=cohort,label=label,arm=a,n=len(subset),sufficient=sum(r['sufficient'] for r in subset),correct=sum(r['correct'] for r in subset)))
write('by_class.csv',classrows)
with (P/'README.md').open('a') as f:
 f.write('\n## 判定與充分性改變的案例\n\n')
 for cohort in ['replay','fresh']:
  subset=[r for r in manifest if r['split']==cohort]
  for k,title in [('correct','判對'),('sufficient','充分')]:
   for val,direction in [(1,'改善'),(-1,'退步')]:
    changed=[str(r['id']) for r in subset if ix[r['id'],'Q'][k]-ix[r['id'],'W'][k]==val]
    f.write(f"- {cohort}，{title}{direction}（Q 對 W）："+('、'.join(changed) if changed else '無')+'。\n')
with (P/'README.md').open('a') as f:
 f.write("""
## 研究結論

目前沒有升級預設檢索的依據。只換完整句，回放組判對 6 → 9 案，新案例卻從 4 → 3 案；加入限定查詢後，兩組的主要充分性對照各低 10 個百分點。這些小樣本差異均未達顯著。新案例 av-32 的盲審理由提供一個可檢驗的解釋：固定詞窗保留了報紙編輯委員會表態的標題，限定查詢換入該報報導別人表態的段落，發言者被替換。回放 av-413 則失去可比較的起訖人口數。下一個值得測的修改是保留已對準主張的核心證據，只在補充段落同時對準實體、關係與時間時加入限定證據。這項機制應在另一組未用案例驗證。
""")
