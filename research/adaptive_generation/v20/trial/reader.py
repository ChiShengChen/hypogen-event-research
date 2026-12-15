"""Offline anonymous event comparisons and private reader choices, isolated from judge votes."""

from .design import CASES, HERE, compact, read, sample
from .panels import assignment, run, GROUP_ARMS

PAGE = HERE / "Hypogen_V20_Blind.html"
NAMES = (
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
    "燈具驗收",
    "生鮮冷鏈",
    "馬達分單",
    "貨箱雙掃",
)


def render():
    data = run()
    results = read(HERE / "results.json")
    events = []
    for k, title in zip(CASES, NAMES, strict=True):
        item = sample(k)
        e = dict(id=k, title=title, text=item.text, date=item.as_of.date().isoformat())
        for kind in GROUP_ARMS:
            e[kind] = {
                l: dict(arm=a, cards=data[k][a][kind], score=results[kind]["per_event"][k][a])
                for l, a in assignment(kind, 2)[k].items()
            }
        events.append(e)
    totals = {
        kind: {split: results[kind]["slices"][split]["scores"] for split in ("development", "fresh")}
        for kind in GROUP_ARMS
    }
    payload = compact(dict(events=events, totals=totals)).replace("<", r"\u003c")
    return TEMPLATE.replace("@@SOURCE@@", payload)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Hypogen 20 · 逐案盲評</title>
