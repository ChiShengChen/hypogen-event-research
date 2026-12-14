"""Exploratory #96 decoder transfer. Raw point values rescaled to tenths."""
import csv, json, sys, subprocess
from pathlib import Path
from research.evidence_queries import View,Test,support,menu,allowed,summarize,KEYS
from research.economic_eval import codex
D=Path(__file__).parent
rows=[]
for company in ['kwr','ful']:
    for r in csv.DictReader(open(D/(company+'.csv'))):
        p,v,f=[round(10*float(r[k])) for k in KEYS]
        view=View('V',v,'P',p+v+f,10,1000)
        x=support(view)
        base=summarize(view,x)['program']
        tests=menu(view)
        tests['route']=tests['magnitude' if base=='V' else 'selected']
        tests['weak']=Test('P',True,abs(v))
        row=dict(company=company,year=r['year'],region=r['region'],V=v,center=p+v+f,truth=''.join(k for k,z in zip(KEYS,[p,v,f]) if abs(z)==max(abs(p),abs(v),abs(f))),base=base)
        for arm in ['weak','magnitude','selected','route']:
            q=tests[arm]
            bit=q.apply(p)
            row[arm+'_fact']=('abs(P)' if q.absolute else 'P')+f'>={q.threshold} is {bit}'
            row[arm]=summarize(view,x[allowed(x,q,bit)])['program']
        rows.append(row)
schema=dict(type='object',properties=dict(picks=dict(type='array',items=dict(type='string',enum=list(KEYS)))),required=['picks'],additionalProperties=False)
for model in ['gpt-6.2-astra','gpt-6.1-terra']:
    for arm in ['base','magnitude','selected','route']:
        path=D/f'follow-{model}-{arm}.json'
        data=[[r['V'],r['center']]+([] if arm=='base' else [r[arm+'_fact']]) for r in rows]
        prompt='Choose P,V or F with largest absolute value per row, ties accepted. Signed integers within [-1000,1000]. Each row gives V, center of sum P+V+F (within 10), and if available a true fact. Guess when uncertain. Return 12 picks in order. '+json.dumps(data)
        if not path.exists() and '--live' in sys.argv:
            assert 'ChatGPT' in subprocess.run(['codex','login','status'],capture_output=True,text=True).stderr
            a=dict(model=model,prompt=prompt,input=data,schema=schema,usd=None,cli=subprocess.check_output(['codex','--version'],text=True).strip())
            try: a['output'],a['cost']=codex(model,prompt,schema,180)
            except Exception as e: a['failure']=type(e).__name__
            path.write_text(json.dumps(a,indent=2)+'\n')
        if path.exists():
            a=json.loads(path.read_text())
            assert a['prompt']==prompt
            picks=a.get('output',{}).get('picks',[])
            if len(picks)==12:
                for r,z in zip(rows,picks): r[model+'_'+arm]=z
with open(D/'transfer.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
for k in rows[0]:
    if k in ['base','weak','magnitude','selected','route'] or k.startswith('gpt'):
        print(k,sum(r[k] in r['truth'] for r in rows[:9]),sum(r[k] in r['truth'] for r in rows[9:]))
