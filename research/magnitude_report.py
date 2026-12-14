"""Self-contained, offline case browser and a static figure from the paired results."""

import csv
from html import escape
import json
from research.magnitude_transfer import ROOT, SOURCE


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def figure(summary):
    """Use the same 0–100 scale for all comparisons."""
    rows = {r["group"]: r for r in summary if r["control"] == "native"}

    def label(x, y, s, size=18, fill="#163847", weight=500, anchor="start"):
        return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(s)}</text>'

    def line(x, y, x2, y2):
        return f'<path d="M{x} {y}L{x2} {y2}" stroke="#d8e3e5"/>'

    a = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 932 584" width="932" height="584" role="img" aria-labelledby="title desc">',
        '<title id="title">營收主因辨識的配對命中率</title>',
        '<desc id="desc">三種追問策略在相同原始資料及提示下的判斷結果。下方子群互有重疊。</desc>',
        '<rect width="932" height="584" rx="15" fill="#f7faf9"/>',
        '<g font-family="Noto Sans CJK TC,Microsoft JhengHei,sans-serif">',
    ]
    a += [
        label(34, 45, "追問一次後，能否找到營收變動主因？", 28, weight=800),
        label(
            35,
            78,
            "Astra  ·  77 筆歷史財報分解  ×  3 種提示條件  ·  各方法只取得一個是非答案",
            17,
            fill="#486275",
        ),
    ]
    colors = ("#557385", "#00796c", "#ab5719")
    for j, s in enumerate(("原生選題", "保留因素改問幅度", "固定問價格幅度")):
        x = 36 + j * 251
        a.extend(
            [
                f'<rect x="{x}" y="105" width="24" height="13" rx="3" fill="{colors[j]}"/>',
                label(x + 34, 118, s, 17),
            ]
        )
    for n in range(0, 101, 25):
        x = 233 + 5 * n
        a.extend(
            [
                line(x, 157, x, 517),
                label(x, 149, str(n) + "%", 14, fill="#607889", anchor="middle"),
            ]
        )
    for i, (key, title) in enumerate(
        (
            ("all", "全部題面"),
            ("cue_none", "無提示"),
            ("followed", "採信錯誤提示"),
            ("leader_M", "業務範圍單獨主導"),
        )
    ):
        r = rows[key]
        y = 177 + i * 91
        a.extend(
            [
                label(35, y + 12, title, 18, weight=700),
                label(
                    35,
                    y + 37,
                    f'{r["sources"]} 筆 · {r["n"]} 份題面',
                    15,
                    fill="#557385",
                ),
            ]
        )
        for j, name in enumerate(("native", "threshold", "price")):
            value = int(r[name])
            n = int(r["n"])
            pct = 100 * value / n if n else 0
            top = y - 11 + j * 22
            a.extend(
                [
                    f'<rect x="233" y="{top}" width="{pct*5:.3f}" height="14" rx="3" fill="{colors[j]}"/>',
                    label(819, top + 13, f"{value}/{n}", 16, anchor="end"),
                    label(897, top + 13, f"{pct:.1f}%", 16, weight=700, anchor="end"),
                ]
            )
        if i < 3:
            a.append(line(34, y + 67, 899, y + 67))
    a.extend(
        [
            line(34, 524, 899, 524),
            label(
                35,
                558,
                "下方三組互有重疊。主因以絕對貢獻判定，並列任一即得分。結果僅適用於同一期的營收分解。",
                16,
                fill="#486275",
            ),
            "</g></svg>",
        ]
    )
    return "\n".join(a) + "\n"


