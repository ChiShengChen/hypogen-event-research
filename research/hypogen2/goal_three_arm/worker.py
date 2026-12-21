"""One isolated process per method/case, using that method's source tree."""
import hashlib,json,sys,time
from pydantic import BaseModel,ConfigDict
from research_app import auto_questions as aq
from research_app.adapters import ScenarioCodex

class NativeCard(BaseModel):
 model_config=ConfigDict(extra='forbid')
 question:str; mechanism:str; rival:str; expected:str; alternative:str; check:str
NATIVE='你是公司基本面研究員，使用繁體中文，只根據提供資料提出一個有經濟意義、可公開查核且答案會改變公司營運判斷的研究問題。提出假說機制、競爭解釋、各自可觀察結果、查核指標與來源。不得使用外部資料或事後資訊、杜撰數字；缺資料請明說。限 1800 字以內。'
def report_for(e):
 # Only a date is available for publication; use end-of-day UTC conservatively.
 # Collection timestamp is captured after the source was actually opened.
 pub=e['as_of']+'T23:59:59+00:00';collected=e['_bench_collected_at']
 evidence={'id':'E1','kind':'disclosure','synthetic':False,'text_format':'excerpt',
           'quote':e['source_quote'],'source':e['url'],'published_at':pub,'obtained_at':collected,
           'text_normalization':e.get('quote_kind','verbatim_fragment')}
 evidence_rows=[evidence]
 if e.get('supporting_quote'):
  evidence_rows.append({**evidence,'id':'E2','quote':e['supporting_quote'],
                        'text_normalization':e.get('supporting_quote_kind','verbatim_fragment')})
 return {'event_text':e['source_title'],'target':e['target'],'as_of':collected,
         'horizon':'公告後一年','evidence':evidence_rows,'stance_cases':[],'assessment':{}}

def run(data):
 event,arm,mode=data['event'],data['arm'],data['mode']
 report=report_for(event);packet=aq.context(report,1)
 if mode=='packet':return {'packet':packet}
 events=[];adapter=ScenarioCodex(audit=events.extend,reasoning_effort='low',call_timeout=300)
 adapter.prompt_version=18;adapter.identity['prompt_version']=18;adapter.token_receipts=[]
 out={'id':event['id'],'arm':arm,'packet':packet,'method':('ScenarioCodex._call' if arm=='native' else 'auto_questions.attach')}
 started=time.monotonic()
 try:
  if arm=='native':
   result,_=adapter._call(NativeCard,NATIVE,packet);out['card']=result.model_dump()
   if not all(isinstance(v,str) and v.strip() for v in out['card'].values()):raise ValueError('empty card')
  else:
   aq.attach(report,adapter,1);out['compiled']=report['auto_questions'];rows=out['compiled']['selected']
   if rows:
    x=rows[0];out['card']={k:x[k] for k in ('question','mechanism','rival','expected','alternative')}
    out['card']['check']=x['scope']+'／'+x['metric']+'；'+x['source']+'；'+x['period']
   else:out['error']='production screening returned no card'
 except Exception as e:out['error']=type(e).__name__+': '+str(e)
 out['elapsed_seconds']=round(time.monotonic()-started,3);out['usage']=adapter.token_receipts
 out['session_hashes']=[hashlib.sha256(e['thread_id'].encode()).hexdigest() for e in events if e.get('type')=='thread.started']
 out['model_messages']=[e['item']['text'] for e in events if e.get('type')=='item.completed' and e.get('item',{}).get('type')=='agent_message']
 out['model_turn_count']=sum(e.get('type')=='turn.completed' for e in events)
 return out
if __name__=='__main__':
 try: print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=False))
 except Exception as e: print(json.dumps({'fatal':type(e).__name__+': '+str(e)},ensure_ascii=False));sys.exit(1)
