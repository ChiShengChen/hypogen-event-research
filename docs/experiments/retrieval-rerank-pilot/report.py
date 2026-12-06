import csv, json, statistics
from pathlib import Path
from scipy.stats import binomtest
P=Path(__file__).resolve().parent
def read(name):return json.loads((P/'results'/name).read_text())
truth=json.loads((P/'truth.json').read_text())
ids=[int(i) for i in truth];labels=list(dict.fromkeys(truth.values()));rows=[]
for i in ids:
 packet=read(f'{i}.packets.json') if (P/'results'/f'{i}.packets.json').exists() else read(f'{i}.metadata.json')
 for a in 'BRA':
  v=read(f'{i}.{a}.v.json')['result'];s=read(f'{i}.{a}.s.json')['result']
  rows.append(dict(case=i,arm=a,gold=truth[str(i)],verdict=v['label'],correct=v['label']==truth[str(i)],sufficient=s['sufficient'],words=sum((len(p['passage'].split()) if 'passage' in p else p['words']) for p in packet['arms'][a]),reason=s['reason']))
with (P/'cases.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
out=['# 固定 Terra V1 的檢索重排先導實驗','','16 個 AVeriTeC 主張，四類各四案。每案固定上一輪的三個問題，三組上限均為每題 60 英文詞、每案 180 詞。每組各做 16 次獨立的 Sol 充分性盲評與 16 次 Terra V1 判定，共 96 次模型呼叫。這批案例已用於前輪抽查，本輪為開發集回放。','','|證據組|充分|判對|四類平均召回|支持|反駁|不足|衝突|平均實用詞數|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
arms={'B':'原 TF-IDF，每題一段','R':'主張＋問題 BM25，多段重排','A':'人工標註 QA 對照'}
lookup={(r['case'],r['arm']):r for r in rows}
for a,name in arms.items():
 group=[r for r in rows if r['arm']==a]
 by=[sum(r['correct'] for r in group if r['gold']==k) for k in labels]
 out.append(f"|{name}|{sum(r['sufficient'] for r in group)}/16|{sum(by)}/16|{sum(by)/16:.1%}|"+'|'.join(f'{n}/4' for n in by)+f"|{statistics.mean(r['words'] for r in group):.1f}|")
out+=['','## 更換檢索後，同一案例如何改變','','|配對指標（R 減 B）|改善|退步|差值（百分點）|雙側精確 McNemar p|','|---|---:|---:|---:|---:|']
for k,d in [('sufficient','充分性（主要）'),('correct','判對（次要）')]:
 wins=[i for i in ids if lookup[i,'R'][k] and not lookup[i,'B'][k]]
 losses=[i for i in ids if lookup[i,'B'][k] and not lookup[i,'R'][k]]
 p=binomtest(len(wins),len(wins)+len(losses)).pvalue if wins or losses else 1
 out.append(f"|{d}|{len(wins)}|{len(losses)}|{100*(len(wins)-len(losses))/16:+.2f}|{p:.4f}|")
out+=['','## 證據如何取得','','原組沿用 PR #49 的 TF-IDF 最高分段落，依本輪上限裁切並重新判定。新組讀取同一逐案知識庫，排除標記為 gold 的列。先以問題、主張、問題聯集主張三種查詢取得 BM25 前 35 名，按 1、1、1.4 權重融合倒數排名，再取最多兩段重疊較低的摘錄。每段保留包含較多主張或問題關鍵字的 30 詞視窗。這次比較的是整套檢索修改，各元件的獨立效果需另做消融。','','人工對照取現有人工標註問答，依原順序輪流放入三個固定問題欄位，再裁至同一詞數上限。人工 QA 可能直接給答案，且與系統題面未必一一對應。三組可用詞數上限相同，實際詞數依可用內容而異。','','## 解讀限制','','逐案理由見 cases.csv。充分性是另一個模型根據段落所做的評估；缺乏人工複核。四類均衡使本批正確率與平均召回率相同。結果僅衡量固定判定器對已見開發案例的表現，一個案例即可改變 6.25 個百分點。請在未用案例盲測後再決定是否替換預設檢索。']
(P/'README.md').write_text('\n'.join(out)+'\n')
with (P/'README.md').open('a') as f:
 f.write("""
## 哪兩案改變，以及要修哪裡

- av-120 是唯一從錯改對的案例。V1 從證據不足改判反駁。Sol 仍判兩組段落都不足，理由包括關鍵博物館引文在否定句中途被截斷。因此多答對這一案，仍欠缺證據完整性的獨立確認。
- av-58 是唯一從證據不足轉為充分的案例。重排找到能支持物資運送的摘錄，Sol 與 Terra 都採取支持解讀，基準標籤則是衝突／選擇性引用。取回能確認事件發生的段落，仍可能漏掉影響整體解讀的限定條件。

兩個主要觀察來自不同案例；樣本內沒有案例同時從不足變充分且從錯改對。保留現行預設。下一輪優先消融固定詞視窗與完整句段，再測是否找回改變判斷的限定或反證。對照組應依每一案例實際詞數配平，以區分重排與閱讀量增加的作用。兩個案例僅作開發診斷，後續確認需使用留出的新案例。
""")
