"""Independent integer backup. Units are hundredths of reward, two padded votes out of 100 each."""
import numpy as np, itertools, csv
from collections import defaultdict
from fractions import Fraction

def calc(c,e,price):
    x=np.array([v for v in itertools.product(range(-4,5),repeat=3) if abs(sum(v)-c)<=1])
    z=abs(x)
    payoff=np.column_stack([100*(z==z.max(1)[:,None]),np.full(len(z),60)])
    truth=np.column_stack([z[:,k]>=t for k in range(3) for t in range(1,5)])
    y=np.where(truth,100-e,e)
    b=np.stack([100-y,y],axis=2).reshape(len(z),24)
    stop=payoff.sum(0).max()*10000
    once=(b.T@payoff).max(1)*100
    costs=price*len(x)*10000
    greedy=np.r_[stop,once.reshape(12,2).sum(1)-costs].argmax()
    # first response x second response x terminal prediction
    both=np.stack([b.T@(b*r[:,None]) for r in payoff.T]).max(0)
    cont=both.reshape(24,12,2).sum(2).max(1)-price*b.sum(0)*100
    allv=np.r_[stop,np.maximum(once,cont).reshape(12,2).sum(1)-costs]
    return len(x),allv[greedy],allv.max(),payoff[:,:3].sum(0).max()
def audit():
    ref=np.loadtxt('centers.csv',delimiter=',',skiprows=1)
    with open('stress.csv','w') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(['flip_pct','price_pct','gross_gain','optimal_routing_gain','confidence_only_gain','profitable_abs_centers'])
        for e,p in itertools.product([0,5,10,20,30],[1,4,8,12]):
            groups=defaultdict(int)
            gain=best=0
            centers=set()
            for c in range(-13,14):
                n,m,v,r=calc(c,e,p)
                if (e,p)==(10,4):
                    assert abs(m/(n*10**6)-ref[c+13,5])<1e-10
                    assert abs(v/(n*10**6)-ref[c+13,6])<1e-10
                gain+=v-m
                d=v-m-10000*n
                best+=max(0,d)
                groups[Fraction(int(r),int(n))]+=d
                if d>0: centers.add(abs(c))
            out.writerow([e,p,*[round(a/(2187*10**6),10) for a in [gain,best,sum(max(0,t) for t in groups.values())]],str(sorted(centers))])
    # exhaustive fixed-query feasibility vs bad-set hitting for all menus on a small slab
    x=[v for v in itertools.product(range(-1,2),repeat=3) if abs(sum(v))<=1]
    w=[{i for i in range(3) if abs(v[i])==max(map(abs,v))} for v in x]
    bad=[s for k in [2,3] for s in itertools.combinations(range(len(x)),k) if not set.intersection(*(w[j] for j in s))]
    assert any(all(w[i]&w[j] for i,j in itertools.combinations(s,2)) for s in bad)
    good=[]
    for mask in range(512):
        def code(v):
            return tuple(b for k,b in enumerate([u for a in v for u in (a>=0,a>=1,abs(a)>=1)]) if mask>>k&1)
        d=defaultdict(lambda:set(range(3)))
        for v,a in zip(x,w): d[code(v)]&=a
        assert all(d.values())==all(len({code(x[j]) for j in s})>1 for s in bad)
        if all(d.values()): good.append(mask.bit_count())
    assert min(good)==2
if __name__=='__main__': audit()
