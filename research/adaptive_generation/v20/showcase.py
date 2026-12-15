"""Build an offline reader from the four frozen V20 reports."""

import json

from .cases import CASES, HERE, payload
from .replay import replay

PAGE = HERE / "Hypogen_V20.html"
TITLES = {
    "flow": "控制器交期",
    "switch": "掃碼結帳",
    "roku": "Roku 新機",
    "toyota": "Toyota 擴廠",
}


def render():
    cases = {}
    for key, source in CASES.items():
        report = replay(key)["supply_research"]
        assert report["search"]["status"] == "off" and report["search"]["calls"] == 0
        cases[key] = {
            "title": TITLES[key],
            "synthetic": key in ("flow", "switch"),
            "date": payload(key).as_of.date().isoformat(),
            "source": source,
            **report,
        }
    data = json.dumps(cases, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return TEMPLATE.replace("@@DATA@@", data)


TEMPLATE = r"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Hypogen V20 ｜ 供應鏈的瓶頸在哪裡？</title>
<style>
:root{--ink:#13372f;--deep:#0b4137;--green:#0a6550;--lime:#d5f58b;--line:#d5e2dc;--muted:#50665e;--mint:#e9f4ed;--ochre:#854312}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:#f3f6f1;font:16px/1.65 system-ui,"PingFang TC","Noto Sans CJK TC",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
main,header,footer{width:min(1140px,93%);margin:auto}
h1,h2,h3,p,dd,dl{margin:0}
h1{font-size:clamp(1.5rem,3vw,2.2rem);letter-spacing:-.03em;line-height:1.35}
h2{font-size:1.18rem}h3{font-size:1.07rem;line-height:1.6}
button,summary,input{font:inherit;cursor:pointer;color:inherit}
button{padding:7px 13px;border-radius:9px;border:1px solid transparent;background:transparent;font-weight:650}
button:hover{border-color:var(--green)}
button[aria-pressed=true]{background:var(--ink);color:white}
:focus-visible{outline:3px solid #cf8416;outline-offset:3px}
.row,header,nav,.brand{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.row,header{justify-content:space-between}
header{padding:18px 0}
.brand{font-size:1.32rem;letter-spacing:-.04em}
.brand:before{content:"H";background:var(--lime);width:34px;height:34px;display:grid;place-items:center;border-radius:10px}
small,footer,.note,dd,li{font-size:.9rem;color:var(--muted)}
small{font-weight:550;letter-spacing:0}
nav{gap:4px;font-size:.95rem}
.hero,.grid{display:grid;gap:16px;grid-template-columns:repeat(2,minmax(0,1fr))}
.hero,article{padding:clamp(17px,2.1vw,26px);border-radius:16px}
.hero{background:var(--deep);color:white;align-items:center;grid-template-columns:1fr 1.35fr;gap:25px}
.hero small{color:var(--lime);display:block;margin-bottom:6px}
.hero p{color:#f0f7ee;border-left:1px solid #ffffff50;padding-left:25px}
article{border:1px solid var(--line);background:white}
#evidence{grid-template-columns:1.2fr 1fr;margin:16px 0}
ul{padding:0;margin:10px 0 0;list-style:none}
li+li{margin-top:9px}
.tag{display:inline-block;color:var(--green);font-weight:700;font-size:.83rem;padding:2px 8px;background:var(--mint);border-radius:6px;margin-right:.6em}
#gap li{padding-left:12px;border-left:3px solid #d6a354;color:var(--ochre)}
#gap p{margin-top:8px}
#lab{margin:16px 0}
#lab button{font-size:.86rem;color:var(--green);border:1px solid var(--line)}
#lab .grid{gap:4%;align-items:center;margin:12px 0}
label{display:grid;grid-template-columns:3em 1fr 3em;align-items:center;min-height:42px;font-weight:600}
input{width:100%;margin:0;height:30px;accent-color:var(--green)}
label.active{color:var(--ochre)}
label.active input{accent-color:#b26322}
output{text-align:right}
#result{background:var(--mint);border-radius:12px;padding:14px 18px}
#formula{color:var(--green);font-weight:700;margin-bottom:5px;font-size:1.1rem}
#binding{font-weight:700}
#walk{margin:21px 0 12px}
.path{border-top:4px solid var(--green)}
.path h3{margin:12px 0}
.path .row{justify-content:flex-start;gap:0}
dl{display:grid;grid-template-columns:5em 1fr;gap:9px 8px;font-size:.93rem}
dt{font-weight:650}
dd{min-width:0}
details{border-top:1px solid var(--line);margin-top:13px;padding-top:10px}
summary{color:var(--green);font-weight:650}
details dl{margin-top:12px}
footer{padding:24px 0}
@media(max-width:780px){
header{display:grid;gap:12px}nav{display:grid;grid-template-columns:1fr 1fr}nav button{padding:7px;border-color:var(--line)}
.grid,.hero,#evidence{grid-template-columns:1fr;gap:12px}
.hero p{border:0;padding:0}
#lab .grid{gap:10px}
dl{display:block}dd{margin-bottom:8px}
}
</style>
</head>
<body>
<header><b class="brand">Hypogen <small>V20　供應鏈研究</small></b><nav aria-label="切換事件"></nav></header>
<main>
<section class="hero" aria-live="polite"><div><small id="stamp"></small><h1>瓶頸在哪裡？<br>誰會受到影響？</h1></div><p id="source"></p></section>
<section id="evidence" class="grid">
<article><h2>從原文找線索</h2><ul id="signals"></ul></article>
<article id="gap"><div class="row"><h2>哪些證據還缺？</h2><span class="tag" id="count"></span></div><p class="note" id="reason"></p><ul id="gaps"></ul></article>
</section>
<article id="lab" hidden>
<div class="row"><h2>試算本月可交付上限 <small>／ 件</small></h2><button id="reset">還原輸入</button></div>
<div class="grid"><div id="sliders"></div>
<div id="result" aria-live="polite" aria-atomic="true"><p id="formula"></p><p id="binding"></p><p id="shift"></p></div></div>
<p class="note" id="assumptions"></p>
</article>
<div class="row" id="walk"><h2>比較傳導路徑</h2><small>以原始輸入生成，每條假說都待驗證</small></div>
<section id="paths" class="grid" aria-label="條件式研究問題"></section>
</main>
<footer>離線重播既有模型回答。切換案例與試算均不會連網或重新生成。歷史摘要按當時資料截點展示，未驗證後續結果。</footer>
<script type="application/json" id="data">@@DATA@@</script>
<script>
const cases=JSON.parse(document.getElementById('data').textContent);
const get=id=>document.getElementById(id);
function add(parent,tag,text,cls){
  const node=document.createElement(tag);
  if(text!==undefined)node.textContent=text;
  if(cls)node.className=cls;
  parent.append(node);
  return node;
}
function lab(capacity){
  const {stages,assumption}=capacity;
  get('assumptions').textContent=assumption+' 滑桿僅影響試算。';
  get('sliders').replaceChildren();
  const controls=stages.map(({name,value})=>{
    const label=add(get('sliders'),'label',name);
    const input=add(label,'input');
    Object.assign(input,{type:'range',min:0,max:200,step:1,value});
    input.setAttribute('aria-label',name+'（件）');
    input.oninput=update;
    return {name,label,input,value,output:add(label,'output')};
  });
  function update(){
    const values=controls.map(c=>Number(c.input.value));
    const limit=Math.min(...values);
    const ranked=[...values].sort((a,b)=>a-b);
    controls.forEach((c,i)=>{
      c.label.classList.toggle('active',values[i]===limit);
      c.output.textContent=values[i];
    });
    const names=n=>controls.filter((_,i)=>values[i]===n).map(c=>c.name).join('、');
    get('formula').textContent='min('+values.join(', ')+') = '+limit+' 件　缺口 '+(values[0]-limit)+' 件';
    const tie=ranked[1]===limit;
    get('binding').textContent=(tie?'共同限制為':'目前限制為')+names(limit)+'。';
    const next=ranked.find(n=>n>limit);
    const joint=tie?'單獨提高一項，上限增加 0 件。':'';
    get('shift').textContent=joint+(next===undefined?'三項都提高，上限才會增加。':
        (tie?'同步提高':'只提高')+names(limit)+'，最多可多交 '+(next-limit)+' 件。超過 '+next+' 件後改由'+names(next)+'限制。');
  }
  get('reset').onclick=()=>{controls.forEach(c=>c.input.value=c.value);update()};
  update();
}
function show(key){
  const record=cases[key];
  document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-pressed',b.value===key));
  get('stamp').textContent=(record.synthetic?'虛構情境':'歷史事件摘要')+'　／　資料截點 '+record.date;
  get('source').textContent=record.source;
  get('count').textContent='外部搜尋 '+record.search.calls+' 次';
  get('reason').textContent=record.search.reason;
  for(const id of ['signals','gaps','paths'])get(id).replaceChildren();
  for(const s of record.signals){
    const li=add(get('signals'),'li');
    add(li,'span',s.label,'tag');
    li.append(s.signal);
  }
  if(!record.signals.length)add(get('signals'),'li','未辨識到明確的供應鏈訊號。');
  for(const gap of record.gaps)add(get('gaps'),'li',gap);
  if(!record.gaps.length)add(get('gaps'),'li','目前僅有輸入敘述。各路徑需要的驗證資料列於下方。');
  get('lab').hidden=key!=='flow';
  if(key==='flow')lab(record.capacity[0]);
  for(const p of record.paths){
    const card=add(get('paths'),'article',undefined,'path');
    const head=add(card,'div',undefined,'row');
    add(head,'span',p.kind_label,'tag');
    add(head,'small',p.status_label);
    add(card,'h3',p.question);
    const fields=(parent,items)=>{
      const list=add(parent,'dl');
      for(const [title,value] of items){add(list,'dt',title);add(list,'dd',value)}
    };
    fields(card,[['其他解釋',p.rival],['如何區分',p.check]]);
    const more=add(card,'details');
    add(more,'summary','查看傳導假設、觀察期與推翻條件');
    fields(more,[['原文線索',p.signal],['事件主體',p.actor],['影響對象',p.affected],
      ['產品',p.product],['傳導假設',p.mechanism],['觀察期',p.when],['何時改判',p.flip]]);
  }
  if(!record.paths.length)add(get('paths'),'p','沒有通過檢核的傳導路徑。');
}
for(const [key,c] of Object.entries(cases)){
  const b=add(document.querySelector('nav'),'button',c.title);
  b.value=key;
  b.onclick=()=>show(key);
}
show('flow');
</script>
</body>
</html>
"""


if __name__ == "__main__":
    PAGE.write_text(render(), encoding="utf-8")
