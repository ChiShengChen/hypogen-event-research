"""Build an offline three-column reader. Human picks are never added to the benchmark."""

from .design import CASES, HERE, compact, read, sample
from .panels import assignment, display, run

PAGE = HERE / "Hypogen_V20_Selection.html"
TITLES = (
    "Spotify",
    "Duolingo",
    "Deere",
    "FedEx",
    "Adobe",
    "Roku",
    "Toyota",
    "Best Buy",
    "自研晶片",
    "車用連接器",
    "共用 GPU 平台",
    "ASML",
)


def render():
    records = run()
    stats = read(HERE / "revised.json")
    mask = assignment(2)
    data = []
    for case, name in zip(CASES, TITLES, strict=True):
        obj = sample(case)
        data.append(
            dict(
                id=case,
                name=name,
                date=str(obj.as_of.date()),
                text=obj.text,
                cards={
                    slot: dict(
                        method=arm,
                        questions=display(records[case][arm], desk=True),
                        stats=stats["per_event"][case][arm],
                        reasons={
                            p["question"]: p["priority"]["reason"]
                            for p in records[case][arm]["pending"]
                            if "priority" in p
                        },
                        notice=records[case][arm].get("selection", {}).get("notice", ""),
                    )
                    for slot, arm in mask[case].items()
                },
            )
        )
    raw = compact(dict(events=data, results=stats["slices"]["all"]["scores"]))
    return TEMPLATE.replace("@DATA@", raw.replace("<", r"\u003c"))


