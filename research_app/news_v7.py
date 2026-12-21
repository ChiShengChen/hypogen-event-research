"""Open question -> as-of issuer universe -> accounting hypotheses. No outcomes or orders."""
from dataclasses import asdict
from statistics import median
from pydantic import Field, model_validator
from . import analyst_core, hypothesis_generation as generation, reasoning_lab
from .causal_research import bridge
from .research_loop import seeds
from .news_gap import Closed

PATH="/api/hypogen/v7/open"


class OpenQuestion(Closed):
    question: str = Field(min_length=2,max_length=12000)
    universe: list[analyst_core.AnalystRequest] = Field(min_length=2,max_length=60)

    @model_validator(mode="after")
    def coherent(self):
        packets=[x.packet for x in self.universe]
        if len(set(p.code for p in packets))!=len(packets):
            raise ValueError("duplicate issuer")
        if len({(p.as_of,p.sales.brief.target) for p in packets})!=1:
            raise ValueError("mixed observation windows")
        if not self.question.strip():
            raise ValueError("empty question")
        return self


def level(q):
    return dict(R=q.revenue_m,C=q.revenue_m-q.gross_m,E=q.gross_m-q.operating_m,O=q.operating_m)


def compact(f):
    return [round(f[k],5) if f[k] is not None else None
            for k in ("revenue_m","gross_pct","operating_m","eps")]


def explore(request):
    p=request.packet
    report=analyst_core.analyze(request)
    prev=p.quarters[-1]
    last=level(prev)
    cur=report.singleQuarter
    if cur.get("decision")=="blocked" or not cur.get("v3"):
        raise ValueError("insufficient basis for quantitative research")
    base=cur["v3"]
    # A company-specific historical completion ratio. Never project units or FX exposure.
    m=p.sales.brief.past
    obs=p.sales.observations
    ratios=[m[j+2]/(m[j]+m[j+1]) for j in range(len(m)-3,-1,-3)]
    partial=sum(x.sales_m for x in obs)
    end=partial*median(ratios) if len(obs)==2 else None
    rev=base["revenue_m"]
    gross=base["gross_m"]
    op=base["operating_m"]
    now=dict(R=rev,C=rev-gross,E=gross-op,O=op)
    ideas=[asdict(i) for i in seeds(bridge(last,now))]
    forecasts={"analyst":now,"flat":last,"season":level(p.quarters[-4])}
    if end is not None:
        sales=partial+end
        forecasts["monthly"]=dict(R=sales,C=sales*last["C"]/last["R"],E=last["E"],
                                    O=sales*(1-last["C"]/last["R"])-last["E"])
    # R1 generative worlds, R4 identification and counterfactual tests. Do not
    # import US dollar-trained R4 coefficients into a TWD accounting panel.
    worlds=None
    if len(p.quarters)>=5:
        worlds=reasoning_lab.reason(dict(p=level(p.quarters[-5]),last=last,
                                         prior=forecasts["season"],anchor=last))
        f=worlds["forecast"]
        forecasts["induction"]={k:f[k] for k in "RCEO"}
    test=next_question=None
    if len({(x["R"],x["O"]) for x in forecasts.values()})>1:
        test=generation.discriminator("analyst",forecasts,prev.revenue_m)
        next_question=generation.question(forecasts,dict.fromkeys(forecasts,1/len(forecasts)))
    # These are accounting differences, not identified causes of a news shock.
    return dict(code=p.code,name=p.sales.brief.event.issuer,role=request.sector,
                as_of=str(p.as_of),target=p.sales.brief.target,
                point=compact(base),v2=compact(cur["v2"]),decision=cur["decision"],
                previous=compact(dict(revenue_m=prev.revenue_m,operating_m=prev.operating_m,
                                      gross_pct=100*prev.gross_m/prev.revenue_m,eps=prev.eps)),
                months_seen=len(obs),reported_m=partial,completion_ratio=median(ratios),
                completion_n=len(ratios),alternate_last_month_m=end,
                remaining_m=rev-partial,drivers=ideas,bridge=bridge(last,now),
                worlds=worlds,forecasts=forecasts,discriminator=test,next_question=next_question,
                claims=report.annual["hypotheses"],checks=cur["checks"],
                inquiry=report.research["inquiry_v8"],steps=report.research["rechecks"],
                sources=sorted({q.source for q in p.quarters}|set(p.history_sources.values())|
                               {x.source for x in obs}|{p.sales.brief.event.source}|
                               {e.source for e in report.driverEvidence}))


def prepare(payload:OpenQuestion):
    return dict(schema_id="hypogen.news.v7",question=payload.question,
                research_only=True,unit="TWD_m, gross %, operating TWD_m, EPS TWD",
                candidates=[explore(x) for x in payload.universe])
