"""Run in this directory with OPENBLAS_NUM_THREADS=1."""
import csv, itertools, functools, gzip, io, json
import numpy as np
from sklearn.datasets import load_iris, load_wine
from scipy.special import xlogy
import matplotlib.pyplot as plt
from collections import Counter

X=np.array(list(itertools.product(range(-4,5),repeat=3)))
W=(abs(X)==abs(X).max(1)[:,None]).astype(float)
Y=np.eye(3)[W.argmax(1)]
Q=list(itertools.product(range(3),range(1,5)))
L=np.array([.1+.8*(abs(X[:,i])>=t) for i,t in Q])
names='random fixed gain myopic sequential repeat plurality full proposed oracle'.split()
cache=functools.lru_cache(None)

@cache
def post(c,h):
    w=(abs(X.sum(1)-c)<=1).astype(float)
    for q,b in h: w*=L[q] if b else 1-L[q]
    return w/w.sum()

@cache
def terminal(c,h):
    v=np.round(np.r_[post(c,h)@W,.60],12)
    return v.max(),v.argmax()

@cache
def dp(c,h,d):
    base=terminal(c,h)[0]
    if not d: return base,-1
    p=L@post(c,h)
    vals=[base]+[round(sum((z if b else 1-z)*dp(c,h+((q,b),),d-1)[0]
                         for b in (0,1))-.04,12) for q,z in enumerate(p)]
    return max(vals),int(np.argmax(vals))-1

@cache
def gain(c,h):
    p=post(c,h)
    a=L@(p[:,None]*Y)
    z=np.stack([a,p@Y-a])
    return int(np.argmax(np.round((xlogy(z,z)-xlogy(z,z.sum(2,keepdims=True))).sum((0,2)),12)))

def trials():
    for seed in [171,271,371,471,571]:
        rng=np.random.default_rng(seed)
        x=rng.integers(-4,5,(1000,3))
        c=x.sum(1)+rng.integers(-1,2,1000)
        u=rng.random((1000,2))
        for i in range(len(x)): yield 'iid',seed,i,x[i],c[i],u[i]
    for domain,f in [('iris',load_iris),('wine',load_wine)]:
        d=f()
        halves=[np.split(idx,[len(idx)//2]) for idx in (np.where(d.target==j)[0] for j in range(3))]
        tr,te=map(np.concatenate,zip(*halves))
        a=d.data[:,:3]
        z=np.rint(2*(a-a[tr].mean(0))/a[tr].std(0)).clip(-4,4).astype(int)
        for i in te: yield domain,601,int(i),z[i],z[i].sum(),np.random.default_rng(601+i).random(2)
    for i,r in enumerate(csv.DictReader(open('kwr.csv'))):
        x=np.clip([int(r[k]) for k in 'PVF'],-4,4)
        yield 'kwr',701,i,x,x.sum(),np.random.default_rng(701+i).random(2)

def play(name,x,c,u,seed,i,sticky=False):
    h=()
    think=int(name=='full' or (name=='proposed' and terminal(c,h)[0]<.8))
    votes=[]
    if name in ('repeat','plurality'):
        # three independent finite posterior integrations, final draw vs vote
        rng=np.random.default_rng([seed,i,88])
        for _ in range(3):
            sample=rng.choice(len(X),32,p=post(c,h))
            votes.append(int(np.r_[W[sample].mean(0),.6].argmax()))
        a=votes[-1] if name=='repeat' else Counter(votes).most_common(1)[0][0]
        think=2
    elif name=='oracle': a=abs(x).argmax()
    else:
        for j in range(2):
            if name=='random': q=int(np.random.default_rng([seed,i,j]).integers(12))
            elif name=='fixed': q=(2,6)[j]
            elif name=='gain': q=gain(c,h)
            elif name=='sequential':
                if terminal(c,h)[0]>=.85: break
                q=h[0][0] if j else gain(c,h)
            else: q=dp(c,h,2 if think and not j else 1)[1]
            if q<0: break
            k,t=Q[q]
            b=int((abs(x[k])>=t)^(u[j]<.1))
            if sticky and j and q==h[0][0]: b=h[0][1]
            h+=((q,b),)
        a=terminal(c,h)[1]
    hit=int(a<3 and abs(x[a])==max(abs(x)))
    return [hit+.6*(a==3)-.04*len(h)-.01*think,hit,int(a<3),len(h),think,int(a),str(h),str(votes)]

def run():
    results={}
    with gzip.GzipFile('paths.csv.gz','wb',mtime=0) as gz,io.TextIOWrapper(gz) as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow('domain seed id x0 x1 x2 center u0 u1 method utility hit covered asks extra answer history votes'.split())
        for domain,seed,i,x,c,u in trials():
            for ds in ([domain,'sticky'] if domain=='iid' else [domain]):
                block=[]
                for m in names:
                    s=play(m,x,c,u,seed,i,ds=='sticky')
                    w.writerow([ds,seed,i,*x,c,*u,m,*s])
                    block.append(s[:5])
                results.setdefault(ds,[]).append(block)
    with open('scores.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('domain method n utility hit coverage asks extra'.split())
        for ds,b in results.items():
            for m,s in zip(names,np.mean(b,axis=0)): w.writerow([ds,m,len(b),*np.round(s,9)])
    b=np.array(results['iid'])[:,:,0]
    diff=b[:,[-2]]-b
    rng=np.random.default_rng(9001)
    boot=np.zeros((10000,len(names)))
    for g in np.split(diff,5):
        for j in range(0,10000,100):
            boot[j:j+100]+=g[rng.integers(1000,size=(100,1000))].mean(1)/5
    with open('paired.csv','w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('control delta lo hi seed171 seed271 seed371 seed471 seed571'.split())
        for k,m in enumerate(names):
            w.writerow([m,*np.round([diff[:,k].mean(),*np.quantile(boot[:,k],[.025,.975]),*diff[:,k].reshape(5,-1).mean(1)],9)])
    fig,ax=plt.subplots(figsize=(6.6,3.2),layout='constrained')
    for j,ds in enumerate(['iid','iris','wine']):
        y=np.mean(results[ds],axis=0)[:-1,0]
        ax.plot(np.arange(9),y,'o',label=ds,color=['#15446b','#dc6417','#299076'][j],ms=7)
    ax.set_xticks(range(9),names[:-1],rotation=30,ha='right')
    ax.legend(ncol=3,frameon=False)
    ax.set_ylabel('Mean net reward')
    ax.grid(axis='y',alpha=.25)
    fig.savefig('paper/results.png',dpi=220)
if __name__=='__main__': run()