<style>
:root{--ink:#142f35;--jade:#006957;--mute:#4c6970;--edge:#cddcd9;--paper:#f4f6f3;--sun:#e2f3a4}
*{box-sizing:border-box}
body{font:16px/1.6 system-ui,"PingFang TC",sans-serif;margin:0;color:var(--ink);background:var(--paper);overflow-wrap:anywhere}
main{max-width:1360px;width:94%;margin:auto;padding:22px 0 56px}
.flex,header{display:flex;align-items:center;gap:10px;flex-wrap:wrap}header{justify-content:space-between;margin-bottom:22px}
header b{font-size:21px;letter-spacing:-.5px}.tag{font:700 13px ui-monospace,monospace;background:var(--sun);padding:5px 8px;border-radius:5px}
button,select{font:inherit;font-size:15px;line-height:1.4;padding:9px 14px;cursor:pointer;border-radius:9px;border:1px solid #b4cbc5;background:white;color:var(--ink);max-width:100%}
button:hover:not(:disabled),[aria-pressed=true],button.dark{background:var(--ink);color:white}
select#picker{height:42px;min-height:42px;font-family:Arial,sans-serif;line-height:20px;padding:0 10px}
button:disabled{opacity:.5;cursor:default}
:focus-visible{outline:3px solid #e79347;outline-offset:3px}
.hero{background:#113a40;color:white;display:grid;grid-template-columns:1fr 2fr;gap:26px;border-radius:18px;padding:clamp(18px,3vw,36px);align-items:center}
h1,h2,h3,p{margin:0}h1{font-size:clamp(24px,3.3vw,43px);letter-spacing:-.8px;line-height:1.36;margin:5px 0 8px}
.hero small{font-size:14px;color:var(--sun);font-weight:650}.hero p{font-size:clamp(16px,1.45vw,19px);line-height:1.8}
#date{color:#b6d3d6;font-size:14px}.bar{justify-content:space-between;margin:19px 0 9px}
#hint,small,footer{font-size:14px;color:var(--mute)}#hint{margin-bottom:17px}
.grid{display:grid;gap:14px;grid-template-columns:repeat(2,minmax(0,1fr))}
article{background:white;border:1px solid var(--edge);border-radius:14px;padding:18px 20px}
article.chosen{border-color:var(--jade);box-shadow:0 0 0 2px var(--jade)}
article h2{font-size:18px;display:flex;align-items:center;gap:9px;flex-wrap:wrap}
h2 span{font:700 16px ui-monospace,monospace;border-radius:7px;padding:6px 10px;background:#d6ece6;color:#034d42}
h2 small{font-weight:500;margin-left:auto}
section{border-top:1px solid #e4ece9;padding:14px 0 8px;margin-top:12px}
h3{font-size:17px;line-height:1.6}section p{font-size:15px;line-height:1.65;margin-top:8px}strong{color:var(--jade);margin-right:8px}
details{margin-top:8px}summary{color:var(--jade);font-size:14px;font-weight:650;cursor:pointer}
aside{background:#fff;border-radius:14px;border:1px solid var(--edge);padding:16px 22px;margin-bottom:20px}
#figures{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:15px}th,td{text-align:right;padding:7px 2px;border-bottom:1px solid var(--edge)}th:first-child,td:first-child{text-align:left}caption{text-align:left;color:var(--jade);font-weight:700}
footer{padding:18px 0}.end{justify-content:space-between;margin-top:15px}#count{font-size:14px;color:var(--mute)}
@media(max-width:805px){.hero,.grid,#figures{grid-template-columns:1fr}.hero{gap:14px}h1{font-size:28px}button,select{font-size:14px;padding:9px 10px}article,aside{padding:14px}.flex{gap:7px}header{gap:14px}table{font-size:13px}}
</style></head><body><main>
<header><div class="flex"><b>Hypogen</b><span class="tag">20 / BLIND</span><span id="count"></span></div>
<div class="flex"><button id="desk">四組研究問題</button><button id="path">兩組產業路徑</button><button id="toggle" aria-expanded="false">評測總表</button></div></header>
<aside hidden id="stats"><div id="figures"></div><footer id="statsNote"></footer></aside>
<div class="hero"><div><small id="meta"></small><h1 id="title"></h1><div id="date"></div></div><p id="text"></p></div>
<div class="flex bar"><div class="flex"><button id="prev" aria-label="上一案">←</button><select id="picker" aria-label="選擇案例"></select><button id="next" aria-label="下一案">→</button></div>
<div class="flex"><b>我的首選</b><div id="picks" class="flex"></div><button class="dark" id="show">揭曉本案</button></div></div>
<p id="hint"></p><div id="cards" class="grid"></div>
<div class="flex end"><button id="save">匯出我的選擇</button><button class="dark" id="go">下一案 →</button></div>
<footer>評審只看當時的摘要和問題。所有公司關係與事件推論仍待查證。你的選擇只存在本頁記憶體，重新整理前可匯出，選擇不會加入既有分數。</footer>
</main><script>
const {events,totals}=@@SOURCE@@;
const names={v18:"V18",v19:"V19",industry:"V19＋產業探索",v20:"V20"};
const $=id=>document.getElementById(id);
function node(tag,text=""){const n=document.createElement(tag);n.textContent=text;return n}
let index=0,kind="desk";const chosen={},revealed=new Set();
function detail(root,label,value){
 const p=node("p");p.append(node("strong",label),document.createTextNode(value));root.append(p)
}
function card(row,i){
 const s=node("section");
 if(!row){s.append(node("small",(i+1)+"　這個位置沒有問題，計零分。"));return s}
 const r=kind==="path";
 s.append(node("h3",(i+1)+"　"+row[r?0:2]));
 if(r)detail(s,"查核",row[3]);else detail(s,"公開查核",row[4].join(" · "));
 const box=node("details");box.append(node("summary",r?"傳導、替代解釋與翻轉條件":"基準、反問與改判條件"));
 if(r){
   detail(box,"經濟傳導或交叉核對",row[1]);detail(box,"競爭解釋",row[2]);detail(box,"期間",row[4]);detail(box,"翻轉",row[5])
 }else{
   detail(box,"立場",row[0]);detail(box,"無事件基準",row[1]);detail(box,"反問",row[3]);detail(box,"解釋一",row[5].join(" · "));detail(box,"解釋二",row[6].join(" · "));detail(box,"損益翻轉",row[7])
 }
 s.append(box);return s
}
function stats(){
 $("figures").replaceChildren();
 for(const [slice,rows] of Object.entries(totals[kind])){
   const t=node("table");t.append(node("caption",slice==="fresh"?"新合成壓力測試 · 4 案":"開發比較 · 12 案"));
   const header=node("tr");
   for(const h of ["版本","展示","洞察 /2","品質 /8"])header.append(node("th",h));t.append(header);
   for(const [a,s] of Object.entries(rows)){const tr=node("tr");for(const v of [names[a],s.shown+"/"+(slice==="fresh"?8:24),s.industry.toFixed(3),s.total.toFixed(3)])tr.append(node("td",v));t.append(tr)}
   $("figures").append(t)
 }
 $("statsNote").textContent=(kind==="desk"?"四位模型評審評正式題與遞補線索。":"兩位模型評審另評各自最前兩條產業路徑。")+"缺題計零分。洞察分開列，未加進品質。兩種評測不能相加。"
}
function draw(){
 const e=events[index],id=kind+"-"+e.id,reveal=revealed.has(id),rows=e[kind];
 $("count").textContent=Object.keys(chosen).length+" / 32 已選";
 for(const k of ["desk","path"])$(k).setAttribute("aria-pressed",String(kind===k));
 $("meta").textContent=(index+1)+" / 16　"+(index<8?"歷史摘要":index<12?"產業對照":"新合成壓力測試")+"　"+e.id;
 $("title").textContent=e.title;$("text").textContent=e.text;$("date").textContent="資料截止　"+e.date;
 $("prev").disabled=index===0;$("next").disabled=index===events.length-1;$("picker").selectedIndex=index;
 $("go").textContent=index===15?"回到第一案":"下一案 →";
 $("show").textContent=reveal?"已揭曉":"揭曉本案";$("show").disabled=reveal;
 $("hint").textContent=kind==="desk"?"每組最多兩題，先列正式題，再由待查線索補位。哪一組最能改變你的判斷？":"每組只看前兩條產業路徑。哪一組能追出真正的瓶頸、替代關係或獲利來源？";
 $("picks").replaceChildren();$("cards").replaceChildren();
 for(const label of [...Object.keys(rows),"平手"]){
  const b=node("button",label);b.disabled=reveal;b.setAttribute("aria-pressed",String(chosen[id]===label));
  b.onclick=()=>{chosen[id]=label;draw()};$("picks").append(b)
 }
 for(const [l,entry] of Object.entries(rows)){
   const a=node("article"),h=node("h2"),s=entry.score;a.classList.toggle("chosen",chosen[id]===l);
   h.append(node("span",l),document.createTextNode(reveal?names[entry.arm]:(kind==="desk"?"研究問題":"產業路徑")));
   if(reveal)h.append(node("small","洞察 "+s.industry.toFixed(2)+" · 品質 "+s.total.toFixed(2)));
   a.append(h);
   if(reveal)a.append(node("small",kind==="desk"?"入選 "+s.selected+" · 待查 "+s.leads:"可用路徑 "+s.available+" · 展示 "+s.shown));
   for(let i=0;i<2;i++)a.append(card(entry.cards[i],i));$("cards").append(a)
 }
 stats()
}
function move(i){index=i;draw();window.scrollTo(0,0)}
events.forEach((e,i)=>$("picker").append(node("option",(i+1)+" · "+e.title)));
$("picker").onchange=e=>move(e.target.selectedIndex);$("go").onclick=()=>move((index+1)%16);
$("prev").onclick=()=>move(index-1);$("next").onclick=()=>move(index+1);
$("show").onclick=()=>{revealed.add(kind+"-"+events[index].id);draw()};
for(const k of ["desk","path"])$(k).onclick=()=>{kind=k;draw()};
$("toggle").onclick=()=>{$("stats").hidden=!$("stats").hidden;$("toggle").setAttribute("aria-expanded",String(!$("stats").hidden))};
$("save").onclick=()=>{
 const entries=["desk","path"].flatMap(k=>events.map(e=>{const id=k+"-"+e.id,l=chosen[id]??null;return {kind:k,case:e.id,pick:l,arm:e[k][l]?.arm??null,revealed:revealed.has(id)}}));
 const a=node("a");a.download="Hypogen_V20_votes.json";a.href=URL.createObjectURL(new Blob([JSON.stringify(entries,null,2)],{type:"application/json"}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
};
draw();
</script></body></html>
"""

if __name__ == "__main__":
    PAGE.write_text(render(), encoding="utf-8")
