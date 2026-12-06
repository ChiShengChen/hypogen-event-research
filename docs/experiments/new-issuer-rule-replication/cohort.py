from pathlib import Path
import collections,csv,io,json,hashlib,zipfile,datetime,re
R=Path(__file__).parent;z=zipfile.ZipFile(R.parent/'principled/sec.zip')
def lines(n):return csv.DictReader(io.TextIOWrapper(z.open(n),encoding='utf8'),delimiter='\t')
def save(n,x):(R/'inputs'/n).write_text(json.dumps(x,indent=2,ensure_ascii=False))
subs={r['adsh']:r for r in lines('sub.txt') if r['form']=='10-Q' and r['countryba']=='US' and r['sic'] and r['period'].startswith('2024')}
rev=['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','SalesRevenueNet']
tags=rev+['OperatingIncomeLoss','GrossProfit','CostOfRevenue','CostOfGoodsAndServicesSold','SellingGeneralAndAdministrativeExpense','ResearchAndDevelopmentExpense','OperatingExpenses']
facts=collections.defaultdict(lambda:collections.defaultdict(dict))
for f in lines('num.txt'):
 if f['adsh'] not in subs or f['tag'] not in tags or f['qtrs']!='1' or f['uom']!='USD' or f['segments'] or f['coreg'] or not f['version'].startswith('us-gaap') or not f['value']:continue
 facts[f['adsh']][f['tag']][f['ddate']]=float(f['value'])
pool={};blocked={'COSTCO','NIKE','STARBUCKS','FEDEX','GENERAL MILLS','PEPSICO','HOME DEPOT','TARGET CORP','BEST BUY','LOWE\'S','LOWES','DOLLAR GENERAL','KROGER','HILLMAN','LINDSAY CORP','AZZ INC','3M CO','ADOBE','AMCOR','AMERICAN WATER WORKS','ACTIVISION'}
for ad,r in sorted(subs.items()):
 if any(b in r['name'] for b in blocked) or r['cik'] in pool:continue
 f=facts.get(ad,{});cur=r['period'];op=f.get('OperatingIncomeLoss',{})
 if cur not in op:continue
 date=lambda s:datetime.datetime.strptime(s,'%Y%m%d').date()
 last=sorted([d for d in op if 358<=(date(cur)-date(d)).days<=372],key=lambda d:abs(365-(date(cur)-date(d)).days))
 if not last:continue
 prev=last[0]
 pairs={k:[t[prev],t[cur]] for k,t in f.items() if prev in t and cur in t};rt=next((k for k in rev if k in pairs and min(pairs[k])>0),None)
 if not rt or op[cur]==op[prev]:continue
 sales=pairs[rt];m={'revenue_growth':100*(sales[1]/sales[0]-1)}
 for name,opts in [('gross_margin',['GrossProfit','CostOfRevenue','CostOfGoodsAndServicesSold']),('sga_ratio',['SellingGeneralAndAdministrativeExpense']),('rd_ratio',['ResearchAndDevelopmentExpense']),('opex_ratio',['OperatingExpenses'])]:
  t=next((k for k in opts if k in pairs),None)
  if t:
   v=100*(pairs[t][1]/sales[1]-pairs[t][0]/sales[0]);m[name]=-v if t.startswith('Cost') else v
 if len(m)<2:continue
 pool[r['cik']]={'name':r['name'],'cik':r['cik'],'sic':r['sic'],'date':str(date(r['filed'])),'period':cur,'prior_period':prev,'accession':ad,'source':'https://www.sec.gov/Archives/edgar/data/'+r['cik']+'/'+ad.replace('-','')+'/'+ad+'-index.htm','operating_income_usd':[op[prev],op[cur]],'facts':pairs,'metrics':m}

old=json.loads((R.parent/'principled/inputs/fixed.json').read_text())
excluded={v['cik'] for v in old}
for path in R.parent.glob('*/inputs/events.json'):
 if path.parent.parent==R:continue
 for v in json.loads(path.read_text()):
  name=v.get('target') or v.get('name') or ''
  if name:blocked.add(name.upper())
  if v.get('cik'):excluded.add(str(v['cik']))
  match=re.search(r'/data/(\d+)/',str(v.get('url') or v.get('source') or ''))
  if match:excluded.add(str(int(match.group(1))))
save('exclusions.json',dict(names=sorted(blocked),ciks=sorted(excluded)))
groups=collections.defaultdict(list)
for c in pool.values():
 if c['cik'] in excluded or any(n in c['name'].upper() for n in blocked):continue
 groups[int(c['sic'])//1000].append(c)
for group in groups.values():group.sort(key=lambda c:hashlib.sha256(('replicate57:'+c['cik']).encode()).hexdigest())
chosen=[]
while len(chosen)<12:
 for k in sorted(groups):
  if groups[k] and len(chosen)<12:chosen.append(groups[k].pop(0))
save('events.json',[dict(id=f'J{j:02}',target=c['name'],date=c['date'],url=c['source'],evidence=f"Reporting period {c['period']}. Prior comparable quarter {c['prior_period']}. Quarterly operating income (USD), prior then current: {c['operating_income_usd']}.") for j,c in enumerate(chosen,1)])