TEMPLATE = r"""<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Hypogen ｜ V20 選題比較</title>
<style>
*{box-sizing:border-box}
:root{--paper:#f4f5ef;--ink:#16362f;--soft:#526b61;--line:#d6dfd5;--lime:#d2f496;--teal:#116950}
body{margin:0;color:var(--ink);background:var(--paper);font:16px/1.65 system-ui,"PingFang TC",sans-serif;overflow-wrap:anywhere}
main{max-width:1330px;width:94%;margin:auto;padding-bottom:4rem}
header,.bar,.row,.choice{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}
header{padding:20px 0}.mark{display:flex;gap:10px;align-items:center;font-weight:800;font-size:19px}
.mark b{background:var(--lime);padding:3px 11px;border-radius:8px}
button,select{border-radius:9px;border:1px solid #b8cbbd;background:#fff;color:inherit;cursor:pointer;font:inherit;font-weight:600;padding:8px 14px;max-width:100%}
button:disabled{opacity:.45;cursor:default}
button[aria-pressed=true],button:hover:not(:disabled){background:var(--ink);color:white}
select:focus-visible,button:focus-visible,summary:focus-visible{outline:3px solid #c97726;outline-offset:3px}
.hero{padding:clamp(18px,3.5vw,34px);border-radius:18px;background:#103b32;color:white;display:grid;grid-template-columns:1fr 1.55fr;gap:20px;align-items:center}
.hero small{color:var(--lime);font-weight:700;letter-spacing:.04em}
h1,h2,h3,p{margin:0}h1{font-size:clamp(1.5rem,3vw,2.2rem);line-height:1.28;margin:6px 0}
h2{font-size:1.16rem}h3{font-size:1.02rem;font-weight:680}
small,footer,.note{font-size:.89rem;color:var(--soft)}
nav,footer{margin:16px 0}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:12px 0 18px;align-items:start}
article,.panel{background:white;border:1px solid var(--line);border-radius:14px;padding:18px;min-width:0}
article{border-top:4px solid #85a99a}article.picked{border-color:var(--teal);box-shadow:0 0 0 1px var(--teal)}
.letter{display:inline-block;width:32px;text-align:center;line-height:32px;border-radius:50%;font-weight:750;background:var(--lime);color:var(--ink);margin-right:6px}
.unit{border-top:1px solid var(--line);margin-top:16px;padding-top:14px}
.unit p,details p{margin-top:8px}
.unit small{color:var(--teal);font-weight:650}
details{margin:10px 0}
summary{cursor:pointer;color:var(--teal);font-weight:650}
details b{display:block;font-weight:650;font-size:.87rem;color:var(--soft)}
.choice{justify-content:flex-start}.choice button{min-width:62px}
.overview{margin:16px 0;background:#e4efdf;padding:16px;border-radius:12px}
#meta{font-size:.91rem;color:var(--soft)}
[hidden]{display:none!important}
@media(max-width:915px){.cols,.hero{grid-template-columns:1fr}.hero{gap:6px}.panel{padding:13px}.choice{gap:6px}header{gap:6px}button,select{padding:7px 11px}}
</style></head><body><main>
<header><div class="mark"><b>H</b> Hypogen <small>V20 選題比較</small></div><div class="choice"><button id="summary" aria-pressed="false">看整體成績</button><button id="export">匯出我的票</button></div></header>
<div id="overview" class="overview" hidden></div>
<div class="hero"><div><small id="meta1"></small><h1 id="title"></h1><span id="date"></span></div><p id="event"></p></div>
<nav class="row"><div class="choice"><button id="prev">上一案</button><select id="picker" aria-label="選擇事件"></select><button id="next">下一案</button></div><span id="meta" aria-live="polite"></span></nav>
<section class="panel bar"><div><h2>哪一組最值得你花一小時查證？</h2><p class="note">三組使用相同候選，可能重複。每組兩個位置，展開可看反例及損益條件。</p></div><div class="choice" id="picks"></div></section>
<div id="cards" class="cols"></div>
<div class="row"><button id="reveal">揭曉本案</button><button id="go">下一案 →</button></div>
<footer>只有原始事件與當時的截止日期，未上網查核。自研晶片與車用連接器為情境題。這裡展示修正版，分數來自三份獨立模型盲票，總分滿分 8，產業洞察另計 2 分。個人選擇僅保存在本頁記憶體，重新整理前可匯出。揭曉後無法重投該案。</footer>
</main>
<script>
const {events,results}=@DATA@;
const names={v20:"V20 原版",first:"V20 依生成順序補題",economic:"V20 損益選題"};
const $=id=>document.getElementById(id);
const make=(tag,text,cls)=>{const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n};
let index=0;const choices={},seen=new Set();
const tally=s=>"品質 "+s.total.toFixed(2)+" / 8 · 產業洞察 "+s.industry.toFixed(2)+" / 2 · 可查性 "+s.feasibility.toFixed(2)+" / 2";
function draw(){
 const e=events[index],visible=seen.has(e.id);
 $("meta1").textContent="盲評  "+(index+1)+" / "+events.length+"　"+(index<8?"歷史開發題":"產業對照題");
 $("title").textContent=e.name;
 $("date").textContent=["S1","S2"].includes(e.id)?"模擬事件":"截止 "+e.date;
 $("event").textContent=e.text;
 $("meta").textContent="已投 "+Object.keys(choices).length+" / "+events.length+" 案";
 $("picker").selectedIndex=index;$("prev").disabled=index===0;$("next").disabled=index===events.length-1;
 $("go").textContent=index===events.length-1?"回到第一案":"下一案 →";
 $("reveal").disabled=visible;$("reveal").textContent=visible?"本案已揭曉":"揭曉本案";
 $("cards").replaceChildren();$("picks").replaceChildren();
 for(const v of ["A","B","C","平手"]){
   const b=make("button",v);b.setAttribute("aria-pressed",String(choices[e.id]===v));b.disabled=visible;
   b.onclick=()=>{choices[e.id]=v;draw()};$("picks").append(b);
 }
 for(const [letter,g] of Object.entries(e.cards)){
  const a=make("article","",choices[e.id]===letter?"picked":"");
  const head=make("h2","");head.append(make("span",letter,"letter"),visible?names[g.method]:" 研究問題");a.append(head);
  if(visible)a.append(make("small",tally(g.stats)),make("p","通過查核 "+g.stats.selected+" · 待查 "+g.stats.leads,"note"));
  for(let j=0;j<2;j++){
   const q=g.questions[j],u=make("div","","unit");a.append(u);
   if(!q){u.append(make("small","此位置沒有通過篩選的問題"));continue;}
   u.append(make("small",(j+1)+"　"+q[0]),make("h3",q[2]),make("p",q[3],"note"));
   if(visible && g.reasons[q[2]]) u.append(make("small",g.reasons[q[2]]));
   const d=make("details","");d.append(make("summary","基準、觀察與反證"));
   for(const [label,v] of [["比較基準",q[1]],["公開查核",q[4].join(" · ")],["第一種解釋",q[5].join("　")],["另一種解釋",q[6].join("　")],["損益條件",q[7]]]){
     const p=make("p","");p.append(make("b",label),v);d.append(p);
   }u.append(d);
  }
  if(visible && g.notice)a.append(make("p",g.notice,"note"));
  $("cards").append(a);
 }
}
events.forEach((e,i)=>$("picker").add(new Option((i+1)+" · "+e.name,i)));
function move(i){index=i;draw();window.scrollTo(0,0)}
$("prev").onclick=()=>move(index-1);$("next").onclick=()=>move(index+1);$("go").onclick=()=>move((index+1)%events.length);
$("picker").onchange=e=>move(+e.target.value);
$("reveal").onclick=()=>{seen.add(events[index].id);draw();$("cards").scrollIntoView()};
for(const [a,s] of Object.entries(results))$("overview").append(make("p",names[a]+"　"+tally(s)+"　入選 "+s.selected+" · 待查 "+s.leads));
$("summary").onclick=()=>{$("overview").hidden=!$("overview").hidden;$("summary").setAttribute("aria-pressed",String(!$("overview").hidden))};
$("export").onclick=()=>{
 const rows=events.map(e=>({case:e.id,pick:choices[e.id]??null,method:e.cards[choices[e.id]]?.method??null,revealed:seen.has(e.id)}));
 const a=make("a","");a.download="Hypogen_V20_my_votes.json";a.href=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:"application/json"}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};
draw();
</script></body></html>
"""

if __name__ == "__main__":
    PAGE.write_text(render(), encoding="utf-8")
