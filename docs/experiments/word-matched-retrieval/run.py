import collections,concurrent.futures as cf,hashlib,json,random,re,sqlite3,sys,tempfile,zlib
from pathlib import Path
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'retrial'))
import importlib.util
spec=importlib.util.spec_from_file_location('pilot_retrieval',P.parent/'retrial'/'run.py')
pilot=importlib.util.module_from_spec(spec);spec.loader.exec_module(pilot)
from judge import infer,classify
read=lambda f:json.loads(f.read_text())
rows=read(P/'manifest.json')
scope=['however','although','except','only','despite','instead','incorrect','false','rather','unless','but','not']
cue=re.compile(r'\b(?:'+'|'.join(scope)+r')\b',re.I)
def build(db,i):
 db.execute('create virtual table docs using fts5(body,url UNINDEXED)')
 with tempfile.TemporaryFile() as raw,(P.parent/'facetrial/store'/f'{i}.deflate').open('rb') as f:
  dec=zlib.decompressobj(-15)
  while data:=f.read(1<<18):raw.write(dec.decompress(data))
  raw.write(dec.flush());raw.seek(0);seen=set()
  for line in raw:
   doc=json.loads(line);url=doc['url']
   if doc['type']=='gold' or not url.startswith('http'):continue
   sentences=doc['url2text']
   for j in range(0,len(sentences),3):
    s=' '.join(sentences[j:j+3]).strip()[:1100];digest=hashlib.blake2s(s.encode(),digest_size=12).digest()
    if len(s)>45 and digest not in seen:db.execute('insert into docs values (?,?)',(s,url));seen.add(digest)
def subquery(words):return '('+' OR '.join('"'+w+'"' for w in words)+')'
def ranked(db,query):
 return list(db.execute('select rowid,body,url from docs where docs match ? order by rank,rowid limit 35',(query,)))
def candidates(db,c,q):
 scores=collections.Counter();docs={}
 for words,w in [(q,1),(c,1),(list(dict.fromkeys(c+q)),1.4)]:
  if words:
   for k,(idx,s,u) in enumerate(ranked(db,subquery(words)),1):scores[idx]+=w/(35+k);docs[idx]=(s,u)
 regular=[docs[j] for j,_ in scores.most_common()]
 anchors=c or q
 extra=[(s,u) for _,s,u in ranked(db,subquery(anchors)+' AND '+subquery(scope))] if anchors else []
 return regular,extra
def options(docs,keys,qual=False):
 unique={}
 for rank,(text,url) in enumerate(docs):
  for s in re.split(r'(?<=[.!?])\s+',text):
   s=s.strip()
   if not s or not s[0].isupper() or s[-1] not in '.!?' or not 6<=len(s.split())<=60:continue
   overlap=len(keys.intersection(pilot.key(s)))
   if not overlap:continue
   score=1/(1+rank*.09)+min(6,overlap)*.14
   bonus=bool(qual and cue.search(s))
   if s not in unique:unique[s]=(s,url,score,bonus)
 return list(unique.values())
def packs(opts,cap):
 best={}
 def add(a,b=None):
  group=[a,b] if b is not None else [a];n=sum(len(t[0].split()) for t in group)
  if n>cap:return
  score=sum(t[2]*len(t[0].split()) for t in group)/n+0.5*any(t[3] for t in group)
  if n not in best or score>best[n][0]:best[n]=(score,group)
 for j,a in enumerate(opts):
  add(a)
  for b in opts[:j]:
   if a[0]!=b[0]:add(a,b)
 return best
def slots(db,claim,question):
 c,q=pilot.key(claim),pilot.key(question);keys=set(c+q);regular,extra=candidates(db,c,q)
 windows=[]
 for s,u in regular:
  w=pilot.window(s,keys,30);t=set(pilot.key(w))
  if any(len(t&v)/max(1,len(t|v))>.5 for _,_,v in windows):continue
  windows.append((w,u,t))
  if len(windows)==2:break
 budget=sum(len(w.split()) for w,_,_ in windows)
 base=options(regular,keys);ss=packs(base,budget)
 # Include all base options so the matched length is attainable in Q.
 extra_opts=options(extra,keys,True); combined={r[0]:r for r in base}
 for r in extra_opts:
  if r[3]:combined[r[0]]=r
 qq=packs(list(combined.values()),budget);n=max(ss,default=0)
 out={}
 for arm,items in [('W',[(w,u) for w,u,_ in windows]),('S',[(r[0],r[1]) for r in ss[n][1]] if n else []),('Q',[(r[0],r[1]) for r in qq[n][1]] if n else [])]:
  left=n;words=[];urls=[]
  for s,u in items:
   part=s.split()[:left]
   if part:words.extend(part);urls.append(u)
   left-=len(part)
  assert not left
  out[arm]=dict(question=question,passage=' '.join(words),url='\n'.join(urls))
 return out
def prepare(r):
 i=r['id'];loc=P/'results'/f'{i}.packets.json'
 if loc.exists():return i
 if r['split']=='replay':
  b=read(P.parent/'xtrial/packets'/f'{i}-sys.json');claim=b['claim'];qs=[p['question'] for p in b['passages']]
 else:
  claim=read(P.parent/'facetrial/avdev.json')[i]['claim'];qs=read(P/'questions'/f'{i}.json')
 with tempfile.TemporaryDirectory() as temp:
  db=sqlite3.connect(str(Path(temp)/'fts'));build(db,i);pack=[slots(db,claim,q) for q in qs];db.close()
 arms={a:[p[a] for p in pack] for a in 'WSQ'}
 loc.write_text(json.dumps(dict(claim=claim,arms=arms),ensure_ascii=False));return i
if __name__=='__main__':
 # Reuse the exact blinded Sol assessor and Terra V1 from the preceding pilot.
 pilot.P=P
 with cf.ProcessPoolExecutor(2) as pre,cf.ThreadPoolExecutor(12) as judges:
  fs=[pre.submit(prepare,r) for r in rows]; pending=[]
  for f in cf.as_completed(fs):
   i=f.result();jobs=[(i,a,k) for a in 'WSQ' for k in 'vs'];random.Random(i+5106).shuffle(jobs)
   pending.extend(judges.submit(pilot.assess,j) for j in jobs)
  for f in pending:f.result()
