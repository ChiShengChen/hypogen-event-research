"""Generate a compact figure and interactive audit directly from replay output."""

import csv
import json
from research.adaptive_study import ROOT
from research.noisy_study import SOURCE

NAMES = dict(
    one="至多一題",
    fixed2="固定問滿兩題",
    pre="事先選好 0 至 2 題",
    stop_only="預選第二題，可早停",
    adaptive="可早停並換題",
    same="只追問同一項",
    switch="只追問另一項",
    adaptive2="必問兩題，可換題",
    greedy="先選最佳單題",
    none="完全不問",
)


def read(p):
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def figure():
    data = {
        r["method"]: r
        for r in read(ROOT / "summary.csv")
        if r["setting"] == "primary" and r["group"] == "all"
    }
    cert = read(ROOT / "certificates.csv")
    ink, muted, green, blue, orange = (
        "#112f40",
        "#50697c",
        "#036c60",
        "#377093",
        "#ad5023",
    )
    s = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 632" width="980" height="632" role="img" aria-labelledby="title desc">',
        '<title id="title">追問營收主因的成本與最少題數</title><desc id="desc">第一部分為預期命中率、題數及扣除成本後淨分。第二部分為沒有誤報時的保證題數。</desc>',
        '<rect width="980" height="632" fill="#f6fafb"/><g font-family="Arial, Noto Sans CJK TC, Microsoft JhengHei, sans-serif">',
    ]

    def text(x, y, v, size=17, c=ink, bold=False, anchor="start"):
        s.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{v}</text>'
        )

    def rect(x, y, w, h, c, r=4):
        s.append(
            f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" fill="{c}" rx="{r}"/>'
        )

    text(30, 39, "第二題的價值，來自換題還是提前停止？", 27, ink, True)
    text(
        30,
        70,
        "歷史重播    /    48 筆地區年度資料，576 個起問方向    /    每次獨立有 10% 機率答反，每問扣 2 分",
        16,
        muted,
    )
    for x, v in [
        (31, "策略"),
        (291, "期望命中率"),
        (484, "平均題數（最多 2 題）"),
        (778, "淨分（滿分 100）"),
    ]:
        text(x, 112, v, 16, muted, True)
    for i, k in enumerate(["one", "fixed2", "pre", "stop_only", "adaptive", "same"]):
        row = data[k]
        hi = k in ("pre", "adaptive")
        color = green if k == "adaptive" else blue if k == "pre" else muted
        y = 149 + i * 39
        if hi:
            rect(17, y - 26, 944, 36, "#dff2ec" if k == "adaptive" else "#e3eff7")
        text(31, y, NAMES[k], 18, ink, hi)
        text(375, y, f"{100*float(row['hit']):.2f}%", 18, ink, hi, "end")
        n = float(row["questions"])
        rect(484, y - 13, 176, 11, "#d3e0e6")
        rect(484, y - 13, 88 * n, 11, color)
        text(725, y, f"{n:.3f}", 17, color, hi, "end")
        text(906, y, f"{float(row['net'])*100:.2f}", 19, color, True, "end")
    rect(30, 367, 920, 1, "#c6d9de")
    text(30, 404, "若回答無誤，要保證所有分解都答對，最少需要幾題？", 22, ink, True)
    text(
        30,
        433,
        "288 種遮蔽    /    合計容許 ±1 點    /    每個未知項為 −100 至 100 的整數    /    單項門檻問題",
        16,
        muted,
    )
    x = 30
    for depth, color in [(1, blue), (2, green), (7, orange)]:
        count = sum(int(z["lower"]) == depth for z in cert)
        w = count * 920 / len(cert)
        rect(x, 455, w - 2, 46, color)
        text(x + w / 2 - 1, 485, f"{depth} 題 · {count}", 16, "#fff", True, "middle")
        x += w
    text(30, 543, "兩個隱藏項的合計中心恰好為零時", 18, orange, True)
    text(
        30,
        574,
        "29 種遮蔽若要事先選好全部問題，需要 88 至 100 題。依回答調整門檻，最壞只需 7 題。",
        17,
    )
    text(
        30,
        607,
        "此處計算最壞情況的保證題數，與上表在誤報下的平均提問量分開解讀。",
        15,
        muted,
    )
    s.append("</g></svg>")
    (ROOT / "results.svg").write_text("\n".join(s) + "\n", encoding="utf-8")


