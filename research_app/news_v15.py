"""Evidence-conditioned routing with a deterministic statistical abstention option."""
import json
import re
from statistics import median

from .news_v14 import hybrid, midpoint, mix


def regime(history):
    # Guidance-relative residuals avoid treating a seasonal change in sales as a break.
    errors = [100*(b[0]/midpoint(a)-1) for a,b in zip(history,history[1:])]
    center = median(errors[:3])
    scale = max(1., 1.4826 * median(abs(e-center) for e in errors[:3]))
    jump = (errors[-1]-center)/scale
    drift = (min(errors[2:])-max(errors[:2]) > 1. or
             min(errors[:2])-max(errors[2:]) > 1.)
    return dict(errors=errors, jump=jump, shift=drift, alert=abs(jump)>=2 or drift)


def quality(rows, terms):
    hits, checks = [], []
    for _, _, text in rows:
        hits.append(sorted({t for t in terms if t and t.lower() in text.lower()}))
        checks.append(bool(re.search("若|一旦|除非|反證|推翻|反駁|不成立|失效",text)))
    return dict(hits=hits, checks=checks, anchored=sum(map(bool,hits)),
                distinct=len(set().union(*hits)), testable=sum(checks))


def route(history, reply, terms):
    base = hybrid(history, reply)
    state = regime(history)
    emp = base["empirical"]
    # Downweight old misses only when the residual detector fires.
    stats = [(w,x) for w,(_,x) in zip((.1,.1,.35,.45),emp)] if state["alert"] else emp
    diagnostic = dict(anchored=0, distinct=0, testable=0)
    weight, reason = 0., "invalid"
    if "error" not in base:
        diagnostic = quality(json.loads(reply), terms)
        ai = base["native"]
        center = sum(p*x for p,x in ai)
        xs = [x for _,x in emp]
        ref = median(xs)
        spread = max(1.,max(xs)-min(xs))
        if diagnostic["anchored"] < 2 or diagnostic["distinct"] < 2 or diagnostic["testable"] < 2:
            reason = "weak evidence"
        elif abs(center-ref) > 2*spread:
            reason = "unsupported extrapolation"
        elif state["alert"]:
            weight, reason = .5, "residual shift"
        elif ai[0][1] <= min(xs) and ai[-1][1] >= max(xs):
            weight, reason = .25, "covers observed range"
        else:
            reason = "retain statistics"
    return dict(regime=state, quality=diagnostic, ai_weight=weight, reason=reason,
                statistical=stats, empirical=emp, proposed=base["native"],
                v15=mix(stats,base["native"],weight) if weight else stats,
                error=base.get("error"))
