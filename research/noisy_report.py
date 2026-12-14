"""Render the published SVG and a self-contained, offline case explorer."""

import csv
import json
from html import escape

from research.noisy_study import ROOT, SOURCE, METHODS, evaluate, external
from research.noisy_disclosure import RATES

NAMES = {
    "fixed": "固定問幅度",
    "previous": "上輪門檻 #91",
    "safe": "受約束門檻",
    "free": "無約束門檻",
    "ignore_noise": "按零誤報選門檻",
    "recode": "固定問法，重選答案",
    "skip": "不追問",
}


def read(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def figure():
    data = {r["group"]: r for r in read(ROOT / "summary.csv") if r["eta"] == "0.1"}
    ident = read(ROOT / "identification.csv")[0]
    ink, sub, teal, light = "#132e42", "#506778", "#006e61", "#d8e5ec"
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 604" width="980" height="604" role="img" aria-labelledby="title desc">',
        '<title id="title">一次追問辨認營收變動主因</title>',
        '<desc id="desc">上半部比較模擬 10% 誤報時的期望命中率。下半部比較零誤報時能保證辨認的遮蔽數。</desc>',
        '<rect width="980" height="604" fill="#f8fbfc"/>',
        '<g font-family="Arial, Noto Sans CJK TC, Microsoft JhengHei, sans-serif">',
    ]

    def label(x, y, t, size=16, color=ink, bold=False, align="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" font-weight="{700 if bold else 400}" fill="{color}">{escape(str(t))}</text>'
        )

    def rect(x, y, w, h, color, rad=3):
        svg.append(
            f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" rx="{rad}" fill="{color}"/>'
        )

    label(30, 36, "一次追問找出營收主因，改善集中在主因被遮住的題目", 26, ink, True)
    label(
        30,
        67,
        "DuPont 與 Corteva  ／  48 筆地區年度資料  ·  每筆 6 種遮蔽，兩個查詢方向等權",
        16,
        sub,
    )
    label(30, 107, "假設回答有 10% 機率相反", 16, teal, True)
    groups = [
        ("all", "全部"),
        ("location_hidden", "唯一主因被遮"),
        ("location_visible", "唯一主因可見"),
        ("location_tie", "主因並列"),
    ]
    for col, (g, name) in enumerate(groups):
        label(
            321 + 180 * col,
            107,
            name + "  " + data[g]["masks"],
            16,
            ink,
            True,
            "middle",
        )
    for i, k in enumerate(METHODS):
        y = 143 + i * 37
        accent = k == "safe"
        if accent:
            rect(17, y - 25, 945, 35, "#daf1eb", 5)
        label(30, y, NAMES[k], 17, teal if accent else ink, accent)
        for j, (g, _) in enumerate(groups):
            v = float(data[g][k])
            x = 246 + 180 * j
            rect(x, y - 12, 77, 9, light)
            rect(x, y - 12, 77 * v, 9, teal if accent else "#6787a0")
            label(
                x + 150, y, f"{100*v:.2f}%", 16, teal if accent else ink, accent, "end"
            )
    rect(30, 394, 919, 1, "#bdcfd7")
    label(30, 430, "即使回答完全正確，哪些題目能保證答對？", 22, ink, True)
    label(
        30,
        461,
        "合計允許 ±1 個百分點。保證答對要求同一題面下所有可行分解都能選中主因。",
        16,
        sub,
    )
    for i, (k, name) in enumerate(
        [("exact_a", "只能問其中一項"), ("exact_full", "回答者可同時看兩項")]
    ):
        y = 500 + i * 37
        label(30, y, name, 17)
        n = int(ident[k])
        total = int(ident["masks"])
        rect(246, y - 16, 585, 17, light)
        rect(246, y - 16, 585 * n / total, 17, teal if i == 0 else "#38699b")
        label(940, y, f"{n} / {total}", 17, ink, True, "end")
    label(
        30,
        578,
        "上表為歷史資料的期望命中率，下圖為全狀態保證的題數。誤報率為模擬假設。",
        15,
        sub,
    )
    svg.append("</g></svg>")
    (ROOT / "results.svg").write_text("\n".join(svg) + "\n", encoding="utf-8")


