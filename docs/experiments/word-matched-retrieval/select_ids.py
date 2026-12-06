import json,random
from pathlib import Path
P=Path(__file__).resolve().parent
def read(path):return json.loads((P.parent/path).read_text())
g=read('facetrial/avdev.json');old=set(read('xtrial/ids.json'));used=set(read('xtrial/review_ids.json'))|{201}
labels=['Supported','Refuted','Not Enough Evidence','Conflicting Evidence/Cherrypicking']; rng=random.Random(5106)
fixed=[i for l in labels for i in rng.sample(sorted(i for i in old-used if g[i]['label']==l),5)]
prev=old|set(read('verdicttrial/new_ids.json'))|{int(k[3:]) for k in read('facetrial/claims.json') if k.startswith('av-')}
from sklearn.feature_extraction.text import TfidfVectorizer
texts=[r['claim'] for r in g]+list(read('gaptrial/claims.json').values())+list(read('facetrial/claims.json').values())
x=TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5)).fit_transform(texts);sim=(x@x.T).toarray()
seen=prev|set(range(len(g),len(texts)));fresh=[]
for l in labels[:2]:
 pool=[i for i,r in enumerate(g) if i not in prev and r['label']==l];rng.shuffle(pool)
 keep=[]
 for i in pool:
  if any(sim[i,j]>=.48 or (j<len(g) and g[i].get('fact_checking_article') and g[i]['fact_checking_article']==g[j].get('fact_checking_article')) for j in seen):continue
  keep.append(i);seen.add(i)
  if len(keep)==5:break
 fresh+=keep
(P/'manifest.json').write_text(json.dumps([dict(id=i,split='fresh' if i in fresh else 'replay',label=g[i]['label']) for i in fixed+fresh],indent=1))
