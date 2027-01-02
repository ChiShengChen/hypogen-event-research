"""V5 arbitration uses independent directions and only already settled calibration rows."""
from datetime import date
from typing import Literal
from pydantic import Field, model_validator
from .news_gap import Closed
from .news_v4 import Context, rank

PATH = "/api/hypogen/v5/news-gap"
Side = Literal[-1, 0, 1]


class Settlement(Closed):
    key: str = Field(pattern=r"^[0-9]{5,12}$")
    code: str = Field(pattern=r"^[0-9]{4}$")
    exit: date
    kind: Literal["over","under","lag","rerating","unknown"]
    large: bool
    raw: Side
    rule: Side
    excess: float = Field(ge=-5,le=5)


class Request(Closed):
    context: Context
    raw: Side
    history: list[Settlement] = Field(max_length=300)

    @model_validator(mode="after")
    def check(self):
        n = self.context.news
        if len({h.key for h in self.history})!=len(self.history):
            raise ValueError("duplicate history")
        if any(h.exit>=n.published.date() or h.code==n.code for h in self.history):
            raise ValueError("history must settle before publication and exclude this issuer")
        return self


def arbitrate(req: Request):
    ctx=req.context
    v4=rank(ctx)
    raw,rule=req.raw,v4["direction"]
    large=abs(v4["z"])>=1
    # Downweight differing mechanism and volatility regime. Cap outlier influence.
    pairs=[h for h in req.history if h.raw!=h.rule and bool(h.raw)==bool(raw)]
    def weight(h):
        return (2 if h.kind==v4["mechanism"] else 1)*(2 if h.large==large else 1)
    def reliability(field):
        def pnl(h):
            side=getattr(h,field)
            return side*max(-.05,min(.05,h.excess))-.0035*abs(side)
        return sum(weight(h)*pnl(h) for h in pairs)/(10+sum(map(weight,pairs)))
    a,b=reliability("raw"),reliability("rule")
    evidence=[]
    if rule:
        if ctx.flow is not None and ctx.flow*rule>0:
            evidence.append("flow")
        if v4["premium"] is not None and v4["premium"]*rule<0:
            evidence.append("peer")
        if v4["v3"]["diagnostic"]["baseline"]["revision"]*rule>0:
            evidence.append("earnings")
    choice,why=raw,"agree"
    if raw!=rule:
        why="keep"
        if len(pairs)<6:
            why="cold"
        elif (rule and len(pairs)>=12 and b>0 and b-a>=.01 and len(evidence)>=2):
            choice,why=rule,("flip" if raw else "add")
        elif raw and a<0 and (not rule or len(evidence)>=1):
            choice,why=0,"veto"
    return dict(schema_id="hypogen.news_gap.v5",direction=choice,action=why,
                raw=raw,rule=rule,mechanism=v4["mechanism"],evidence=evidence,
                n=len(pairs),large=large,raw_score=a,rule_score=b,research_only=True)
