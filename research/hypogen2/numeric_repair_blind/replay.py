"""Verify archived anonymized judging and deterministic target scores."""
import collections, json
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def read(f):return json.loads((ROOT/f).read_text())
def main():
 cases,old,new,mapping,reported=[read(n) for n in ('cases.json','old.json','new.json','mapping.json','results.json')]
 assert len(cases)==len(old)==len(new)==30
 all_votes={}; threads=set()
 for rep in range(2):
  for batch in range(3):
   obj=read(f'reply_{rep}_{batch}.json');threads.add(obj['thread_hash']);r=json.loads(obj['reply'].strip().removeprefix('```json').removesuffix('```').strip())
   assert len(r)==10 and {x[0] for x in r}=={x['id'] for x in cases[batch*10:batch*10+10]}
   for key,answer,reason in r:
    assert answer in ('A','B','tie') and isinstance(reason,str)
    first=mapping[f'{rep}-{key}']
    all_votes[rep,key]='tie' if answer=='tie' else ('old' if (answer=='A')==(first==0) else 'new')
 assert len(threads)==6
 counts=collections.Counter()
 for c,o,n,r in zip(cases,old,new,reported['rows']):
  assert c['id']==o['id']==n['id']==r['id']
  a=o['output']==c['truth']; b=n['output']==c['truth']; votes=[all_votes[i,c['id']] for i in (0,1)]
  assert (a,b,votes)==(r['old_correct'],r['new_correct'],r['votes'])
  combined=votes[0] if votes[0]==votes[1] else 'disagree'
  assert combined==r['combined']
  counts['old_correct']+=a;counts['new_correct']+=b;counts[combined]+=1
 historical, a, b = [read(n) for n in ('archived_candidates.json', 'cand_old.json', 'cand_new.json')]
 assert len(historical) == len(a) == len(b) == 8
 assert all(x['id'] == y['id'] == z['id'] and y['reason'] is None and z['reason'] is None for x,y,z in zip(historical,a,b))
 print('Historical candidate replay: 8/8 accepted by both; four prior cases')
 print(dict(counts))
 assert counts=={'old_correct':10,'new_correct':30,'new':20,'tie':10}
if __name__=='__main__':main()