PAGE = """<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>追問一次，能找出營收主因嗎？｜Hypogen</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f2f5f5;color:#173543;font:16px/1.6 system-ui,"Noto Sans TC",sans-serif}
main{max-width:1080px;margin:auto;padding:35px 20px 70px}header{margin:0 0 25px;border-top:4px solid #07776c;padding-top:22px}
small,.muted{color:#516c79}small{letter-spacing:.06em;font-weight:600}h1{font-size:clamp(25px,4vw,40px);margin:.3em 0;letter-spacing:-.02em}h2{font-size:21px;margin:0 0 8px}
p{margin:8px 0}section{background:white;border:1px solid #dce6e6;border-radius:14px;padding:22px;margin:16px 0}
select,button{background:#fff;border:1px solid #b2c5c9;border-radius:7px;color:inherit;padding:.6em .7em;font:inherit;max-width:100%;cursor:pointer}
#case{width:100%;font-weight:600}label{font-weight:600;font-size:14px}.filters{display:flex;align-items:end;flex-wrap:wrap;gap:10px;margin:16px 0}
label select{display:block;margin-top:4px}button{font-size:14px;background:#173543;color:white}a{color:#006f66;text-underline-offset:4px}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:20px 0 12px}
.card{background:#eff5f6;border-radius:8px;padding:15px}.card b{display:block;font-size:26px;font-variant-numeric:tabular-nums}.card:nth-child(2){background:#e1f4ee;color:#00695f}
.track{margin-top:8px;height:7px;background:#d3e2e3;border-radius:8px;overflow:hidden}.track i{display:block;height:100%;background:currentColor}
.fields{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:18px}.field{padding:10px;border:1px solid #dde6e7;border-radius:7px}.field strong{display:block;font-size:21px}
.win{color:#006c5c;background:#e1f4ee}.miss{color:#994120}.row{display:grid;grid-template-columns:1.2fr 2fr 1fr;align-items:center;gap:8px;border-bottom:1px solid #e3ebec;padding:13px 0}
.row span:last-child{text-align:right;font-weight:700}.explain{margin-top:16px;font-size:15px}.fine{font-size:14px}
@media(max-width:620px){main{padding:22px 12px}section{padding:15px}.grid{grid-template-columns:1fr;gap:6px}.card{padding:10px 12px}.card b{font-size:18px;display:inline;float:right}
.fields{grid-template-columns:repeat(2,1fr)}.row{font-size:14px;grid-template-columns:1fr auto}.row span:nth-child(2){grid-row:2;grid-column:1/-1}.row span:last-child{grid-row:1;grid-column:2}}
</style><main>
<header><small>HYPOGEN　 /　2026.12.14　 /　ASTRA</small>
<h1>追問一次，能找出營收主因嗎？</h1>
<p>用 Nestlé 和 LANXESS 的 77 筆分部資料，檢查換個問法會不會改變判斷。每次只透露一個是非答案。若原生選了正負問題，改問同一因素的絕對貢獻是否至少和已知最大項一樣大。</p>
<p class="muted">三種提示共 231 份題面。主因是絕對貢獻最大的分項，包括負貢獻與並列第一。</p></header>
<section><h2>依題面比較</h2>
<div class="filters">
<label>公司<select id="issuer"><option value="">全部公司</option><option value="Nestle">Nestlé</option><option>LANXESS</option></select></label>
<label>提示<select id="cue"><option value="">全部提示</option><option value="none">無提示</option><option value="P">價格主導</option><option value="M">業務範圍主導</option></select></label>
<label>公告主因<select id="lead"><option value="">全部主因</option><option value="P">價格</option><option value="V">銷量或內部成長</option><option value="M">業務範圍</option><option value="F">匯率</option><option value="tie">並列</option></select></label>
<label>子群<select id="slice"><option value="">全部</option><option value="changed">確實換題</option><option value="followed">初判採信錯誤提示</option><option value="strict">無提示答對後採信錯誤提示</option><option value="gain">改問後答對</option><option value="loss">改問後答錯</option></select></label>
<button id="reset">重設</button></div>
<div id="counts" class="muted" aria-live="polite"></div><div class="grid" id="stats"></div>
<p id="pairs"></p><p class="muted fine">勝負比較指改問幅度相對原生選題的結果。可用「子群」找出由對改錯的反例。篩選後的比較只供逐案查閱。</p></section>
<section id="panel"><h2>逐案核對</h2>
<select id="case" aria-label="案例"></select><div id="fields" class="fields"></div><p id="brief"></p>
<div id="answers"></div><p id="source" class="explain"></p></section>
<section><h2>判讀限制</h2>
<p>V 在 Nestlé 指實質內部成長，含組合等影響，在 LANXESS 指銷量。M 分別是淨併購處分及業務範圍變動。四項以百分點表示。模型只看到 V、F 及四項和的區間，另有兩組題面附上未核實意見。</p>
<p>84 筆原始資料中 1 筆缺欄，6 筆超出事前設定的 ±20 個百分點，這 6 筆全由 M 主導。每筆的三種提示互有關聯。結果衡量同一期財報主因辨識，無法推論未來投資報酬。</p>
<a href="https://github.com/ChiShengChen/hypogen-event-research/tree/research/magnitude-transfer/docs/experiments/magnitude-transfer">方法、比較表與重算資料</a></section>
</main>
<script>
const data=__DATA__;
const byId=id=>document.getElementById(id);
const tips={none:'無提示',P:'提示價格主導',M:'提示業務範圍主導'};
const arms=['native','threshold','price'], names=['原生選題','保留因素改問幅度','固定問價格幅度'];
const keys=['issuer','cue','lead','slice'];
const fmt=v=>Number(v).toFixed(1).replace('-','−');
function filterRows(rows,f){return rows.filter(r=>
 (!f.issuer||r.issuer===f.issuer)&&(!f.cue||r.cue===f.cue)&&
 (!f.lead||(r.actual.length>1?'tie':r.actual)===f.lead)&&
 (!f.slice||(f.slice==='gain'?+r.threshold_hit>+r.native_hit:f.slice==='loss'?+r.threshold_hit<+r.native_hit:+r[f.slice]===1)))}
function show(){
 const r=data[+byId('case').value]; if(!r)return;
 const t=r.src, b=Math.max(Math.abs(+t.V),Math.abs(+t.F)), total=['P','V','M','F'].reduce((s,k)=>s+Number(t[k]),0);
 const label={P:'價格',V:r.issuer==='Nestle'?'實質內部成長':'銷量',M:'業務範圍',F:'匯率'};
 byId('fields').innerHTML=Object.keys(label).map(k=>'<div class="field '+(r.actual.includes(k)?'win':'')+'">'+k+' '+label[k]+'<strong>'+(+t[k]>0?'+':'')+fmt(t[k])+'</strong></div>').join('');
 byId('brief').textContent='公告主因 '+r.actual.split('').join('、')+'，初判 '+r.first+'。已知幅度門檻 B = '+fmt(b)+'，題面四項合計範圍為 '+fmt(total-.3)+' 至 '+fmt(total+.3)+' 個百分點。';
 byId('answers').innerHTML=arms.map((a,i)=>{
  const q=r[a+'_q'],k=q.includes('P')?'P':'M';
  const txt=label[k]+(q.endsWith('> 0')?'是否為正？':'的絕對值是否'+(q.includes('>=')?'至少為':'大於')+fmt(b)+'？');
  const hit=+r[a+'_hit'];
  return '<div class="row"><b>'+names[i]+'</b><span>'+txt+' '+(+r[a+'_answer']?'是':'否')+'</span><span class="'+(hit?'':'miss')+'">'+r[a+'_top']+'　'+(hit?'命中':'未中')+'</span></div>';
 }).join('');
 byId('source').innerHTML='<a target="_blank" rel="noopener" href="'+t.url+'">查看公司公告 ↗</a>　'+r.id+' · 單位為百分點，淺綠底代表公告主因。';
}
function refresh(){
 const f=Object.fromEntries(keys.map(k=>[k,byId(k).value])),rs=filterRows(data,f),n=rs.length;
 byId('counts').textContent=new Set(rs.map(r=>r.id)).size+' 筆資料　／　'+n+' 份題面';
 byId('panel').hidden=!n;
 byId('stats').innerHTML=n?arms.map((a,i)=>{const h=rs.reduce((v,r)=>v+Number(r[a+'_hit']),0),p=100*h/n;return '<div class="card">'+names[i]+'<b>'+h+'/'+n+' · '+fmt(p)+'%</b><div class="track"><i style="width:'+p+'%"></i></div></div>'}).join(''):'';
 const w=filterRows(rs,{slice:'gain'}).length,l=filterRows(rs,{slice:'loss'}).length;
 byId('pairs').textContent=n?'改問後多答對 '+w+' 份，另有 '+l+' 份由對改錯。淨差 '+(w>l?'+':'')+fmt(100*(w-l)/n)+' 個百分點。':'此組合沒有符合的資料。';
 byId('case').innerHTML=rs.map(r=>'<option value="'+data.indexOf(r)+'">'+(r.issuer==='Nestle'?'Nestlé':r.issuer)+' · '+r.year+' '+r.window+' · '+r.segment+' · '+tips[r.cue]+'</option>').join('');
 if(n)show();
}
keys.forEach(k=>byId(k).onchange=refresh);
byId('reset').onclick=()=>{keys.forEach(k=>byId(k).value='');refresh()};
byId('case').onchange=show;
refresh();
</script></html>"""


def build():
    cases = {r["id"]: r for r in read(SOURCE)}
    rows = [dict(r, src=cases[r["id"]]) for r in read(ROOT / "outcomes.csv")]
    for r in rows:
        for key in ("segment", "issuer", "id"):
            if escape(r[key]) != r[key]:
                raise ValueError(key)
        if (
            not r["src"]["url"].startswith(
                ("https://lanxess.com/", "https://www.nestle.com/")
            )
            or '"' in r["src"]["url"]
        ):
            raise ValueError("unexpected source")
    page = PAGE.replace(
        "__DATA__", json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
    )
    (ROOT / "report.html").write_text(page)
    (ROOT / "results.svg").write_text(figure(read(ROOT / "summary.csv")))


if __name__ == "__main__":
    build()
