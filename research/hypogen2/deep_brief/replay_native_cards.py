"""Pass the 72 saved direct cards through the V18 numeric screen. No model call.

Run from the repository root. Every visible evidence id is cited for each card, which is the most lenient setting."""
import json,sys,re,collections,statistics as st
from pathlib import Path
sys.path.insert(0,'.')
from research_app import auto_questions as aq, native_check as nc
R=Path('research/hypogen2')
base=dict(stance='主',axis='other',driver='x',metric='見查核',scope='公司',period='公告後',source='公告',baseline='無',counter_question='無',update='無',alternative_update='無',profit_flip='無',action='ask',proxy=False,effort='low',impact='low')
def cards():
    for d,p in(('fresh_event_followup','F*'),('goal_fresh_blind','N*'),('goal_budgeted_blind','P*'),('goal_three_arm','Q*'),('claude_three_arm','C*')):
        for f in sorted((R/d).glob(p+'_native.json')):
            j=json.load(open(f))
            if j.get('card') and j.get('packet'): yield d,f.name,j['card'],j['packet']
    P=json.load(open(R/'native_first/packets.json'))
    for i,c in json.load(open(R/'native_first/cards.json')).items(): yield 'native_first',i,c['native'],P[i]
T=collections.defaultdict(collections.Counter);why=collections.Counter();L=collections.defaultdict(list)
for d,n,c,p in cards():
    row=dict(base,**{k:c[k] for k in('question','mechanism','rival','expected','alternative')},metric=c['check'],evidence_ids=[e['id'] for e in p['evidence']][:4] if len(p['evidence'])<=4 else [e['id'] for e in p['evidence']])
    r=aq.rejection(row,p); T[d]['reject' if r else 'pass']+=1
    if r: why[r]+=1
    k=collections.Counter(x['kind'] for x in nc.check(c,p)); T[d]['untraced_figure_cards']+=bool(k['figure'])
    L[d].append(sum(map(len,c.values())))
for d in T: print(d,dict(T[d]),'chars',round(st.mean(L[d])))
print(why)
print('--- hypogen response length and card length by run')
for d,p in(('fresh_event_followup','F*_hypogen'),('goal_fresh_blind','N*_hypogen'),('goal_budgeted_blind','P*_hypogen'),('goal_three_arm','Q*_new'),('claude_three_arm','C*_new')):
    a=[];b=[];n=[];q=[]
    for f in sorted((R/d).glob(p+'.json')):
        j=json.load(open(f)); m=j.get('model_messages') or [json.dumps(j.get('raw') or {})]
        a.append(len(m[-1]))
        if j.get('card'): b.append(sum(len(str(v)) for v in j['card'].values()))
        pk=j.get('packet') or {}
        q.append(sum(len(e['quote']) for e in pk.get('evidence',[])))
    if a: print(d,'n',len(a),'raw',round(st.mean(a)),'card',round(st.mean(b)) if b else None,'evidence chars',round(st.mean(q)))
