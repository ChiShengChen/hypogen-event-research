"""Cumulative adapters over dated quarterly filings. Currency amounts are in millions."""
from collections import Counter
from math import exp,log
from statistics import mean,median
from types import SimpleNamespace
from . import analyst_numbers as analyst, hypothesis_generation as gen, reasoning_rank as rank, research_selection as choose
from .news_v11 import crps,validate

def state(change):
    return "high" if change>.05 else "low" if change<-.05 else "flat"

def prepare(rows):
    if len(rows)<5 or any(x["date"]>=y["date"] for x,y in zip(rows,rows[1:])):
        raise ValueError("chronological filings required")
    books=[gen.check(dict(R=r["sales"],C=r["cost"],E=r["opex"],O=r["profit"])) for r in rows]
    last=books[-1]
    base=last["R"]
    guide=rows[-1]["guide"]
    candidates=rank.options(books[-5],last,books[-4])
    errors=[b["sales"]/a["guide"]-1 for a,b in zip(rows,rows[1:])]
    center=guide*(1+median(errors)/2)
    def projected(sales):
        return gen.project(last,(log(sales/base),last["O"]/base*(sales/base-1),0))
    worlds=[(projected(guide*(1+x)),1/len(errors)) for x in errors]
    ctx=dict(last=last,base=base,legacy=candidates,scales=[.035,.02,.015])
    pool=gen.pool(ctx,projected(center),worlds)
    # Evaluate competitive regret under historical sales, cost and expense shocks.
    tests={}
    for i,(a,b) in enumerate(zip(books,books[1:])):
        shock=gen.movement(a,b)
        tests[str(i)]=gen.project(last,shock)
    tests.update({f"guide{i}":w for i,(w,_) in enumerate(worlds)})
    losses={k:[rank.loss(f,w,base) for w in tests.values()] for k,f in pool.items()}
    floor=list(map(min,zip(*losses.values())))
    regret={k:[x-y for x,y in zip(vals,floor)] for k,vals in losses.items()}
    risk={k:.75*mean(losses[k])+.25*max(v) for k,v in regret.items()}
    selected=min(risk,key=risk.get)
    worst=max(range(len(floor)),key=regret[selected].__getitem__)
    rival=min(losses,key=lambda k:losses[k][worst])
    audit=dict(choice=selected,adversary=list(tests)[worst],challenger=rival,
               max_regret=round(regret[selected][worst],3),test=gen.discriminator(selected,pool,base))
    # Estimate the value of opening one latest balance-sheet field. No current
    # value goes into query selection. Use earlier shifts paired to settled surprises.
    options={}
    ids=list(pool)
    for field in choose.SOURCES:
        labels=[state(rows[j][field]/rows[j-1][field]-1) for j in range(1,len(rows)-1)]
        mass=[0]+[labels.count(s)/len(labels) for s in choose.STATES[1:]]
        vectors={}
        for s in choose.STATES[1:]:
            sub=[worlds[j][0] for j,label in enumerate(labels,1) if label==s]
            vectors[s]=[mean(rank.loss(pool[k],w,base) for w in sub) if sub else 0 for k in ids]
        model={"queries":{field:dict(mass=mass,**vectors)}}
        z={k:[int(k==other) for other in ids] for k in ids}
        options[field]=choose.scenarios(model,z,{k:dict(regret=risk[k]) for k in ids},field)
    best=max(options,key=lambda k:options[k]["value"])
    ask=best if options[best]["value"]>choose.COST else None
    receipt=None
    if ask:
        receipt=dict(field=ask,state=state(rows[-1][ask]/rows[-2][ask]-1))
    winner=choose.apply(dict(ask=ask,error=selected,options=options),receipt)
    # Build profit bridges with the original analyst's margin and income code.
    records=[SimpleNamespace(revenue_m=x["sales"],gross_m=x["sales"]-x["cost"],
             operating_m=x["profit"],net_m=x["net"]) for x in rows[-4:]]
    income=[]
    for key,p in analyst.SCENARIOS:
        revenue=guide*(1+analyst.quantile(errors,p))
        forecast=analyst.income("next",revenue,analyst.rates(records,None,p),None)
        income.append([round(forecast[k]*100/base,3) for k in ("revenue_m","operating_m","net_m")])
    spread=100*(analyst.quantile(errors,.75)-analyst.quantile(errors,.25))
    count=2+sum(spread>t for t in (2,5,10))
    def idx(value):return round(100*value/base,3)
    audit["test"]["threshold"]=idx(audit["test"]["threshold"])
    return dict(C={k:[idx(f["R"]),idx(f["O"])] for k,f in pool.items()},
              D=audit,E=dict(value={k:round(v["value"],4) for k,v in options.items()},
                 receipt=receipt,choice=winner),F=income,H=count)

def calibrate(rows,settled):
    """Shrink temperature selection toward identity. Only prior forecasts enter."""
    def adjust(data,t):
        mass=[(r[0]/100)**t for r in data]
        return [[100*w/sum(mass),*r[1:]] for w,r in zip(mass,data)]
    def loss(pair,t):
        old,y=pair
        return crps([(p/100,a+b) for p,a,b,*_ in adjust(old,t)],y)
    grid=[1,.5,.75,1.25,1.5,2]
    scores=[sum(loss(pair,t) for pair in settled)+2*(t-1)**2 for t in grid]
    t=grid[scores.index(min(scores))] if len(settled)>=4 else 1
    return adjust(rows,t),dict(n=len(settled),temperature=t,scores=scores)

