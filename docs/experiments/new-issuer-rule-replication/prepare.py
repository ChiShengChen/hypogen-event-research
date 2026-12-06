import concurrent.futures as cf,hashlib,json,os,time,sys
from generate import R,call as terra,read,run
from native import run as native
from judge import call as astra
from rank import choose,card
g=R/'generation';os.environ['RESEARCH_CODEX_MODEL']='gpt-6.1-terra'
rows=read('inputs/events.json')
def save(name,value):(g/(name+'.json')).write_text(json.dumps(value,ensure_ascii=False,indent=2))
def work(row):
 i=row['id'];run((row,'v12'))
 try:native(row,'replay')
 except Exception as err:
  q=read('inputs/'+i+'-request.json');save(i+'-first',read('generation/'+i+'-response.json'))
  result=terra(i+'-repair',q['instruction']+' Correct validation error: '+str(err)+json.dumps(q['data'],ensure_ascii=False),q['schema']);save(i+'-response',result);native(row,'replay')
 s=read('generation/'+i+'-report.json')['hypothesis_shortlist'];by={c['id']:c for c in s['candidates']};cs=[by[k] for k in s['selected_ids']]
 chosen=cs[0]
 base=dict(event=row,card=card(chosen))
 shared=handoff(base)
 return dict(id=i,native_id=chosen['id'],packet=shared)

def dump(x):return json.dumps(x,ensure_ascii=False,sort_keys=True)
def schema(**props):return dict(type="object",properties=props,required=list(props),additionalProperties=False)
S={"type":"string"}
def handoff(base):
 i=base["event"]["id"]
 h=terra(i+'-handoff','Using only the original card, restate its existing 180-day prediction faithfully. Separately specify one distinct observable an investigator can test NOW in a named already-public primary document (e.g. current quarter notes). Provide a concrete comparison or quantitative threshold and how crossing it would update the operating judgment. Preserve the original question and mechanism. Do not invent observed values, assume the source actually provides the figure, leak later results, or use the future quarter as the present test. If no faithful test is possible, set observable to null. Chinese output. '+dump(base),schema(prediction=S,observable={'type':['string','null']}))
 shared=dict(**base,prediction_180d=h['prediction'])
 prior=astra(i+'-base','只依下列材料，寫出公告日對未來180天營運的暫判，指出機制及方向；不寫改判條件，不檢索。'+dump(shared),schema(before=S))
 shared.update(prior)
 if h['observable']:shared['observable_at_filing']=h['observable']
 return shared

if __name__=='__main__':
 with cf.ThreadPoolExecutor(12) as ex:cards=list(ex.map(work,rows))
 (R/'inputs/cards.json').write_text(json.dumps(cards,ensure_ascii=False,indent=1))
