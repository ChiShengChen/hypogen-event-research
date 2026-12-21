"""Auditable competing explanations. Weights are votes, not probabilities."""
from datetime import date
from pydantic import Field, model_validator
from .news_gap import Closed, News, mechanism, CHECKS

PATH = "/api/hypogen/v4/news-gap"


class Context(Closed):
    news: News
    volatility: float = Field(gt=0,le=2)
    flow: float | None = Field(default=None,ge=-3,le=3)
    flow_through: date | None = None
    peer_pe: float | None = Field(default=None,gt=0)
    peers: int = Field(ge=0)
    peer_through: date | None = None

    @model_validator(mode="after")
    def boundaries(self):
        if (self.flow is None) != (self.flow_through is None):
            raise ValueError("flow needs its cutoff")
        if self.flow_through and self.flow_through >= self.news.closes[-1].day:
            raise ValueError("use lagged flows")
        if (self.peer_pe is not None) != (self.peers >= 2):
            raise ValueError("minimum two peers")
        if self.peer_through != (self.news.closes[-1].day if self.peer_pe else None):
            raise ValueError("peer date mismatch")
        return self


def rank(ctx: Context):
    v3 = mechanism(ctx.news)
    diag = v3["diagnostic"]
    b = diag["baseline"]
    e, p, r = b["reaction"], b["runup"], b["revision"]
    z = e/ctx.volatility
    pe = ctx.news.closes[-1].issuer/ctx.news.eps
    premium = pe/ctx.peer_pe-1 if ctx.peer_pe else None
    side = diag["reaction_direction"]
    scores = dict(under=0,over=0,rerating=0,lag=0)
    if v3["mechanism"] in scores:
        scores[v3["mechanism"]] += 2
    if abs(z) >= 1:
        scores["over"] += 2
    if abs(e) < abs(r) and e*r > 0:
        scores["under"] += 1
    if p*r > 0 and abs(p) >= abs(r):
        scores["lag"] += 1
    if ctx.flow is not None and ctx.flow*side:
        scores["over" if ctx.flow*side < 0 else ("rerating" if e*r<0 else "under")] += 1
    if premium is not None and premium*side:
        scores["over" if premium*side>0 else ("rerating" if e*r<0 else "under")] += 1
    if e*r < 0:
        scores["rerating"] += 1
    order = sorted(scores,key=scores.get,reverse=True)
    best, second = order[:2]
    if scores[best] == scores[second] or min(abs(e),abs(r))<.0035:
        best = "unknown"
    direction = {"lag":0,"unknown":0,"under":side,"over":-side,"rerating":side}[best]
    return dict(schema_id="hypogen.news_gap.v4", votes=scores, mechanism=best,
                direction=direction, label=CHECKS[best][0], check=CHECKS[best][1],
                z=z, premium=premium, v3=v3, research_only=True)
