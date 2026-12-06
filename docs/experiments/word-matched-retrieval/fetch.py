from pathlib import Path
import sys, json,concurrent.futures as cf
P=Path(__file__).resolve().parent
sys.path[:0]=[str(P.parent/f) for f in ['xtrial','facetrial']]
import storefetch,engine
from judge import infer
g=json.loads((P.parent/'facetrial/avdev.json').read_text())
fresh=[r['id'] for r in json.loads((P/'manifest.json').read_text()) if r['split']=='fresh']
def questions(group):
 q={f'av-{i:03}':g[i]['claim'] for i in group}
 prompt='Ask diverse in-depth fact-checking questions. '+engine.rub+'\nFor each independent claim, perspective_count=3. Output exactly 3 English MAIN questions per claim in the supplied schema, each at most 30 words. Use remaining design requirements internally. No other fields per question. No available evidence IDs. Do not answer the questions.\n'+engine.dump(q)
 result,receipt=infer('gpt-6.1-terra',prompt,engine.obj(rows=engine.array(engine.obj(id=engine.S,questions=engine.array(engine.S)))))
 data={r['id']:r['questions'] for r in result['rows']}
 assert set(data)==set(q) and all(len(v)==3 for v in data.values())
 for i in group:(P/'questions'/f'{i}.json').write_text(json.dumps(data[f'av-{i:03}']))
 (P/'questions'/f'batch-{group[0]}.json').write_text(json.dumps(dict(result=result,receipt=receipt)))
if __name__=='__main__':
 with cf.ThreadPoolExecutor(4) as ex:
  tasks=[ex.submit(questions,fresh[k:k+5]) for k in range(0,len(fresh),5)]+[ex.submit(storefetch.work,'av-'+str(i)) for i in fresh]
  for task in tasks:task.result()