def report():
    trees = {}
    for z in read(ROOT / "trees.csv"):
        setting = z["setting"]
        k = z["method"]
        if setting != "primary":
            if k != "adaptive":
                continue
            k = "reject"
        trees.setdefault(z["B"] + "," + z["s"], {})[k] = [
            z[t] for t in ["first", "no", "yes", "leaves"]
        ]
    data = json.dumps(
        [read(SOURCE), trees, {**NAMES, "reject": "可換題與拒判"}],
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    (ROOT / "report.html").write_text(
        PAGE.replace("@DATA@", data).replace(
            "@SVG@", (ROOT / "results.svg").read_text()
        ),
        encoding="utf-8",
    )


PAGE = """<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hypogen 追問實驗室</title>
<style>
body{max-width:980px;margin:auto;padding:22px 12px 60px;font:16px/1.65 system-ui,sans-serif;color:#133247;background:#f2f7f8}
section,details{background:white;border:1px solid #d5e2e6;border-radius:14px;padding:clamp(12px,3vw,26px);margin:18px 0}
h1,h2,p{margin:0 0 .55em}h1{font-size:clamp(24px,4vw,34px)}h2{font-size:21px}small,b,summary,a{color:#00685e}summary{cursor:pointer}
.grid{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}
label{flex:1 0 165px}select,input{box-sizing:border-box;display:block;width:100%;font:inherit;color:inherit;background:#f6fafb;border-radius:6px;border:1px solid #bacfd5;padding:9px;accent-color:#007163}
.wide{flex-basis:240px}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:left;font-variant-numeric:tabular-nums}td,th{border-bottom:1px solid #dce6e9;padding:7px}svg{min-width:750px;width:100%;height:auto}
.res{background:#e1f4ef;color:#005f52;padding:10px 15px;border-radius:7px;font-weight:650;margin-top:14px}
#route{padding-left:25px}#route li::marker{color:#007164;font-weight:bold}
</style>
<small>HYPOGEN　/　兩步追問　/　2020–2025</small>
<h1>何時值得再問一題？</h1>
<p>先用營收公告重播每種回答路徑，再試試兩項互相抵銷時，如何在七題內保證找出主因。</p>
<details><summary>展開整體結果與題數比較</summary><div class="scroll">@SVG@</div></details>
<section><h2>01　有誤報時，模型會怎麼問？</h2>
<div class="grid"><label class="wide">公告與地區<select id="source"></select></label><label>起問項 → 另一未知項<select id="pair"></select></label><label class="wide">決策方式<select id="policy"></select></label></div>
<p id="given"></p><p><a id="link" target="_blank" rel="noopener noreferrer">查看原始公告 ↗</a></p>
<p id="prompt"></p>
<div class="scroll"><table><thead><tr><th>第一答</th><th>第二題</th><th>第二答</th><th>決策</th><th>路徑機率</th><th>結果</th></tr></thead><tbody id="paths"></tbody></table></div>
<p class="res" id="scores" aria-live="polite"></p><p id="truth"></p>
<small>每題獨立有 10% 機率答反。命中得 100 分，錯誤得 0 分，拒判得 80 分。每問扣 2 分。命中率含未作答的路徑，拒判另列。</small></section>
<section><h2>02　合計中心為零，為何七題就夠？</h2>
<p>下方是無誤報的假想分解。令第一項非負、另一項非正。兩者的幅度至多差 1 點，只有跨過相鄰兩值的門檻才可能得到不同答案。</p>
<div class="grid"><label>可見最大幅度 B<select id="b"></select></label><label>第一項 A ＝ <b id="ax"></b><input id="a" type="range" min="0" max="100" value="62"></label>
<label>另一項幅度相對 A<select id="diff"><option value="1">多 1 點</option><option value="0">一樣大</option><option value="-1">少 1 點</option></select></label></div>
<p id="bounds"></p><ol id="route"></ol><p class="res" id="end" aria-live="polite"></p>
<small>每次把剩餘區間切成兩半。切點與第一個切點同奇偶就問 A，否則問 D。可見值與隱藏值並列時，選任一最大者都算答對。</small></section>
<script>
const [panel,trees,names]=@DATA@;
const el=id=>document.getElementById(id);
const add=(id,v,t)=>el(id).add(new Option(t,v));
const labels={P:"價格與組合",V:"銷量",M:"投資組合等",F:"匯率"},keys=Object.keys(labels);
const region={NA:"北美",USCA:"美加",LA:"拉丁美洲",AP:"亞太",EMEA:"歐中非"};
panel.forEach((v,i)=>add("source",i,v.issuer+" "+v.year+" · "+region[v.region]));
for (let i of keys)for(let j of keys)if(i!==j)add("pair",i+j,labels[i]+" → "+labels[j]);
for(let k in names)add("policy",k,names[k]);
for(let k=0;k<=13;k++)add("b",k,k);
el("source").value=String(panel.findIndex(r=>r.id==="D2022LA"));el("pair").value="PF";el("policy").value="adaptive";el("b").value="3";
function render(){
 const r=panel[+el("source").value],[a,d]=el("pair").value,vis=keys.filter(x=>x!==a&&x!==d);
 const k=vis.reduce((u,v)=>Math.abs(r[u])>=Math.abs(r[v])?u:v);
 const b=Math.abs(r[k]),s=+r.total-r[vis[0]]-r[vis[1]],letter={A:a,D:d,K:k},tag=x=>x==="R"?"拒判":labels[letter[x]];
 const [first,no,yes,out]=trees[b+","+s][el("policy").value];
 const fmt=x=>labels[x]+" "+r[x],peak=Math.max(...keys.map(i=>Math.abs(r[i])));
 el("given").textContent="營收變動 "+r.total+"%，可見貢獻為"+vis.map(fmt).join("、")+"。未知合計介於 "+(s-1)+" 至 "+(s+1)+" 個百分點。";
 el("link").href=r.url;
 function ask(q){
  if(q==="-")return {text:"停止",branches:[[0,1,"—"]]};
  const [v,t]=q.split(">="),j=v.includes("A")?a:d,abs=v.includes("|"),y=(abs?Math.abs(+r[j]):+r[j])>=+t;
  return {text:labels[j]+(abs?"的絕對值":"")+" ≥ "+t+"？",branches:[[0,y?.1:.9,"否"],[1,y?.9:.1,"是"]]};
 }
 el("prompt").textContent=first==="-"?"模型直接停止。":"第一題　"+ask(first).text;
 let paths="",hit=0,defer=0,n=0;
 for(let [i,p,z] of ask(first).branches){
  const q=i?yes:no;
  for(let [j,u,w] of ask(q).branches){
   const k=out[2*i+j],ok=k!=="R"&&Math.abs(r[letter[k]])===peak;
   n+=p*u*(Number(first!=="-")+Number(q!=="-")); hit+=p*u*ok;defer+=p*u*(k==="R");
   paths+="<tr>"+[z,ask(q).text,w,tag(k),Math.round(100*p*u)+"%",k==="R"?"拒判":ok?"命中":"未命中"].map(t=>"<td>"+t+"</td>").join("")+"</tr>";
  }
 }
 el("paths").innerHTML=paths;
 const net=100*hit+80*defer-2*n;
 el("scores").textContent="命中 "+Math.round(hit*100)+"%　拒判 "+Math.round(defer*100)+"%　平均 "+n.toFixed(2)+" 題　淨分 "+net.toFixed(2);
 el("truth").textContent="公告真值為"+[a,d].map(fmt).join("、")+"。主因為"+keys.filter(i=>Math.abs(r[i])===peak).map(i=>labels[i]).join("、")+"。";
 return [hit,n,net/100,defer];
}
function trace(){
 const b=+el("b").value,a=+el("a").value,delta=+el("diff").value;
 el("diff").options[0].disabled=a===100;el("diff").options[2].disabled=a===0;
 if(a+delta<0||a+delta>100)el("diff").value="0";
 const y=a+Number(el("diff").value);
 el("ax").textContent=a;
 let low=Math.max(b-1,0),hi=100,root=Math.ceil((low+hi)/2),log=[];
 el("bounds").textContent="A = "+a+"，D = "+(-y)+"。若事先選好所有門檻需 "+(100-low)+" 題，逐步選擇最多 7 題。";
 while(hi>low){
  const m=Math.ceil((low+hi)/2),left=(m-root)%2===0,ok=(left?a:y)>=m;
  if(ok)low=m;else hi=m-1;
  log.push("<li>|"+(left?"A":"D")+"| ≥ "+m+"？　"+(ok?"是":"否")+"　→　保留 "+low+" 至 "+hi+"</li>");
 }
 const name=low<b?"K":(low-root)%2===0?"A":"D";
 el("route").innerHTML=log.join("");
 el("end").textContent="經過 "+log.length+" 題，選擇 "+(name==="K"?"可見項 K":name)+"。最大幅度 "+Math.max(a,y,b)+" 點。";
 return [name,log.length,y];
}
for(let id of ["source","pair","policy"])el(id).onchange=render;
for(let id of ["b","a","diff"])el(id).oninput=trace;
render();trace();
</script></html>
"""

if __name__ == "__main__":
    figure()
    report()
