"""From repo root: python -m research.think_ask.lm [--live]"""
import json, csv, sys, subprocess, collections
from pathlib import Path
from research.economic_eval import codex
D=Path(__file__).parent
rows=[tuple(int(r[k]) for k in 'PVF') for r in csv.DictReader(open(D/'kwr.csv'))]
schema=dict(type='object',properties=dict(picks=dict(type='array',items=dict(type='string',enum=list('PVF')))),required=['picks'],additionalProperties=False)
for model in ['gpt-6.2-astra','gpt-6.1-terra']:
    votes=[]
    for arm in ['first','repeat','third','ask']:
        path=D/f'{model}-{arm}.json'
        data=[[v,p+v+f]+([int(abs(p)>=abs(v))] if arm=='ask' else []) for p,v,f in rows]
        prompt='For each independent row choose one of P,V,F with largest absolute value (any tie wins). Signed integers in [-10,10]. Rows give [V, center of P+V+F with error at most 1'+(', bit 1 iff abs(P)>=abs(V)' if arm=='ask' else '')+']. Make a best guess even when uncertain. Return nine picks in row order. '+json.dumps(data)
        if not path.exists() and '--live' in sys.argv:
            assert 'ChatGPT' in subprocess.run(['codex','login','status'],capture_output=True,text=True).stderr
            record=dict(model=model,arm=arm,input=data,prompt=prompt,schema=schema,usd=None,cli=subprocess.check_output(['codex','--version'],text=True).strip())
            try:
                record['output'],record['cost']=codex(model,prompt,schema,180)
            except Exception as e:
                print(str(e)[-300:],flush=True)
                record['failure']=type(e).__name__
            path.write_text(json.dumps(record,indent=2)+'\n')
        if not path.exists(): continue
        r=json.loads(path.read_text())
        assert r['prompt']==prompt and r['model']==model
        picks=r.get('output',{}).get('picks',[])
        if len(picks)!=9: continue
        def score(picks):
            return sum(abs(x['PVF'.index(p)])==max(map(abs,x)) for p,x in zip(picks,rows))
        print(model,arm,score(picks),r['cost'],flush=True)
        if arm!='ask': votes.append(picks)
    if len(votes)==3: print(model,'plurality',score([collections.Counter(v).most_common(1)[0][0] for v in zip(*votes)]))
