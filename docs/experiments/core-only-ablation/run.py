import concurrent.futures as cf
import importlib.util,json,random
from pathlib import Path
P=Path(__file__).resolve().parent
base=P.parent/'coretrial'
spec=importlib.util.spec_from_file_location('prior',base/'run.py');prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
read=prior.read
jobs=[]
for r in read(base/'manifest.json'):
 i=r['id'];p=read(base/'results'/f'{i}.packets.json');old=p['arms']['C'];new=[]
 candidates=read(base/'results'/f'{i}.candidates.json')['slots'];idx=read(base/'results'/f'{i}.core.json')['choices']
 for j,(original,mode) in enumerate(zip(old,p['modes'])):
  if mode=='qualified':
   text,url=candidates[j]['core'][idx[j]];text=' '.join(text.split())
   assert original['passage'].startswith(text+' ') and original['url'].splitlines()[0]==url
   new.append(dict(question=original['question'],passage=text,url=url))
  else:new.append(original)
 if old!=new:
  (P/'results'/f'{i}.packets.json').write_text(json.dumps(dict(claim=p['claim'],arms={'O':new}),ensure_ascii=False))
  jobs.extend([(i,'O','v'),(i,'O','s')])
assert len(jobs)==18
random.Random(5306).shuffle(jobs);prior.pilot.P=P
with cf.ThreadPoolExecutor(8) as pool:list(pool.map(prior.pilot.assess,jobs))
