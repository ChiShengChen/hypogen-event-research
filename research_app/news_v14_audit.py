"""Optional arithmetic audit. Do not change a forecast based on prose."""
import re
from statistics import mean, median

from .news_v14 import midpoint


def arithmetic(history, rows):
    excess = [b[0] - midpoint(a) for a,b in zip(history,history[1:])]
    reference = dict(average=mean(excess), median=median(excess),
                     minimum=min(excess), maximum=max(excess),
                     latest=excess[-1], guide=midpoint(history[-1]))
    checks = []
    for j, (_, _, why) in enumerate(rows):
        for word, stat in (("平均", "average"), ("中位數", "median")):
            if word not in why or "%" in why or "％" in why:
                continue
            numbers = [float(v) for v in re.findall(r"[-+]?\d+\.\d+", why)]
            if not numbers:
                continue
            # A flag is a request for human review, never a semantic verdict.
            nearest = min(numbers, key=lambda x:abs(x-reference[stat]))
            checks.append(dict(row=j, stat=stat, closest=nearest,
                               review=abs(nearest-reference[stat]) > .01001))
    return dict(excess=excess, reference=reference, checks=checks)
