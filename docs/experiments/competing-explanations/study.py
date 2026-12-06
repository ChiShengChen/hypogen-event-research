"""Paired selector experiment. No evidence is supplied to generation, critique or validity review."""
from pathlib import Path
import json,sys,math,random,hashlib,traceback
from concurrent.futures import ThreadPoolExecutor,as_completed
from generate import call as terra
from judge import call as audit
R=Path(__file__).resolve().parent;G=R/'generation'
def get(p):return json.loads(p.read_text())
def load(s):return get(G/(s+'.json'))
METRICS={'revenue_growth':'quarterly consolidated revenue, year-over-year percent change; flat if absolute change <=2%', 'gross_margin':'gross profit / net revenue, year-over-year percentage-point change; flat if absolute change <=0.5pp','sga_ratio':'selling, general and administrative expense / net revenue, year-over-year pp change; flat if abs <=0.5pp','rd_ratio':'research and development expense / net revenue, year-over-year pp change; flat if abs <=0.5pp','opex_ratio':'operating expenses / net revenue, year-over-year pp change; flat if abs <=0.5pp'}
def obj(props):return dict(type='object',additionalProperties=False,properties=props,required=list(props))
def array(it,n):return dict(type='array',items=it,minItems=n,maxItems=n)
S=dict(type='string');B=dict(type='boolean');weights=array(dict(type='integer',minimum=1,maximum=100),3)
card=obj(dict(question=S,explanation_A=S,explanation_B=S,metric=dict(type='string',enum=list(METRICS)),A_weights=weights,B_weights=weights,update=S,failure=S))
opts=obj(dict(cards=array(card,3)));rank=obj(dict(choice=dict(type='integer',minimum=0,maximum=2),readiness=array(dict(type='integer',minimum=0,maximum=100),3),reason=S))
valid=obj(dict(valid=B,reason=S))
def txt(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def create(e):
 i=e['id'];base=txt(dict(event=e,metric_definitions=METRICS))
 cs=terra(i+'-draft','Work as an equity research analyst as of filing day. Given the reported year-on-year change in operating income, propose three distinct one-hour questions for this issuer. For EACH, specify two competing plausible operating explanations, a single metric from the catalog, and different predictions such that observing it can weaken one explanation. No tool calls. Give conditional relative weights (down, flat, up) under A and B, separately; each triple normalized by the evaluator. Explain operating decision and what remains unidentified. Hypotheses, not assertions or forecasts. Avoid inferring customer-level facts. Answer concisely in English. '+base,opts)['cards']
 # Both methods receive exactly the same generation and reflection, and the same card order.
 j=terra(i+'-reflection','Independently critique the three candidates. Choose one zero-based ID for the most valuable discriminating operating question. For each card estimate ex ante probability (0..100) of both obtaining that metric today and interpreting it for this issuer. Penalize unsupported causal attribution or indistinguishable explanations. Only choose, do not rewrite. No tools. '+base+txt(cs),rank)
 def js(c):
  a,b=([v/sum(l) for v in l] for l in [c['A_weights'],c['B_weights']]);m=[(v+w)/2 for v,w in zip(a,b)]
  return sum(.5*v*math.log2(v/z)+.5*w*math.log2(w/z) for v,w,z in zip(a,b,m))
 scores=[js(c)*q/100 for c,q in zip(cs,j['readiness'])]
 out=dict(reflection=j['choice'],structured=max(range(3),key=scores.__getitem__),scores=scores)
 (G/(i+'-picks.json')).write_text(txt(out));return cs,out
def grade(e):
 i=e['id'];cs=load(i+'-draft')['cards'];p=load(i+'-picks')
 for k in sorted({p['reflection'],p['structured']}):
  audit(f'{i}-valid-{k}','Blind economic validity review. No tools and no outcome access. Return valid=true only if both competing explanations are plausible given input, concern distinct operating mechanisms, and the specified measure could economically favor one over the other; a sign test need not prove causality. Reject tautological restatements, invented facts, reasoning that requires an unobserved fact to infer the claimed shift, or failure to say what observation would weaken which explanation. Assess the named issuer and reported operating-income change. '+txt([e,METRICS,cs[k]]),valid)
def batch(fn,es):
 with ThreadPoolExecutor(max_workers=24) as pool:
  jobs={pool.submit(fn,e):e['id'] for e in es}
  for f in as_completed(jobs):
   i=jobs[f]
   try:f.result();print(i,'ok',flush=True)
   except Exception as err:print(i,'ERROR',repr(err),flush=True)
if __name__=='__main__':batch(create if sys.argv[1]=='create' else grade,get(R/'inputs/events.json'))
