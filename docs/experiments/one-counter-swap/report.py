"""Offline replay of every feasible swap on the two blinded ballots."""
import csv,json
from collections import Counter
import numpy as np
from experiment import P,MODELS,load,save,rec,order,pairs

def write(name,records):
    with (P/name).open('w') as f:
        w=csv.DictWriter(f,fieldnames=records[0]);w.writeheader();w.writerows(records)

def main():
    items=load('items.json'); keys=load('clusters.json'); rows=[]
    for j,item in enumerate(items):
        matches=[]
        for f in (0,1):
            questions=order(j,f)
            ballot=load(rec(f's{j}_{f}'))['result']['rows']
            matches.append([{questions[n] for n in r['matches']} for r in ballot])
        for m in MODELS:
            choices=pairs(j,m);pick=load(rec(f'c{j}_{m}'));a=pick['result']['swap']
            per_order=[]
            for voted in matches:
                scores=[]
                for k in range(4):
                    chosen={pair['counter' if i==k else 'main'] for i,pair in enumerate(choices,1)}
                    scores.append(np.mean([bool(chosen & ref) for ref in voted]))
                per_order.append(scores)
            opt=np.mean(per_order,axis=0)
            gen=load(rec(f'g{j}_{m}'))['calls']
            rows.append(dict(index=j,id=item['id'],dataset=item['group'],model=m,swap=a,baseline=opt[0],selected=opt[a],delta=opt[a]-opt[0],oracle=max(opt),random_swap=np.mean(opt[1:]),original_seconds=sum(r['receipt']['seconds'] for r in gen),selector_seconds=pick['receipt']['seconds'],selector_input_tokens=pick['receipt']['usage']['input_tokens'],selector_output_tokens=pick['receipt']['usage']['output_tokens'],swap1=opt[1],swap2=opt[2],swap3=opt[3]))
    write('cases.csv',rows)
    summary=[]
    for label,v in [('Overall',rows)]+[(m,[r for r in rows if r['model']==m]) for m in MODELS]+[(d,[r for r in rows if r['dataset']==d]) for d in dict.fromkeys(r['dataset'] for r in rows)]:
        summary.append(dict(group=label,n=len(v),swaps=sum(r['swap']!=0 for r in v),**{k:np.mean([r[k] for r in v]) for k in ['baseline','selected','delta','oracle','random_swap','selector_input_tokens','selector_output_tokens','selector_seconds']}))
    write('summary.csv',summary)
    case_delta=[np.mean([r['delta'] for r in rows if r['index']==j]) for j in range(len(items))]
    groups=list(dict.fromkeys(keys))
    sums=np.array([sum(x for x,y in zip(case_delta,keys) if y==k) for k in groups]);counts=np.array([keys.count(k) for k in groups]);rng=np.random.default_rng(6607)
    ix=rng.integers(len(groups),size=(20000,len(groups)));lo,hi=np.quantile(sums[ix].sum(1)/counts[ix].sum(1),[.025,.975])
    null=(rng.choice([-1,1],size=(100000,len(groups)))*sums).sum(1)
    p=(1+np.count_nonzero(abs(null)>=abs(sums.sum())-1e-10))/100001
    wins=sum(r['delta']>1e-10 for r in rows);losses=sum(r['delta']< -1e-10 for r in rows)
    best=sum(r['oracle']>r['baseline']+1e-10 for r in rows)
    s=summary[0]
    save('stats.json',dict(lo=lo,hi=hi,p=p,wins=int(wins),losses=int(losses),clusters=len(groups),oracle_opportunities=int(best)))
    lines=['# 固定 #61 的輸出，選一次反問能提升覆蓋率嗎？','','比較同一次生成的兩份三問清單。基準取各組主問；候選流程用同一骨幹再呼叫一次，只能保留原清單，或將一個主問換成同組既有的反問。模型只看到題面及六個問題，不看人工參考題、評審判定或其他模型輸出。完整結構化提問不重寫；本輪評估的是優先查核清單。','','|分組|替換次數／批數|原三問|選後三問|差值（百分點）|事後最佳可達|','|---|---:|---:|---:|---:|---:|']
    for r in summary:
        lines.append(f"|{r['group']}|{r['swaps']}/{r['n']}|{r['baseline']:.1%}|{r['selected']:.1%}|{100*r['delta']:+.2f}|{r['oracle']:.1%}|")
    lines.extend(['',f"主要差值 {100*s['delta']:+.2f} 個百分點，按來源群集的配對 bootstrap 95% CI [{100*lo:+.2f}, {100*hi:+.2f}]，雙尾符號置換 p={p:.4f}。先在同案平均兩次次序與四個模型，統計單位為 {len(items)} 案、{len(groups)} 個來源群。",'','## 選題能力與用量','',f"實際替換後 {wins} 批上升、{losses} 批下降、{s['swaps']-wins-losses} 批不變。事後看票，{best}/{len(rows)} 批至少有一個嚴格改善的合法替換；允許事先知道評分並從四個清單選最佳，平均可達 {s['oracle']:.1%}。這個數字用來診斷候選問題是否存在，包含對評審雜訊的樂觀偏差，不能當成可部署模型分數。若一律替換並在三組間均勻隨機選，期望覆蓋率為 {s['random_swap']:.1%}。",'',f"每批增加一次選題呼叫，平均增加 {s['selector_input_tokens']:.0f} 輸入 tokens、{s['selector_output_tokens']:.0f} 輸出 tokens，平均呼叫耗時 {s['selector_seconds']:.1f} 秒（含 CLI 與排隊）。",'','## 方法與適用範圍','',f"三套公開資料各八個新案例；參考題由兩個互相獨立的模型工作階段先分組，有歧見交第三模型。共 {sum(len(r['refs']) for r in load('design/original.json'))} 個參考字串合併為 {sum(len(r['refs']) for r in items)} 個計分概念。原始主問和所有可替換反問混排、反序，各評一次。單一自動評審 GPT-5.6-Sol；本指標未測完整輸出偏好、證據真實性、收益或預測正確率。本輪不修改正式版。",'','[逐案分數](cases.csv) · [完整封存](audit.zip)'])
    (P/'README.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':main()