def report():
    panel = read(SOURCE)
    # Keep a compact list of all prespecified decisions by view and error rate.
    cases = {}
    for r in evaluate(list(external())):
        key = r["id"] + "." + r["A"] + r["D"]
        entry = cases.setdefault(
            key,
            [
                [
                    r[k]
                    for k in (
                        "B",
                        "lo",
                        "hi",
                        "actual",
                        "w_a",
                        "w_d1",
                        "w_d2",
                        "exact_a",
                        "exact_full",
                    )
                ],
                [],
            ],
        )
        assert r["eta"] == RATES[len(entry[1])]
        entry[1].append([r["rule_" + m] for m in METHODS])
    pack = json.dumps(
        [panel, cases, [NAMES[m] for m in METHODS], RATES],
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    page = PAGE.replace("@DATA@", pack).replace(
        "@SVG@", (ROOT / "results.svg").read_text()
    )
    (ROOT / "report.html").write_text(page, encoding="utf-8")


PAGE = """<!doctype html>
<html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hypogen | 一次追問能知道多少？</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:990px;background:#f3f7f9;color:#18384a;font:16px/1.6 system-ui,sans-serif;padding:25px 16px 60px}
h1,h2,p{margin:0 0 .55em}h1{font-size:clamp(24px,4vw,34px)}h2{font-size:20px}small,a,b,summary{color:#00695d}summary{cursor:pointer}section,details{padding:clamp(13px,3vw,28px);background:#fff;margin:16px 0;border:1px solid #d8e5e9;border-radius:14px}
.controls{display:flex;flex-wrap:wrap;gap:12px}label{flex:1 0 150px}label:first-child{flex-grow:2;flex-basis:240px}
select,button{display:block;width:100%;font:inherit;border:1px solid #acc6ca;background:#fcfefe;color:#153343;border-radius:7px;padding:9px}button{cursor:pointer}
td,th{padding:8px;text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums;border-bottom:1px solid #e0e9ed}th:first-child,td:first-child{text-align:left}table{width:100%;border-collapse:collapse}.focus{background:#dcf4ee;font-weight:700}
.scroll{overflow-x:auto;margin-bottom:14px}svg{width:100%;min-width:730px;height:auto}
#example{border-left:4px solid #008675}#witness{background:#fff7e9;border:1px solid #ecd5ac}
@media(max-width:550px){td,th{font-size:14px;padding:7px}body{padding:15px 9px}}
</style>
<small>HYPOGEN　/　2020–2025　/　48 筆地區年度資料</small>
<h1>一次追問能知道多少？</h1>
<p>先選一筆營收變動資料，把兩項貢獻遮起來。每次只准問其中一項一個是非題。改變誤報率，觀察哪些方法會選擇不問。</p>
<details><summary>查看整體結果與可辨識題數</summary><div class="scroll">@SVG@</div></details>
<section><div class="controls"><label>公司・年度・地區<select id="source"></select></label>
<label>遮住哪兩項<select id="pair"></select></label><label>只問哪項<select id="side"></select></label>
<label>模擬誤報率<select id="rate"></select></label></div></section>
<div aria-live="polite"><section id="example"><h2>題面</h2><p id="given"></p><p id="question"></p>
<details><summary>檢視公告真值與原始來源</summary><p id="answer"></p><a id="link" rel="noopener noreferrer" target="_blank">公司公告或年報 ↗</a></details></section>
<section><h2>若照公告真值作答</h2>
<div class="scroll"><table><thead><tr><th>策略</th><th>問題（百分點）</th><th>如實時選</th><th>答反時選</th><th>期望命中</th></tr></thead><tbody id="scores"></tbody></table></div>
<small>各策略根據所選誤報率與相同題面計算。以答對及答反兩條路徑加權。任一並列主因都算命中。不問時兩條路徑相同。</small></section>
<section id="witness"><h2>完全沒有誤報，就一定能答對嗎？</h2><p id="proof"></p><p id="more"></p></section></div>
<p>所有數值使用百分點。價格含產品組合。範圍含投資組合及其他變動。兩個未知項各限 −100 至 100 的整數。每題的假想分解只用來檢查資訊是否足夠。</p>
<script>
const [panel,cases,names,rates]=@DATA@;
const el=id=>document.getElementById(id);
const labels={P:'價格與組合',V:'銷量',M:'範圍與其他',F:'匯率'}, keys=Object.keys(labels);
const regions={NA:'北美',USCA:'美國及加拿大',EMEA:'歐中非',LA:'拉丁美洲',AP:'亞太'};
const add=(id,v,s)=>el(id).add(new Option(s,v));
const describe=letters=>[...letters].map(k=>labels[k]).join('、');
const sign=v=>(+v>0?'+':'')+v;
const pct=v=>Math.round(100*v)+'%';
panel.forEach((r,i)=>add('source',i,r.issuer+' '+r.year+' · '+regions[r.region]));
for(const pair of ['PV','PM','PF','VM','VF','MF']) add('pair',pair,describe(pair));
rates.forEach((v,i)=>add('rate',i,pct(v)));
el('rate').value='2';
function sides(){
  el('side').length=0;
  for(const k of el('pair').value) add('side',k,labels[k]);
  render();
}
function render(){
  const r=panel[+el('source').value], pair=el('pair').value, a=el('side').value,d=pair.replace(a,''), z=+el('rate').value, eta=rates[z];
  const visible=keys.filter(k=>!pair.includes(k)),k=visible.reduce((x,y)=>Math.abs(r[x])>=Math.abs(r[y])?x:y);
  const [[b,l,u,truth,wa,v1,v2,exact,full],rules]=cases[r.id+'.'+a+d];
  const item={A:a,D:d,K:k}, view=xs=>xs.map(q=>labels[q]+' '+sign(r[q])).join('，');
  el('given').textContent='公告變動 '+sign(r.total)+'，可見項為'+view(visible)+'。兩個未知項加總介於 '+l+' 與 '+u+' 之間。';
  el('answer').textContent=view(keys)+'。幅度最大的是'+describe(truth)+'。';
  el('link').href=r.url;
  const output=rules[z].map((rule,i)=>{
    const [cut,action]=rule.split(':'), [kind,t]=cut.split('>='), skip=kind==='skip', abs=kind==='abs';
    const question=skip?'不追問':labels[a]+(abs?'的絕對值':'')+' ≥ '+t;
    const yes=!skip && (abs?Math.abs(+r[a]):+r[a])>=+t;
    const no=item[action[0]],ok=skip?no:item[action[1]],clean=yes?ok:no,flip=yes?no:ok;
    const value=(1-eta)*Number(truth.includes(clean))+eta*Number(truth.includes(flip));
    if(i===2) el('question').textContent=skip?'受約束規則直接選'+labels[no]+'。':'受約束規則會問「'+question+' 嗎？」回答是就選'+labels[ok]+'，否則選'+labels[no]+'。';
    return '<tr class="'+(i===2?'focus':'')+'">'+[names[i],question,labels[clean],labels[flip],pct(value)].map(v=>'<td>'+v+'</td>').join('')+'</tr>';
  });
  el('scores').innerHTML=output.join('');
  function witness(v){
    const guess={...r,[a]:wa,[d]:v},max=Math.max(...keys.map(j=>Math.abs(guess[j])));
    return labels[d]+'為 '+sign(v)+' 時，主因為'+describe(keys.filter(j=>Math.abs(guess[j])===max));
  }
  el('proof').textContent=exact?'可以。存在只問這一項的二元門檻，在所有可行分解都能答對。這項判斷與表內採用的策略分開計算。':
  '無法保證。假設'+labels[a]+'固定為 '+sign(wa)+'。'+witness(v1)+'。'+witness(v2)+'。兩種假想情形都符合題面，連知道被問項的精確數值都無法區分。';
  el('more').textContent=full?'若回答者可同時讀取兩項，存在一個能保證辨認的二元問題。':'即使回答者可同時讀取兩項，只給一個位元仍無法保證答對。';
}
el('pair').onchange=sides;
for(const id of ['source','side','rate']) el(id).onchange=render;
sides();
</script></html>
"""

if __name__ == "__main__":
    figure()
    report()
