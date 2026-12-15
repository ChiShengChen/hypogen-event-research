"""Build two interactive offline case studies from archived V18 responses."""

import json
from pathlib import Path

from .examples import replay, sample

PAGE = Path(__file__).with_name("Hypogen_V18.html")


def render():
    records = {}
    for name in ("costco", "asml"):
        event = sample(name)
        records[name] = dict(
            text=event.text, date=event.as_of.date().isoformat(), **replay(name)["auto_questions"]
        )
    encoded = json.dumps(records, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return TEMPLATE.replace("@@DATA@@", encoded)


TEMPLATE = r"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hypogen V18 · 從一則公告開始</title>
<style>
:root{color-scheme:light;--bg:#f3f6f3;--ink:#142b22;--soft:#eaf2ec;--green:#215a42;--line:#d6e1d9;--accent:#cbe975;--muted:#496357}
*{box-sizing:border-box}
body{margin:0;color:var(--ink);background:var(--bg);font:16px/1.7 system-ui,"Noto Sans CJK TC","PingFang TC",sans-serif;overflow-wrap:anywhere;font-variant-numeric:tabular-nums}
h1,h2,h3,p,dl,dd{margin:0}h1{font-size:clamp(1.7rem,2.85vw,2.35rem);letter-spacing:-.035em;line-height:1.35}
h2{font-size:1.32rem;line-height:1.5}h3{font-size:1.04rem}button,summary{font:inherit;color:inherit;cursor:pointer;text-align:left}button{border:1px solid var(--line);background:white;border-radius:10px}button:hover{border-color:var(--green)}
button:focus-visible,summary:focus-visible{outline:3px solid #8ba83a;outline-offset:3px}
button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
header,main,footer{width:min(1170px,92%);margin:auto}
.row,nav{display:flex;gap:10px;flex-wrap:wrap;align-items:center;justify-content:space-between}
header{padding:18px 0}header b{font-size:1.33rem;letter-spacing:-.04em;display:flex;align-items:center;gap:10px}
header b:before{content:'H';display:inline-grid;place-items:center;width:34px;height:34px;background:var(--accent);border-radius:9px}
small,.note{font-size:.86rem;color:var(--muted)}small{font-weight:650}nav{justify-content:flex-start}
nav button{padding:8px 14px;font-size:.94rem;font-weight:650}
.hero{padding:clamp(21px,3.4vw,38px);border-radius:19px;background:var(--ink);color:#fff;display:grid;grid-template-columns:1fr 1.45fr;gap:5%;align-items:center}
.hero small{color:var(--accent)}.hero p{margin-top:10px;color:#def0e5;font-size:.94rem}
#text{white-space:pre-line}
.lead{margin:22px 0 13px}.focus{display:grid;grid-template-columns:minmax(250px,31%) 1fr;gap:18px;align-items:start}
article,section.panel{background:white;border:1px solid var(--line);padding:clamp(17px,2.1vw,28px);border-radius:15px;min-width:0}
#questions{display:grid;gap:10px}#questions button{padding:15px 17px;display:grid;gap:6px;width:100%}
#questions button[aria-pressed=true]{background:var(--green)}
#questions button[aria-pressed=true] small{color:#d9f6a0}
#questions b{font-size:1rem;line-height:1.6}#questions small{font-size:.81rem}
.pill{display:inline-block;background:var(--soft);border-radius:5px;color:var(--green);padding:3px 9px;font-size:.86rem;font-weight:650}
#question{margin:14px 0 9px}#mechanism{color:#304d40}
.flip{margin:17px 0;padding:14px 18px;border-left:4px solid #a8ca56;background:#f3f8e7;border-radius:0 10px 10px 0}
.flip p{margin-top:4px}.alt{font-size:.95rem;color:var(--muted);margin:4px 0 12px}
#paths{margin:10px 0;gap:6px}#paths button{padding:6px 11px;font-size:.9rem}
.split{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}.split.single{grid-template-columns:1fr}
.path{padding:14px 16px;background:#ecf4ef;border-radius:10px;font-size:.94rem}
.path p{margin-top:6px}.path p:last-child{padding-top:8px;border-top:1px solid #cddbd0}
.path:nth-child(2){background:#faf1e9}.path:nth-child(2) small{color:#865127}
details{margin-top:14px;padding-top:12px;border-top:1px solid var(--line)}
summary{color:var(--green);font-weight:650}details p,dl{margin-top:9px;font-size:.94rem}
dt{font-weight:650;color:var(--green)}dl{display:grid;grid-template-columns:5.5em 1fr;gap:8px}
#calcs{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:13px}
#calcs details{margin:0;padding:14px;background:var(--bg);border:1px solid var(--line);border-radius:10px}
#calcs summary{font-size:.9rem}#calcs strong{display:block;color:var(--ink);font-size:1.25rem;margin:5px 0}
.panel{margin-top:18px}footer{padding:20px 0 35px}.panel .note{margin-top:6px}
@media(max-width:850px){.hero,.focus{grid-template-columns:1fr;gap:17px}#questions,#calcs{grid-template-columns:repeat(2,minmax(0,1fr))}#questions button{align-content:start}#questions{gap:7px}}
@media(max-width:560px){header{padding:13px 0}header nav{width:100%;gap:7px}header button{flex:1;padding:8px 5px;text-align:center;font-size:.87rem}
.split,#calcs{grid-template-columns:1fr}#questions button{padding:10px 11px}#questions b{font-size:.92rem}
#questions small{font-size:.77rem}#questions .row{gap:4px}#paths button{font-size:.84rem;padding:7px 9px}.hero{gap:13px}
#article small{font-size:.8rem}dl{grid-template-columns:1fr;gap:5px}dd{margin-bottom:6px}.row{gap:6px}
#calcs strong{margin:1px 0}.lead{margin-top:16px}}
@media(max-width:360px){#questions{grid-template-columns:1fr}}
</style></head>
<body>
<header class="row"><b>Hypogen <small>V18</small></b>
<nav id="company" aria-label="切換案例"><button data-case="costco">Costco 調漲年費</button><button data-case="asml">ASML 季度財報</button></nav>
</header>
<main>
<div class="hero"><div><small>歷史案例　／　離線重播</small><h1>只貼原文，能問出什麼？</h1>
<p>這兩次輸入都沒有附研究問題。選一個案例，看看哪些觀察會改變判斷。</p></div>
<div><small id="date"></small><p id="text"></p></div></div>
<div class="row lead"><h2 id="count"></h2><small id="ties"></small></div>
<div class="focus">
<div><nav id="questions" aria-label="切換研究問題"></nav><p class="note" style="margin-top:11px">排序依查核優先度。分數不代表機率或報酬，並列的問題沒有先後之分。</p></div>
<article id="article" aria-live="polite">
<div class="row"><span class="pill" id="axis"></span><small id="timing"></small></div>
<h2 id="question"></h2><p id="mechanism"></p>
<div class="flip"><h3>何時會改變損益方向？</h3><p id="flip"></p></div>
<h3 id="counter"></h3><p class="alt" id="rival"></p>
<nav id="paths" aria-label="選擇觀察結果"><button data-path="0">並排比較</button><button data-path="1">原解釋</button><button data-path="2">競爭解釋</button></nav>
<div class="split" id="split"><div class="path"><small>若符合原解釋</small><p id="expected"></p><p id="update"></p></div>
<div class="path"><small>若符合競爭解釋</small><p id="alternative"></p><p id="alternative_update"></p></div></div>
<p id="proxy" class="note" style="margin-top:10px"></p>
<details open><summary>從哪裡查證？</summary><dl id="where"></dl></details>
<details id="ranking"><summary>為什麼排在這裡？</summary><p id="rationale"></p></details>
</article></div>
<section class="panel"><div class="row"><h2>財務試算</h2><small>點選數字展開算式與限制</small></div><p class="note">以輸入內容為條件。實際損益仍須查核收入認列、成本與比較基準。</p>
<div id="calcs"></div>
<details><summary>研究摘要與資料缺口</summary><p id="summary"></p><div id="gaps"></div></details>
<details><summary id="dropped"></summary><div id="reject"></div></details>
</section></main>
<footer class="note">這是兩次獨立模型回答經 V18 篩選的離線重播。原始輸入來自歷史公告摘要，未附可驗證引文。畫面中的查核來源為提議路徑，沒有執行即時查詢。缺少揭露時應保留判斷。</footer>
<script type="application/json" id="data">@@DATA@@</script>
<script>
const $=s=>document.getElementById(s),text=(id,v)=>$(id).textContent=v;
const data=JSON.parse($("data").textContent);
const labels={timing:"認列時點",price:"定價",volume:"業務量",mix:"組合",fixed_cost:"固定成本",unit_cost:"單位成本",other:"其他"};
let cur;
function add(parent,tag,content){
  const el=document.createElement(tag);if(content!==undefined)el.textContent=content;parent.append(el);return el
}
function press(area,n){[...$(area).children].forEach((b,i)=>b.setAttribute("aria-pressed",String(n===i)))}
function path(n){
  press("paths",n);$("split").classList.toggle("single",n!==0);
  [...$("split").children].forEach((p,i)=>p.hidden=!!n&&i+1!==n)
}
function select(i){
  const q=cur.selected[i];press("questions",i);path(0);
  text("axis",(labels[q.axis]||q.axis)+"　／　"+q.driver);
  text("timing",q.action==="ask"?"現在可查":"等候新揭露");
  text("question",q.question);text("mechanism",q.mechanism);text("flip",q.profit_flip);
  text("counter",q.counter_question);text("rival",q.rival);
  for(let k of ["expected","alternative","update","alternative_update"])text(k,(k.includes("update")?"改判　":"")+q[k]);
  text("proxy",q.proxy?"這是代理指標，觀察結果無法單獨確認原因。":"兩種結果都要核對原始資料。");
  $("where").replaceChildren();
  for(let [t,v] of [["查核來源",q.source],["比較基準",q.baseline],["指標範圍",q.scope],["觀察期間",q.period],["查核指標",q.metric]]){
    add($("where"),"dt",t);add($("where"),"dd",v)
  }
  text("rationale",q.rationale+"。總分 "+q.score+" 分。");
}
function show(k){
  cur=data[k];press("company",k==="costco"?0:1);
  text("text",cur.text);text("date","輸入摘要　·　研究截至 "+cur.date+"　·　待核實");
  text("count","選擇研究問題　"+cur.selected.length+" 題");
  text("ties",cur.top_tied?"最高順位並列　·　可切換各立場":"依查核優先度排列　·　可切換各立場");
  $("questions").replaceChildren();
  cur.selected.forEach((q,i)=>{
    const b=add($("questions"),"button"),row=add(b,"span");row.className="row";
    const tied=cur.selected.filter(r=>r.rank===q.rank).length>1;
    add(row,"small",(tied?"並列":"")+"第 "+q.rank+" 順位");add(row,"small",q.score+" 分");add(b,"b",q.stance);
    b.onclick=()=>select(i)
  });
  $("calcs").replaceChildren();
  cur.finance.calculations.forEach(c=>{
    const d=add($("calcs"),"details"),s=add(d,"summary",c.label);
    add(s,"strong",c.value);add(d,"p",c.formula);add(d,"p",c.assumption)
  });
  text("summary",cur.summary);$("gaps").replaceChildren();$("reject").replaceChildren();
  [...new Set([...cur.gaps,...cur.finance.gaps,...cur.market])].forEach(g=>add($("gaps"),"p","• "+g));
  text("dropped","未入選的問題　"+cur.rejected.length+" 題");
  cur.rejected.forEach(r=>{add($("reject"),"p",r.question);add($("reject"),"small",r.reason)});
  document.querySelectorAll(".panel details").forEach(d=>d.open=false);
  select(0)
}
document.querySelectorAll("[data-case]").forEach(b=>b.onclick=()=>show(b.dataset.case));
document.querySelectorAll("[data-path]").forEach(b=>b.onclick=()=>path(Number(b.dataset.path)));
show("costco");
</script></body></html>
"""


if __name__ == "__main__":
    PAGE.write_text(render(), encoding="utf-8")
