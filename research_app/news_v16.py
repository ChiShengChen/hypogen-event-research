"""Finite accounting scenarios and walk-forward conditional CRPS selection."""
import json
from math import isfinite
from statistics import mean, median

from .news_v11 import crps
from .news_v14 import hybrid, midpoint, mix, verify
from .news_v15 import route


def ledger(cost, margin):
    if not (0 < cost < 1e6 and -5 < margin < 1):
        raise ValueError("accounting inputs")
    sales = cost / (1-margin)
    return dict(cost=cost, margin=margin, sales=sales, gross=sales-cost)


def history(f):
    return [row[:3] for row in f["history"]]


def menu(f):
    """Generate supported cost and margin paths, never use the current auxiliary value."""
    rows = f["history"]
    g = midpoint(rows[-1])
    pairs = [(g*b[3]/midpoint(a), 1-b[3]/b[0]) for a,b in zip(rows,rows[1:])]
    c, m = median(x for x,y in pairs), median(y for x,y in pairs)
    # Four joint analogues plus a cost-only and margin-only stress on both sides.
    choices = [(a,b,"joint",i+1) for i,(a,b) in enumerate(pairs)]
    for op in (min,max):
        choices += [(op(x for x,y in pairs),m,"cost",0),
                    (c,op(y for x,y in pairs),"margin",0)]
    return sorted([dict(**ledger(a,b),driver=k,source=i) for a,b,k,i in choices],
                  key=lambda x:x["sales"])


def retrieve(f):
    # Compare the current auxiliary intensity with earlier same-company periods.
    rows = f["history"]
    if rows[-1][4] is None:
        return None
    ratios = [r[4]/r[0] for r in rows]
    i = min(range(4),key=lambda j:abs(ratios[j]-ratios[-1]))
    return dict(quarter=i+1, miss=round(100*(rows[i+1][0]/midpoint(rows[i])-1),4),
                distance=round(abs(ratios[i]-ratios[-1]),6))


def terms(f):
    return [f["field"],"成本","毛利",f["sector"]]


def condition(f):
    h = history(f)
    e = route(h, "", [])["regime"]
    r = retrieve(f)
    return ("shift" if e["alert"] else "stable") + (
        "-similar" if r and r["distance"]<=.10 else "-distant")


def proposal(f, rows):
    if not isinstance(rows,list) or len(rows)!=3:
        raise ValueError("shape")
    choices = menu(f)
    points = []
    for row in rows:
        if not isinstance(row,list) or len(row)!=3:
            raise ValueError("columns")
        p,i,why = row
        if type(i)!=int or not 1<=i<=len(choices):
            raise ValueError("unsupported ledger")
        points.append([p,choices[i-1]["sales"],why])
    d = verify(points)
    return d, [(p,choices[row[1]-1]["cost"]) for (p,_),row in zip(d,rows)], [
        (p,100*choices[row[1]-1]["margin"]) for (p,_),row in zip(d,rows)]


def select(key, cutoff, records):
    """Only already published outcomes. Four zero-gain pseudo observations."""
    previous = [r for r in records if r["published"] < cutoff]
    local = [r for r in previous if r["key"]==key]
    gains = []
    for j in range(3):
        global_gain = sum(r["gains"][j] for r in previous)/(4+len(previous))
        gains.append((sum(r["gains"][j] for r in local)+4*global_gain)/(4+len(local)))
    index = max(range(3),key=lambda j:gains[j]) if len(previous)>=10 else 1
    return dict(index=index, weight=[0.,.5,1.][index], estimated=gains,
                n=len(previous), local=len(local), key=key)


def forecast(f, rows, cutoff, records):
    stat = route(history(f),"",[])["statistical"]
    chosen = select(condition(f),cutoff,records)
    try:
        ai,cost,margin = proposal(f,rows)
    except (ValueError,TypeError):
        return dict(stat=stat,ai=stat,final=stat,selection=chosen,used=0.,invalid=True)
    w = chosen["weight"]
    return dict(stat=stat,ai=ai,cost=cost,margin=margin,selection=chosen,
                used=w,invalid=False,final=mix(stat,ai,w))


def settle(out, published, y):
    s,a = out["stat"],out["ai"]
    return dict(key=out["selection"]["key"], published=published,
                gains=[crps(s,y)-crps(mix(s,a,w),y) for w in (0,.5,1)])
