import concurrent.futures as cf,hashlib,json,random,sys
from generate import R,read,call as terra
from judge import call as astra
g=R/'generation';cards=read('inputs/cards.json')
def dump(x):return json.dumps(x,ensure_ascii=False,sort_keys=True)
def schema(**props):return dict(type='object',properties=props,required=list(props),additionalProperties=False)
S={'type':'string'};B={'type':'boolean'}
def prep(item):
 i=item['event']['id'];base={k:item[k] for k in ('event','card')}
 h=terra(i+'-handoff','Using only the original card, restate its existing 180-day prediction faithfully. Separately specify one distinct observable an investigator can test NOW in a named already-public primary document (e.g. current quarter notes). Provide a concrete comparison or quantitative threshold and how crossing it would update the operating judgment. Preserve the original question and mechanism. Do not invent observed values, assume the source actually provides the figure, leak later results, or use the future quarter as the present test. If no faithful test is possible, set observable to null. Chinese output. '+dump(base),schema(prediction=S,observable={'type':['string','null']}))
 shared=dict(**base,prediction_180d=h['prediction'])
 prior=astra(i+'-base','只依下列材料，寫出公告日對未來180天營運的暫判，指出機制及方向；不寫改判條件，不檢索。'+dump(shared),schema(before=S))
 shared.update(prior)
 arms={};seen={}
 for a in random.Random(i+'55').sample(['C','T'],2):
  payload=dict(shared)
  if a=='T' and h['observable']:payload['observable_at_filing']=h['observable']
  key=hashlib.sha256(dump(payload).encode()).hexdigest()[:16];arms[a]=key;seen[key]=payload
 for key,p in seen.items():(g/(key+'-packet.json')).write_text(dump(p))
 (g/(i+'-arms.json')).write_text(dump(arms))
def criterion(key):
 x=read('generation/'+key+'-packet.json')
 return astra(key+'-rule','根據給定的原始題面與固定營運暫判，鎖定一條具體、能實質改變暫判的條件。充分利用題面已有資訊，不得查資料或假定結果。'+dump(x),schema(change_condition=S))
def test(key):
 x=read('generation/'+key+'-packet.json');rule=criterion(key);locked=dict(**x,**rule)
 astra(key+'-feas','Classify just this locked criterion independently of eventual search success. Is there a plausible way to evaluate the full criterion using contemporaneous or earlier primary evidence as of the date, without needing a future event or a later filing? Label feasible and explain. Do not browse.'+dump([x['event']['date'],rule]),schema(feasible=B,reason=S))
 src=schema(title=S,url=S,published_date=S,locator=S,finding=S)
 v=astra(key+'-check','實際使用 web 查公告日或之前的一手來源，最多六個搜尋查詢，最多一小時。只計研究員自己找到、超出初始摘要且跨越事前條件、足以實質改變原營運判斷的證據。查不到允許提早結束；提供原始網址與段落、數值及時間。'+dump(locked),schema(changed=B,after=S,reasoning=S,sources=dict(type='array',items=src)),search=True)
 masked={k:x[k] for k in ('event','card','prediction_180d','before')}
 astra(key+'-audit','Independently open the cited primary documents using web tools. Score success only if the researcher already found dated, scope-matched, new evidence beyond the initial summary, crossing the frozen condition and materially changing the original operating judgment. Reject confirmations or later reports. Do not rescue a failure by finding new evidence. Give source URL as cited by researcher and exact locator; use an empty verified_url if none. Chinese reason.'+dump([masked,rule,{k:v[k] for k in ('after','reasoning','sources')}]),schema(success=B,reason=S,verified_url=S,locator=S),search=True)
def batch(fn,jobs):
 with cf.ThreadPoolExecutor(12) as ex:list(ex.map(fn,jobs))
if __name__=='__main__':
 if sys.argv[1]=='prepare':batch(prep,cards)
 else:
  keys=sorted({k for x in cards for k in read('generation/'+x['event']['id']+'-arms.json').values()})
  random.Random(5506).shuffle(keys);batch(test,keys)
