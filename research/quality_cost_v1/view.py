"""Single-file, offline mobile reader with blinded comparisons and vote export."""
import json
from .design import HERE, events
from .blind import masked

TEMPLATE = r"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hypogen · 航空業盲評</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:980px;background:#f6f5ef;color:#142e32;font:16px/1.65 system-ui;padding:18px}
h1,h2,h3,p{margin:0 0 12px}h1{font-size:27px}h3{font-size:18px}small,.eyebrow{color:#0b6960;font-weight:700;letter-spacing:.08em}
header,nav{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:10px 0}header{justify-content:space-between}
button,select{font:inherit;color:inherit;cursor:pointer;padding:7px 12px;border:1px solid #a0b2a9;border-radius:8px;background:white}
button.active,#reveal{color:white;background:#005e57}section,details{background:white;border:1px solid #d6ddd7;border-radius:12px;padding:15px;margin-bottom:12px}
details{background:#eef3ee}summary{cursor:pointer;font-weight:600}article{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,388px),1fr));gap:12px}
b{color:#005e57}a{color:#005e57;overflow-wrap:anywhere}label{display:inline-block;margin:6px 12px 4px 0}
#result{background:#113d40;color:white;padding:14px;border-radius:10px;margin:10px 0}#result:empty{display:none}
</style>
<header><span class="eyebrow">HYPOGEN　/　QUALITY–COST 01</span><button onclick="download()">匯出評分</button></header>
<h1>第二季的營收成長，能留下多少利潤？</h1>
<p>每案先看同一份公告，再逐組評分。草稿與正式結果混排，揭曉後可看各組來源與完整生成用量。完全相同的假說只顯示一次。切換案例保留本頁評分，重新整理前請先匯出。</p>
<nav><select id="cases" aria-label="事件"></select><button id="reveal" onclick="show=!show;draw()">揭曉本案</button></nav>
<p id="event"></p><details><summary>十段財報依據</summary><div id="source"></div></details>
<nav id="groups"></nav><div id="result"></div><article id="cards"></article>
<section><h3>這一組假說的品質</h3><p>0 分為缺失或錯誤，1 分為部分達成，2 分為具體可信。請依整組內容評估。</p><div id="scores"></div></section>
<nav><button onclick="next()">下一組 →</button><span id="status"></span></nav>
<script>
const data=__DATA__, $=s=>document.getElementById(s), votes={}, names=['第一原理','經濟機制','原創性','多立場互補','財報轉譯','可證偽性','證據忠實度'];
let show=false,id=Object.keys(data[Object.keys(data)[0]].packet.submissions)[0];
function put(parent,tag,text){let n=document.createElement(tag);n.textContent=text;parent.appendChild(n);return n}
for(const c of Object.keys(data))put($('cases'),'option',c);
$('cases').onchange=()=>{show=false;id=Object.keys(data[$('cases').value].packet.submissions)[0];draw()};
function draw(){
 const c=$('cases').value,d=data[c],key=c+'/'+id,panels=d.packet.submissions;
 $('event').textContent=d.packet.event.event_text;
 $('source').replaceChildren();for(let x of d.packet.event.evidence){let p=put($('source'),'p',x.quote+'　');let a=put(p,'a',x.id);a.href=x.source;a.target='_blank';a.rel='noopener noreferrer'}
 $('groups').replaceChildren();for(let g of Object.keys(panels)){let b=put($('groups'),'button',g);b.onclick=()=>{id=g;draw()};if(id===g)b.className='active'}
 $('reveal').textContent=show?'隱藏版本':'揭曉本案';
 $('result').textContent=show?d.key[id].map(([x,stage])=>x+' '+stage+'　'+d.tokens[x].toLocaleString()+' tokens').join('　/　')+'。實績方向　營收 '+d.truth.revenue+'，營業利益 '+d.truth.operating_income:'';
 $('cards').replaceChildren();
 for(let [s,label] of Object.entries({bull:'多方',base:'基準',bear:'空方',wait:'觀望'})){
 let a=panels[id][s],box=put($('cards'),'section','');put(box,'small',label);
 if(!a){put(box,'p','沒有保留的假說');continue}
 put(box,'h3',a.title);
 for(let [k,t] of Object.entries({conditions:'條件',driver:'驅動',baseline:'基準',mechanism:'機制',financial_metric:'財務指標',direction:'方向',scale_basis_or_gap:'量級',prediction:'預測',falsifier:'反證',public_metric:'查核指標',public_source:'來源',observation_period:'期間',review_by:'覆核日',evidence_ids:'引文'})){
 let p=put(box,'p','');put(p,'b',t+'　');p.append(document.createTextNode([a[k]].flat().join('、')))}
 }
 $('scores').replaceChildren();names.forEach((n,i)=>{let lab=put($('scores'),'label',n+' '),sel=put(lab,'select','');for(let v of ['—',0,1,2])put(sel,'option',v);sel.value=votes[key]?.[n]??'—';sel.disabled=show;
 sel.onchange=()=>{votes[key]??={};if(sel.value==='—')delete votes[key][n];else votes[key][n]=Number(sel.value);statusText()}});statusText()
}
function statusText(){$('status').textContent='已評 '+Object.values(votes).filter(x=>Object.keys(x).length===7).length+' 組'}
function next(){let el=$('cases'),g=Object.keys(data[el.value].packet.submissions),i=g.indexOf(id)+1;if(i>=g.length){el.selectedIndex=(el.selectedIndex+1)%el.length;show=false;id=Object.keys(data[el.value].packet.submissions)[0]}else id=g[i];draw();scrollTo(0,0)}
function download(){let a=document.createElement('a');a.download='hypogen-votes.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(votes,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
draw()
</script></html>"""


def render(results):
    data = {}
    for c, e in events():
        p, key, drafts = masked(c, e)
        key = {k: [(arm, "正式") for arm in key.get(k, [])] +
               [(a, "草稿") for a, label in drafts.items() if label == k and a != "native"]
               for k in p["submissions"]}
        assert all(key.values())
        data[c] = dict(packet=p, key=key, tokens={a: r["tokens"] for a, r in results["cases"][c].items()},
                       truth=results["actual"][c])
    return TEMPLATE.replace("__DATA__", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c"))


if __name__ == "__main__":
    (HERE / "Review.html").write_text(render(json.loads((HERE / "results.json").read_text())))
