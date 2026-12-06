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
 new=choose(row,cs,terra)['choice'];old=cs[0]['id']
 d=terra(i+'-draft',(R/'inputs/draft-rule.txt').read_text()+json.dumps(row))
 t=terra(i+'-reflection',(R/'inputs/reflect-rule.txt').read_text()+json.dumps([row,d],ensure_ascii=False))[0]
 mapping={}
 for a,c in [('A',by[old]),('B',by[new]),('T',t)]:
  value=card(c);key=hashlib.sha256(json.dumps([i,value],sort_keys=True).encode()).hexdigest()[:16];mapping[a]=key
  save(key+'-card',dict(event=row,card=value))
 save(i+'-allocation',dict(arms=mapping,old_id=old,new_id=new,pool=s['selected_ids']))
def check(key):
 x=read('generation/'+key+'-card.json');packet=json.dumps(x,ensure_ascii=False)
 p=astra(key+'-prior','用公告當日資料與匿名題面先鎖定營運基準與一條可操作的具體改判條件。單純確認或補充數字不足。不得檢索。輸出 JSON 欄位 before, change_condition。'+packet)
 v=astra(key+'-check','實際檢索公告當日或更早的一手文件，最多六次搜尋查詢，可提早結束。依已鎖定條件判斷新資訊是否實質改變未來180天的營運判斷。不可事後改門檻或使用後續資料。沒有充分證據就記錄失敗。輸出 JSON 欄位 changed 布林、after、reasoning、sources 陣列（title,url,published_date,locator,finding）。'+packet+json.dumps(p,ensure_ascii=False),search=True)
 astra(key+'-audit','Independently open the cited original dated primary documents with web tools. Only score true if the researcher already found new, verified, dated source evidence crossing the pre-search condition and changing the operating assessment. Do not rescue a failed search with a new discovery. Reject confirmations, later evidence and scope mismatches. Return JSON success boolean, reason (Chinese), verified_url, data (locator and figures).'+json.dumps([x,p,v],ensure_ascii=False),search=True)
def batch(fn,items,n):
 with cf.ThreadPoolExecutor(n) as ex:
  futures={ex.submit(fn,t):t for t in items}
  for f in cf.as_completed(futures):
   try:f.result()
   except Exception as err:print('ERROR',futures[f],repr(err),flush=True)
if __name__=='__main__':
 if sys.argv[1]=='gen':batch(work,rows,10)
 else:batch(check,sorted({k for r in rows for k in read('generation/'+r['id']+'-allocation.json')['arms'].values()}),16)
