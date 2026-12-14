"""Fixed packet generator, closed hypothesis class, interventions and independent tests."""
import hashlib
import itertools
import json
import random

SEED = 20261215
ARMS = ('A0','A1','A2','A3','A4','A5','A6','R')
SHARE = ('A4','A5','A6','R')
FAMILIES = ('supply','outsourcing','refinancing','compute')
GRID = tuple(itertools.product(range(11),repeat=2))
RULES = tuple(itertools.product(range(1,11),range(12),range(12)))
FORM = dict(zip(FAMILIES, ('(a+x)*(b+y)-k','k-(a+x)*(b-y)','a*(b+y)-c*(d-x)-k','min(a+x,c)*(b+y)-k')))
WORDS = {
    'supply': 'A shipment earns b plus y per unit on a plus x units, after which k in new overhead is paid.',
    'outsourcing': 'Saved overhead is k. Subtract the premium of b minus y per unit on a plus x outsourced units.',
    'refinancing': 'The old loan with principal a and rate b plus y is repaid. Deduct interest on the new principal c at rate d minus x, then deduct fees k. Rates use the same scaled units.',
    'compute': 'Jobs arriving number a plus x. At most c can run. Each completed job saves b plus y. Deduct the fixed deployment cost k.',
}


def dump(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True)


def sha(x):
    return hashlib.sha256(x if isinstance(x,bytes) else dump(x).encode()).hexdigest()


def effect(task,x,y):
    a,b,c,d,k = (task.get(key,0) for key in 'abcdk')
    match task['family']:
        case 'supply': return (a+x)*(b+y)-k
        case 'outsourcing': return k-(a+x)*(b-y)
        case 'refinancing': return a*(b+y)-c*(d-x)-k
        case 'compute': return min(a+x,c)*(b+y)-k
        case _: raise ValueError('unknown task')


def make_task(rng,family):
    while True:
        a,b=rng.randint(2,14),rng.randint(2,15)
        t=dict(family=family,a=a,b=b,k=0)
        if family=='outsourcing':
            t.update(b=rng.randint(12,22))
        if family=='refinancing':
            t.update(a=rng.randint(7,18),b=rng.randint(9,21),
                     c=rng.randint(5,17),d=rng.randint(11,22))
        if family=='compute':
            t.update(c=a+rng.randint(3,9))
        t['k']=abs(effect(t,*rng.choice(GRID)))
        values=[effect(t,*xy)>0 for xy in GRID]
        if t['k'] and 31<=sum(values)<=90:
            break
    points=rng.sample(GRID,len(GRID))
    return dict(task=t,S=points[:60],T=points[60:])


def bank():
    rng=random.Random(SEED)
    groups=[]
    for batch in range(12):
        rows=[make_task(rng,f) for f in FAMILIES]
        rng.shuffle(rows)
        groups.append(dict(zip('abcd',rows)))
    return groups


def schedule():
    rng=random.Random(SEED+1)
    stages=[]
    for r in range(3):
        arms=ARMS[:5] if r==0 else ARMS
        stage=list(itertools.product(range(12),arms))
        rng.shuffle(stage)
        stages.append(stage)
    return stages


def predict(h,x,y):
    s,l,r=h
    return y >= (l if x<s else r)


def errors(row,h,split='S'):
    t=row['task']
    return sum(predict(h,*p)!=(effect(t,*p)>0) for p in row[split])


def witnesses(row,h):
    """Two signed violations at most. Only S is accessible."""
    t=row['task']
    out=[]
    for label in (False,True):
        pts=[p for p in row['S'] if predict(h,*p)!=label and (effect(t,*p)>0)==label]
        if pts:
            out.append(min(pts,key=lambda p:(-abs(effect(t,*p)),*p)))
    return out


def observations(row,points):
    assert all(xy in row['S'] for xy in points)
    return [[*p,effect(row['task'],*p)] for p in points]


def schema():
    return {'type':'object','properties':{
        k:{'type':'object','properties':{j:{'type':'integer','enum':list(s)}
        for j,s in [('s',range(1,11)),('l',range(12)),('r',range(12))]},
        'required':['s','l','r'],'additionalProperties':False} for k in 'abcd'},
        'required':list('abcd'),'additionalProperties':False}


def decode(obj):
    if set(obj)!=set('abcd'):
        raise ValueError('packet fields')
    out={}
    for k,d in obj.items():
        if set(d)!=set('slr'):
            raise ValueError('card fields')
        h=tuple(d[j] for j in 'slr')
        if any(type(v) is not int for v in h) or h not in RULES:
            raise ValueError('invalid card')
        out[k]=h
    return out


BASE="""Closed experiment. No tools, code execution, files or web. Return the requested JSON only.
For each of four independent events propose a compact falsifiable hypothesis for when its net effect is strictly positive. Future indices x and y are independent uniform integers 0 through 10. A zero effect counts as not positive.
Each hypothesis must be three integers s,l,r: if x<s predict positive when y>=l, otherwise predict positive when y>=r. Predict negative or zero in every other case. Use 1..10 for s and 0..11 for each y cutoff (0 always positive, 11 never). Minimize the number of wrong predictions across the possible observations. Solve each event separately. No explanation."""
GUIDE="""
Consider competing positive and nonpositive mechanisms at fixed x. Estimate where the sign changes as y rises. Use the two regimes of x to approximate this boundary, accounting for both types of mistakes. Check units, strict inequalities and saturation. If given a previous proposal, review it critically and keep or revise it. Any sample effects [x,y,net] are exact calculations at those points only."""
DEMO="""
Two separate solved examples using the same output convention.
Net = y + 3*indicator(x>=4) - 7. Positive needs y>=8 on the left, y>=5 on the right. Answer {"s":4,"l":8,"r":5}.
Net = 2*y - 3 - 12*indicator(x>=8). Strict cutoffs are 2 then 8. Answer {"s":8,"l":2,"r":8}."""


def prompt(batch,arm,r,packet,previous=None,target_prev=None):
    # No language-model turn ever sees held-out membership or labels.
    text=BASE+('' if arm=='A0' else GUIDE)+(DEMO if arm=='A3' else '')
    payload={}
    for j,(key,row) in enumerate(packet.items()):
        t=row['task']
        item=dict(inputs=t,description=WORDS[t['family']])
        if arm not in ('A0','A1'):
            item['net_equation']=FORM[t['family']]
        if arm in SHARE:
            item['calculated_probes']=observations(row,row['S'][:3])
        if r and arm!='A0':
            h=previous[key]
            item['previous']=dict(zip('slr',h))
            if arm in ('A5','A6','R'):
                item['prior_errors_out_of_60']=errors(row,h)
            if arm in ('A6','R'):
                points=witnesses(row,target_prev[key])
                if arm=='R':
                    points=random.Random(SEED+10000+100*batch+10*r+j).sample(row['S'],len(points))
                item['extra_sample_effects']=observations(row,points)
        payload[key]=item
    return text+'\n'+dump(payload)
