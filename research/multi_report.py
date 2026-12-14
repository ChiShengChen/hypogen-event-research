"""Render a figure and self-contained reliability explorer from published tables."""

import csv
import json
from research.multi_study import ROOT


def read(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def figure(rows):
    summary = {
        z["method"]: z
        for z in rows
        if z["k"] == "3" and z["r"] == "1" and z["eta"] == "0.1" and z["shared"] == "0"
    }
    matched = next(z for z in read("budget.csv") if z["k"] == "3" and z["eta"] == "0.1")
    summary["matched"] = dict(
        answers=matched["matched_answers"], hit=matched["common_hit"]
    )
    ink, muted, green, blue, orange = (
        "#102e41",
        "#50687b",
        "#036c60",
        "#356f98",
        "#a34a1c",
    )
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="980" height="590" viewBox="0 0 980 590" role="img" aria-labelledby="head note">',
        '<title id="head">三項未知時的查詢成本</title><desc id="note">相同命中率下，序貫配對的平均回答數由 95.60 降至 48.84。完全相同的回答沒有此收益。</desc>',
        '<rect width="980" height="590" fill="#f6fafb"/><g font-family="Arial, Noto Sans CJK TC, Microsoft JhengHei, sans-serif">',
    ]

    def text(x, y, v, size=16, c=ink, b=False, align="start"):
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{c}" font-weight="{700 if b else 400}" text-anchor="{align}">{v}</text>'
        )

    def rect(x, y, w, h, c):
        svg.append(
            f'<rect x="{x}" y="{y}" width="{w:.3f}" height="{h}" fill="{c}" rx="4"/>'
        )

    text(30, 40, "同樣 97.99% 命中率，取得答案的成本能降多少？", 27, ink, True)
    text(
        30,
        72,
        "三個未知項  /  48 筆歷史分解，192 種遮蔽  /  合計容許 ±1 點  /  每次獨立有 10% 機率答反",
        16,
        muted,
    )
    for x, l in (
        (32, "每個門檻的決策方式"),
        (290, "平均原始回答數"),
        (815, "期望命中率"),
    ):
        text(x, 119, l, 16, muted, True)
    for i, (k, l, col) in enumerate(
        [
            ("once", "單次作答", muted),
            ("triple", "三票多數決", muted),
            ("majority", "七票多數決", blue),
            ("sequential", "票差達三即停", green),
            ("matched", "錯誤率配對的序貫檢定", green),
        ]
    ):
        z = summary[k]
        y = 164 + i * 45
        raw = float(z["answers"])
        if i == 4:
            rect(18, y - 29, 942, 41, "#d9f0ea")
        text(32, y, l, 17, ink, i in (2, 4))
        rect(290, y - 17, 394, 19, "#dbe5eb")
        rect(290, y - 17, raw * 3.94, 19, col)
        text(757, y, f"{raw:.2f}", 18, col, True, "end")
        text(905, y, f"{float(z['hit'])*100:.2f}%", 18, col, True, "end")
    text(
        30,
        390,
        "每題隨機選擇票差 2 或 3，使單題錯誤率等同七票多數決。平均回答數減少 48.91%。",
        16,
        green,
        True,
    )
    rect(30, 412, 920, 1, "#c6d8df")
    text(30, 451, "若重問只是複製第一票", 21, orange, True)
    text(
        30,
        484,
        "假設同一門檻的所有回答完全相同。七票多數決仍需 94.62 次回答，票差達三即停需 40.55 次，",
        16,
    )
    text(
        30,
        510,
        "兩者命中率都回到 53.39%。重複同一份證據，無法取得獨立作答的可靠度。",
        16,
    )
    text(
        30,
        558,
        "以上是歷史真值上的模擬。序貫檢定有期望成本保證，單次執行沒有固定的最長題數。",
        15,
        muted,
    )
    svg.append("</g></svg>")
    (ROOT / "results.svg").write_text("\n".join(svg) + "\n", encoding="utf-8")


def render():
    rows = read("summary.csv")
    figure(rows)
    packed = [
        [
            int(r["k"]),
            int(r["r"]),
            round(100 * float(r["eta"])),
            int(r["shared"]),
            r["method"],
            *[
                float(r[k])
                for k in ("hit", "questions", "answers", "worst_bound", "masks")
            ],
        ]
        for r in rows
    ]
    page = PAGE.replace("@DATA@", json.dumps(packed, separators=(",", ":"))).replace(
        "@SVG@", (ROOT / "results.svg").read_text()
    )
    (ROOT / "report.html").write_text(page, encoding="utf-8")


