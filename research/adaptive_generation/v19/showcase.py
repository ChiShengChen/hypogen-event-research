"""Build the self-contained eight-case reader from the frozen product replay."""

import json

from .design import CASES, HERE, event_for, sample
from .panels import run

PAGE = HERE / "Hypogen_V19.html"


def render():
    reports = run()
    events = {}
    for key in CASES:
        original = sample(key)
        events[key] = {
            "name": event_for(key).research_target,
            "text": original.text,
            "date": original.as_of.date().isoformat(),
            **reports[key],
        }
    data = json.dumps(events, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return TEMPLATE.replace("@@DATA@@", data)


TEMPLATE = r"""<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Hypogen V19 ｜ 什麼證據會讓你改判？</title>
<style>
:root{--ink:#122e28;--paper:#f4f6f2;--line:#d7e0d9;--muted:#49655b;--teal:#136451;--lime:#ceea85;--light:#e9f3ee;--amber:#90460c}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);font:16px/1.65 system-ui,"PingFang TC","Noto Sans CJK TC",sans-serif;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
[hidden]{display:none!important}
body,button,select,input{accent-color:var(--teal)}
h1,h2,h3,p,dl,dd{margin:0}h1{font-size:clamp(1.6rem,3.3vw,2.35rem);line-height:1.35;letter-spacing:-.04em}h2{font-size:1.26rem}h3{font-size:1.05rem}
button,input,summary,select{cursor:pointer;color:inherit;font:inherit}
button,select{border-radius:9px;background:#fff;border:1px solid var(--line);font-weight:650;padding:.5em .9em}
button:hover,select:hover{border-color:var(--teal)}
:focus-visible{outline:3px solid #c18b1a;outline-offset:3px}
button[aria-pressed=true]{background:var(--ink);color:#fff;border-color:var(--ink)}
main,header,footer{width:min(1160px,93%);margin:auto}
header,.row,nav,.tabs,.brand{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
header,.row{justify-content:space-between}
header{padding:19px 0}.brand{font-size:1.27rem;letter-spacing:-.05em;font-weight:750}
.brand:before{content:"H";display:grid;place-items:center;width:34px;height:34px;border-radius:10px;background:var(--lime)}
.brand span{font-weight:500;font-size:.95rem;letter-spacing:0}
nav{gap:4px}nav button{border-radius:9px;font-size:.92rem;background:transparent;border:1px solid transparent}
.hero{color:#fff;background:#103d34;display:grid;grid-template-columns:1fr 1.25fr;align-items:center;gap:30px;padding:clamp(20px,3vw,36px);border-radius:17px}
.hero p{font-size:.97rem;color:#e3f0e6}.hero small{color:var(--lime);display:block;font-weight:700;margin-bottom:7px}
small,.muted,footer{color:var(--muted);font-size:.88rem}
#source{padding-left:26px;border-left:1px solid #ffffff4a}
.filter{margin:19px 0 14px;gap:10px}.filter label{font-weight:650}
.picker{position:relative;display:inline-block;background:white;border:1px solid var(--line);border-radius:9px;padding:8px 34px 8px 14px;min-width:186px;max-width:100%;font-weight:650}
.picker:focus-within{outline:3px solid #c18b1a;outline-offset:3px}
.picker:after{content:"▾";position:absolute;right:13px;pointer-events:none}
.picker select{inset:0;opacity:0;position:absolute;width:100%;height:100%}
.columns{display:grid;grid-template-columns:1fr 1fr;align-items:start;gap:17px}
article,.panel{scroll-margin-top:12px;min-width:0;background:white;border:1px solid var(--line);border-radius:14px;padding:clamp(15px,1.75vw,24px)}
.jump{display:none;color:var(--teal);font-weight:650;font-size:.9rem}article h2 span,.tag{display:inline-block;font-size:.8rem;vertical-align:middle;color:var(--teal);background:var(--light);padding:3px 7px;border-radius:6px;font-weight:650}
article h2 span{margin-left:.6em}
#v19{border-top:4px solid var(--teal)}#v18{border-top:4px solid #91a59d}
details{border-top:1px solid var(--line);margin-top:14px;padding-top:12px}
summary{cursor:pointer;font-weight:650;color:var(--teal)}
summary:hover{text-decoration:underline;text-underline-offset:.18em}
details p{margin-top:7px}
.cards{margin:15px 0;display:grid;gap:8px}
.cards button{padding:12px 14px;text-align:left;line-height:1.55;width:100%;background:var(--paper)}
.cards small{display:block;font-size:.8rem;margin-bottom:4px}
.cards button[aria-pressed=true]{background:#e8f3ee;color:var(--ink);border:1.5px solid var(--teal);box-shadow:inset 4px 0 var(--teal)}
.cards button[aria-pressed=true] small{color:var(--teal)}
dl{margin-top:10px;display:grid;gap:8px 13px;grid-template-columns:5em 1fr;font-size:.94rem}
dt{color:var(--muted);font-weight:650}
.caution{padding:12px 15px;background:#fff5e7;border-left:3px solid #dc9136;border-radius:0 8px 8px 0;font-size:.94rem;margin:13px 0}
.caution b{color:var(--amber)}
.paths{margin-top:16px;padding:15px;background:#f2f6f3;border-radius:10px}
.options{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin:8px 0 12px}
.options button{font-size:.9rem;font-weight:550;padding:8px;text-align:left}
.verdict p{font-size:.96rem;margin-top:4px}.verdict b{color:var(--teal)}
.verdict[data-kind=rival] b,.verdict[data-kind=neither] b{color:var(--amber)}
.paths small{display:block;margin-top:8px}
.excluded{font-size:.94rem}.excluded h3{font-size:.99rem;margin-top:13px}
footer{padding:19px 0 32px}
.lab{margin-top:16px}.panel p{margin-top:9px}
#formula{display:block;font-size:1.26rem;padding:12px;background:var(--paper);border-radius:8px;text-align:center}
#u{width:100%;margin:13px 0 0;min-height:24px}
#uval{font-size:1.6rem;font-weight:650}
#profit{font-size:3rem;font-weight:750;letter-spacing:-.04em;line-height:1.4}
#profit[data-sign=neg]{color:var(--amber)}#profit[data-sign=pos]{color:var(--teal)}
#bar{height:22px;background:#f2f4f0;position:relative;border-radius:5px;margin-top:8px}
#bar:after{content:'';position:absolute;inset:0 auto 0 75%;border-left:2px solid var(--ink)}
#bar i{position:absolute;top:3px;bottom:3px;border-radius:4px;background:var(--teal)}
#bar i[data-sign=neg]{background:#df984b}
.lab .tabs button{font-size:.89rem}
.lab .tabs{margin:13px 0 8px}
@media(max-width:840px){.jump{display:inline-block}.hero,.columns{grid-template-columns:1fr;gap:14px}#source{padding:13px 0 0;border:0;border-top:1px solid #ffffff4a}}
@media(max-width:530px){header{padding:13px 0;gap:11px}nav button{font-size:.85rem;padding:7px 12px}.hero{padding:17px}.hero p{font-size:.92rem}.row{gap:4px}.filter label{font-size:.9rem}
.picker{min-width:0;flex:1}.cards button{font-size:.95rem}
dl{grid-template-columns:4em 1fr;gap:7px}.options{grid-template-columns:1fr}.paths{padding:11px}}
</style>
</head>
<body>
<header>
  <div class="brand">Hypogen <span>V19</span></div>
  <nav aria-label="示範模式">
    <button aria-controls="archive" aria-pressed="true">八案回放</button>
    <button aria-controls="experiment" aria-pressed="false">試算反例</button>
  </nav>
</header>
<main>
<section id="archive">
  <div class="hero">
    <div><small>事件研究　／　模型原答重播</small><h1>什麼證據會讓你改判？</h1></div>
    <div id="source"><small id="date"></small><p id="quote"></p></div>
  </div>
  <div class="row filter">
    <div class="row"><label for="case">切換事件</label><span class="picker"><span id="case-name" aria-hidden="true"></span><select id="case"></select></span></div>
    <div id="caption" class="muted"></div>
  </div>
  <div class="columns">
    <article id="v19" aria-label="V19 問題與條件"></article>
    <article id="v18" aria-label="V18 問題與條件"></article>
  </div>
  <p class="muted" style="margin-top:15px">兩版只收到同一段公告摘要與截止時間。每案各展示最多兩道入選問題，排序各自獨立。點選觀察僅作條件推演，沒有代入後續財報。模型列出的解釋可能不完整，條件成立也無法單獨證明因果。</p>
</section>
<section id="experiment" hidden>
  <div class="hero">
    <div><small>合成反例　／　與八案評分分開</small><h1>同樣的收入，調價有利嗎？</h1></div>
    <p>全公司會費收入增加 4，其他市場增加 5，因此調價市場的收入少了 1。若維持原價，本來會少更多嗎？改變這個假設，觀察增量利益如何翻轉。數字使用相同的假設金額單位。</p>
  </div>
  <div class="columns lab">
    <section class="panel">
      <h2>如果沒有調價</h2>
      <p class="muted">只有自然趨勢 U 可以調整。固定調價成本為 2，其他成本不變。</p>
      <div class="row" style="margin-top:19px"><label for="u">原價下目標市場的收入變化 U</label><output id="uval" for="u"></output></div>
      <input id="u" type="range" min="-6" max="6" value="0" step="1">
      <div class="row muted"><span>−6　減少</span><span>0　持平</span><span>增加　+6</span></div>
      <div class="tabs" id="presets">
        <button data-u="-4">原本少 4</button><button data-u="-3">損益持平</button><button data-u="0">原本不變</button>
      </div>
    </section>
    <section class="panel">
      <h2>相對於原價的增量利益</h2>
      <div class="row" aria-live="polite"><output id="profit" for="u"></output><b id="conclusion"></b></div>
      <div id="bar" aria-hidden="true"><i></i></div>
      <div class="muted" style="position:relative;margin-bottom:12px">−9<span style="position:absolute;left:75%">0</span><span style="float:right">+3</span></div>
      <code id="formula"></code>
      <p>增量利益 = 全公司收入變化 − 其他市場收入變化 − 自然趨勢 − 調價成本。</p>
      <p class="caution"><b>關鍵缺口　</b>只有 U 小於 −3，調價的增量利益才為正。如果缺少原價下的可比趨勢，兩個收入數字都知道仍不足以判斷方向。</p>
    </section>
  </div>
</section>
</main>
<footer>Hypogen ｜ 離線研究示範　·　原文與假設均待查核　·　無投資建議</footer>
<script type="application/json" id="events">@@DATA@@</script>
<script>
"use strict";
const $=id=>document.getElementById(id);
const data=JSON.parse($("events").textContent);
function el(tag,text,cls) {
  const node=document.createElement(tag);
  if (text!=null) node.textContent=text;
  if (cls) node.className=cls;
  return node;
}
function disclosure(label,open=false) {
  const d=el("details");d.open=open;d.append(el("summary",label));return d;
}
function fields(items) {
  const dl=el("dl");
  for (const [name,value] of items) if (value) dl.append(el("dt",name),el("dd",value));
  return dl;
}
function choice(items,label,show) {
  const wrapper=el("div");wrapper.setAttribute("role","group");wrapper.setAttribute("aria-label",label);
  for (const [i,text] of items.entries()) {
    const btn=el("button");
    btn.append(text);
    btn.onclick=()=>{
      for (const b of wrapper.children) b.setAttribute("aria-pressed",String(b===btn));
      show(i);
    };
    wrapper.append(btn);
  }
  wrapper.firstChild.click();return wrapper;
}
function conditions(q) {
  const audit=q.audit;
  const list=audit ? audit.cells : [
    {observation:q.expected,decision:"mechanism",update:q.update},
    {observation:q.alternative,decision:"rival",update:q.alternative_update}
  ];
  const panel=el("div",null,"paths");
  const verdict=el("div",null,"verdict");
  verdict.setAttribute("aria-live","polite");
  const labels={mechanism:"符合主解釋",rival:"符合競爭解釋",both:"兩種解釋皆可能",neither:"兩種解釋都不符"};
  const options=choice(list.map(c=>(c.code?c.code+"　":"")+c.observation),"假設取得的觀察結果",i=>{
    const c=list[i];verdict.dataset.kind=c.decision;
    verdict.replaceChildren(el("b",labels[c.decision]),el("p",c.update));
  });
  options.className="options";
  panel.append(el("b","選一種觀察，查看改判條件"),options,verdict);
  if (audit) panel.append(el("small","僅在下列假設下成立。缺資料時暫不改判。"));
  else panel.append(el("small","沿用 V18 的預期與更新，未檢查兩種解釋是否重疊。"));
  return panel;
}
function question(q) {
  const box=el("div");
  const audit=q.audit, c=audit?.control;
  const routes={single:"查主要指標",control:"優先查對照指標",paired:"兩項須合併判讀"};
  if (audit) {
    box.append(el("span",routes[audit.route],"tag"));
    if (audit.primary_overlap.length) {
      const p=el("p",null,"caution");
      p.append(el("b","先看反例　"),"只看到主指標 "+audit.primary_overlap.map(x=>x==="A"?q.expected:q.alternative).join(" 或 ")+"，兩個解釋都還成立。再看對照指標，檢查結論是否改變。");
      box.append(p);
    }
  }
  box.append(fields([["主解釋",q.mechanism],["競爭解釋",q.rival],["主指標",q.metric],["對照指標",c?.metric]]));
  box.append(conditions(q));
  if (audit) box.append(fields([["成立假設",audit.assumption],["混淆因素",audit.confounder],["還需查核",audit.needed]]));
  const d=disclosure("反問、損益條件與查核來源");
  d.append(fields([["反問",q.counter_question],["比較基準",q.baseline],["損益翻轉",q.profit_flip],
    ["主查核", [q.scope,q.period,q.source].join(" · ")],["對照查核",c&&[c.scope,c.period,c.source].join(" · ")],
    ["選題理由",q.rationale]]));
  box.append(d);return box;
}
function draw(id,auto) {
  const root=$(id), items=auto.selected || [], pending=auto.pending||[], rejected=auto.rejected||[];
  const title=el("h2",id.toUpperCase());
  title.append(el("span",id==="v19"?"檢查競爭解釋":"原版提問"));
  const heading=el("div",null,"row");
  heading.append(title,el("small","入選 "+items.length+" 題　待補 "+pending.length+" 題"));
  const link=el("a",id==="v19"?"對照 V18 ↓":"回到 V19 ↑","jump");
  link.href=id==="v19"?"#v18":"#v19";
  root.replaceChildren(heading,link);
  if (items.length) {
    const current=el("div");
    const cards=choice(items.map(q=>{
      const heading=el("span");
      heading.append(el("small","第 "+q.rank+" 順位"+(items.filter(i=>i.rank===q.rank).length>1?"（並列）":"")+"　·　"+q.stance),document.createTextNode(q.question));
      return heading;
    }),"入選問題",i=>current.replaceChildren(question(items[i])));
    cards.className="cards";
    root.append(cards,current);
  } else root.append(el("p","沒有入選問題。請查看資料缺口。","caution"));
  if (pending.length) {
    const d=disclosure("仍需補資料 ｜ "+pending.length+" 題",pending.some(p=>p.lead)||!items.length);
    d.className="excluded";
    for (const row of pending) {
      const q=row.lead;
      d.append(el("h3",row.question));
      if(q) d.append(el("p","探索線索 · 尚不能據此改判"),fields([["比較基準",q.baseline],["反問",q.counter_question],["可能解釋",q.mechanism],["另一種可能",q.rival],["待核指標",[q.scope,q.metric,q.period].join(" · ")],["擬查來源",q.source],["損益翻轉",q.profit_flip]]));
      d.append(fields([["暫緩原因",row.reason],["混淆因素",row.confounder],["還需查核",row.needed]]));
    }
    root.append(d);
  }
  if (rejected.length) {
    const d=disclosure("其他未入選原因 ｜ "+rejected.length+" 題",!items.length&&!pending.length);
    d.className="excluded";
    for (const row of rejected) d.append(el("h3",row.question),el("p",row.reason));
    root.append(d);
  }
  if (auto.summary||auto.gaps?.length) {
    const d=disclosure("模型摘要與資料缺口",!items.length&&!pending.length&&!rejected.length);
    if (auto.summary) d.append(el("p",auto.summary));
    for(const g of auto.gaps||[]) d.append(el("p",g,"muted"));
    root.append(d);
  }
}
function display() {
  const id=$("case").value, r=data[id];
  $("case-name").textContent=id+"　"+r.name;
  $("date").textContent=r.name+"　／　"+r.date+" 截止";
  $("quote").textContent=r.text;
  $("caption").textContent="點選問題或觀察結果，對照兩版如何改判。";
  for (const arm of ["v19","v18"]) draw(arm,r[arm]);
}
for (const [k,r] of Object.entries(data)) $("case").add(new Option(k+"　"+r.name,k));
$("case").value="D11";
$("case").onchange=display;
display();
const signed=v=>v<0?"−"+Math.abs(v):v>0?"+"+v:"0";
function calculate(){
  const u=Number($("u").value), p=4-5-u-2, sign=p<0?"neg":p>0?"pos":"flat";
  $("uval").textContent=signed(u);$("profit").textContent=signed(p);$("profit").dataset.sign=sign;
  $("conclusion").textContent=p>0?"調價帶來增益":p<0?"調價降低利益":"剛好持平";
  $("formula").textContent="4 − 5 − ("+signed(u)+") − 2 = "+signed(p);
  const bar=$("bar").firstElementChild;
  bar.dataset.sign=sign;bar.style.left=(75+Math.min(0,p)*100/12)+"%";bar.style.width=Math.abs(p)*100/12+"%";
  for(const btn of $("presets").children) btn.setAttribute("aria-pressed",String(Number(btn.dataset.u)===u));
}
$("u").oninput=calculate;
for (const btn of $("presets").children) btn.onclick=()=>{$("u").value=btn.dataset.u;calculate();};
calculate();
for(const btn of document.querySelectorAll("nav button")) btn.onclick=()=>{
  for(const tab of document.querySelectorAll("nav button")){
    const selected=tab===btn;
    tab.setAttribute("aria-pressed",String(selected));$(tab.getAttribute("aria-controls")).hidden=!selected;
  }
};
</script></body></html>
"""


if __name__ == "__main__":
    PAGE.write_text(render(), encoding="utf-8")