PAGE = """<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hypogen ｜ 追問可靠度</title>
<style>
body{margin:auto;max-width:1000px;background:#f2f7f8;color:#133247;font:16px/1.65 system-ui,sans-serif;padding:22px 12px 70px}
section,details{background:white;border:1px solid #d5e2e6;border-radius:14px;padding:clamp(12px,3vw,26px);margin:18px 0}
h1,h2,p{margin:0 0 .55em}h1{font-size:clamp(23px,4vw,32px)}h2{font-size:20px}small,b,summary{color:#00685e}summary{cursor:pointer}
.grid{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}label{flex:1 0 130px}select,input{display:block;box-sizing:border-box;width:100%;font:inherit;color:inherit;background:#f6fafb;border-radius:6px;border:1px solid #c0d4db;padding:9px;accent-color:#007163}
.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;white-space:nowrap;text-align:right;font-variant-numeric:tabular-nums}td,th{border-bottom:1px solid #dce6e9;padding:9px}td:first-child,th:first-child{text-align:left}svg{min-width:740px;width:100%;height:auto}
.res{background:#e1f4ef;color:#005f52;padding:10px 15px;border-radius:7px;font-weight:650;margin-top:14px}tr:last-child{color:#00685e;font-weight:bold}
</style>
<small>HYPOGEN　/　數值辨識與可靠度</small><h1>重問同一個問題，什麼時候值得？</h1>
<p>在已知營收分解的資料上遮住部分貢獻，測量找出幅度最大項所需的二元回答數。每次追問只針對一項的數值門檻。</p>
<details><summary>展開三項未知的主結果與配對比較</summary><div class="scroll">@SVG@</div></details>
<section><h2>01　調整資訊與作答條件</h2>
<div class="grid"><label>未知項數<select id="k"><option>2</option><option selected>3</option><option>4</option></select></label>
<label>誤差半徑（點）<select id="r"><option>0</option><option selected>1</option><option>2</option><option>5</option><option>10</option></select></label>
<label>每次答反機率<select id="e"><option value="0">0%</option><option value="10" selected>10%</option><option value="20">20%</option><option value="30">30%</option></select></label>
<label>同一題重問<select id="shared"><option value="0">各票獨立</option><option value="1">複製第一票</option></select></label></div>
<p id="brief"></p><div class="scroll"><table><thead><tr><th>策略</th><th>命中率</th><th>門檻題數</th><th>原始回答數</th><th>錯誤率上界</th></tr></thead><tbody id="rows"></tbody></table></div>
<p class="res" id="summary" aria-live="polite"></p><small>命中率及題數都按歷史真值對誤報取期望。上界取各題面最保守的聯集界。重複第一票的壓力測試只在 10% 執行。三項以上的通用搜尋不使用合計縮小範圍，部分設定會有相同成績。</small></section>
<section><h2>02　如果總和接近零，保證答對要問多少？</h2>
<p>下方獨立於歷史資料。合計中心為零，容許 ±1 點，每次回答都正確，僅能詢問單項門檻。</p>
<div class="grid"><label>未知項 k ＝ <b id="kv"></b><input id="many" type="range" min="2" max="12" value="3"></label>
<label>幅度上限 N ＝ <b id="nv"></b><input id="n" type="range" min="10" max="500" value="100"></label>
<label>可見最大幅度 B ＝ <b id="bv"></b><input id="b" type="range" min="0" max="99" value="0"></label></div>
<p id="bound" class="res" aria-live="polite"></p><p id="explain"></p>
<small>固定題組的數目為精確最小值。自適應題組在兩個未知項時已知精確深度，三個以上列出理論下界及可行上界。</small></section>
<script>
const data=@DATA@,el=id=>document.getElementById(id),pct=z=>(100*z).toFixed(2)+"%";
const names={once:"單次",triple:"三票多數決",majority:"按可靠度選票數",sequential:"票差達標即停"};
function update(){
 const k=+el("k").value,r=+el("r").value,shared=+el("shared").value;
 if(shared)el("e").value="10";el("e").disabled=!!shared;
 const e=+el("e").value;
 const part=data.filter(a=>a[0]===k&&a[1]===r&&a[2]===e&&a[3]===shared);
 el("brief").textContent="48 筆原始資料，共 "+part[0][9]+" 種遮蔽。未知項的起問順序等權。";
 el("rows").innerHTML=part.map(a=>"<tr>"+[names[a[4]],pct(a[5]),a[6].toFixed(2),a[7].toFixed(2),pct(a[8])].map(t=>"<td>"+t+"</td>").join("")+"</tr>").join("");
 const fixed=part.find(z=>z[4]==="majority"),seq=part.find(z=>z[4]==="sequential");
 el("summary").textContent=shared?"重問增加回答數，沒有增加獨立資訊。原先的 95% 保證不適用。":"兩個以 95% 可靠度設計的策略之中，序貫檢定平均少用 "+(fixed[7]-seq[7]).toFixed(2)+" 次回答。";
 return part;
}
function theory(){
 const k=+el("many").value,n=+el("n").value,b=Math.min(n-1,+el("b").value);
 el("b").max=n-1;el("b").value=b;el("kv").textContent=k;el("nv").textContent=n;el("bv").textContent=b;
 const f=(k-1)*(n-b)+Number(b>0),lo=Math.ceil(Math.log2(n-Math.max(0,b-1)+1)),hi=k===2?lo:(k-1)*Math.ceil(Math.log2(n-b+1))+1;
 el("bound").textContent="預先固定最少 "+f+" 題。最優自適應策略的最壞深度"+(hi===lo?"為 "+lo:"介於 "+lo+" 至 "+hi)+" 題。";
 el("explain").textContent=k===3?"若把容許半徑改為零，三個分項的正負便足以找出最大隱藏項。加上可見項的比較，最多 "+(3+Number(b>0))+" 個自適應問題。":"每個可能的幅度邊界都要預先區分至少 k−1 項。自適應策略則可依先前答案逐步縮小範圍。";
 return [f,lo,hi];
}
for(let id of ["k","r","e","shared"])el(id).onchange=update;
for(let id of ["many","n","b"])el(id).oninput=theory;
update();theory();
</script></html>
"""

if __name__ == "__main__":
    render()
