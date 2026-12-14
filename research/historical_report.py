"""Render a self-contained Traditional Chinese replay with a case-mix sensitivity control."""

import csv
from html import escape
from statistics import mean
from research.historical_covariance import HISTORY, PANELS, ROOT, read, sp

METHODS = {
    "direct": "Astra 直接生成",
    "fixed": "固定 5 pp",
    "scale": "只換波動",
    "correlation": "只換相關",
    "history": "歷史聯合",
    "raw": "歷史聯合 · 無收縮",
    "strong": "歷史聯合 · 權重 5",
    "clipped": "限制極端值 · 探索",
    "zero_fixed": "固定 · 零中心",
    "zero_history": "歷史 · 零中心",
    "peer": "他公司頻率 · 方向各半",
    "direct_rebased": "直接生成 · 統一基準率",
    "fixed_rebased": "固定 · 統一基準率",
    "history_rebased": "歷史 · 統一基準率",
}

CSS = """
*{box-sizing:border-box}body{margin:0;font:16px/1.65 system-ui,"PingFang TC","Microsoft JhengHei",sans-serif;color:#182f40;background:#f4f6f3}
main,header div{max-width:1100px;margin:auto;padding:0 clamp(15px,4vw,52px)}
header{background:#102d3e;color:#f8fffe;padding:46px 0 36px;border-top:6px solid #2abad0}
header p{max-width:760px;font-size:1.08em;color:#d5e6ef}h1,h2,h3{line-height:1.32;letter-spacing:-.025em}
h1{font-size:clamp(1.9em,4.5vw,3.1em);margin:.46em 0 .34em}h2{font-size:1.5em;margin-top:0}h3{font-size:1.1em;margin-top:25px}
.tag{font:600 .78em/1.5 system-ui;letter-spacing:.13em;color:#a7f3e4}
nav{display:flex;gap:9px 19px;flex-wrap:wrap;padding:15px 0;font-size:.9em}
nav a,a{color:#016d76;text-underline-offset:3px}nav a{text-decoration:none;font-weight:650}
section{background:white;padding:clamp(14px,3vw,32px);margin:0 0 20px;border:1px solid #dce4e2;border-radius:12px}
.cards{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:16px}
.cards article{background:#e6eeed;border-radius:10px;padding:16px 19px}
.cards strong{display:block;font-size:1.85em;font-variant-numeric:tabular-nums;letter-spacing:-.03em}
small,.note{color:#516879;font-size:.87em}.panel{padding:15px 20px;background:#f0f6f5;border-left:4px solid #00887e;margin-top:16px}
.scroll{overflow-x:auto;margin:.5em 0 1em}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:.92rem;font-variant-numeric:tabular-nums}
th,td{text-align:right;border-bottom:1px solid #dee6e8;padding:8px 10px}
th{color:#496272;background:#ebf1f2;font-size:.88em}td:first-child,th:first-child{text-align:left}
tr:hover td{background:#f6fbfc}tr.focus{font-weight:700;background:#e4f7f3}
details{margin:14px 0}summary{cursor:pointer;color:#005b68;font-weight:650}
.good{color:#007165}.bad{color:#b54421}.bar{height:12px;display:block;border-radius:2px}
.axis{height:18px;background:linear-gradient(to right,transparent 49.8%,#93a4b0 50%,transparent 50.2%);padding-top:3px;min-width:160px}
.range{display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:16px}
input[type=range]{width:100%;accent-color:#007967}output{font-size:1.1em;font-weight:700}
code,.num{font-variant-numeric:tabular-nums;background:#eef3f4;padding:1px 4px;border-radius:3px}
footer{font-size:.83em;color:#586b7b;margin:25px 0 48px}
@media(max-width:640px){.cards,.range{grid-template-columns:1fr}.cards article{padding:10px 16px}.cards strong{font-size:1.48em}header{padding:30px 0 16px}section{border-radius:8px}td,th{padding:6px 7px}body{font-size:15px}}
@media print{body{background:white;font-size:11px}header{color:#162f40;background:white;padding:5px}header p,.tag{color:#36515f}
main,header div{padding:0;max-width:none}table{font-size:9px}th,td{padding:3px}nav,input{display:none}section{border:0;padding:5px}h2,h3,summary{break-after:avoid}tr,.cards,.panel{break-inside:avoid}}
"""


def table(head, body):
    header = "".join(f"<th>{s}</th>" for s in head.split("|"))
    rows = []
    for row in body:
        cls = "focus" if row[0] in ("歷史聯合", "固定 5 pp") else ""
        cells = "".join(f"<td>{v}</td>" for v in row)
        rows.append(f'<tr class="{cls}">{cells}</tr>')
    return f'<div class="scroll"><table><thead><tr>{header}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'


def delta(x):
    return f'<span class="{"bad" if x>0 else "good"}">{x:+.5f}</span>'


def rows(path):
    with (ROOT / path).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def method_table(summary):
    body = []
    for name, r in summary["methods"].items():
        col = [METHODS[name], f'{r["rps"]:.5f}', f'{r["within"]:.1%}']
        if "width" in r:
            col.extend(
                [
                    f'{r["covered"]*r["n"]:.0f}/{r["n"]}',
                    f'{r["width"]:.2f}',
                    f'{r["interval"]:.2f}',
                    f'{r["bounded_rps"]:.5f}',
                ]
            )
        else:
            col.extend(["—"] * 4)
        body.append(col)
    return table("方法|RPS ↓|平均基準機率|80% 涵蓋|寬度 pp|區間分數 ↓|非負 RPS ↓", body)


def direction_table(d):
    body = []
    for m in (
        "direct",
        "fixed",
        "history",
        "peer",
        "direct_rebased",
        "fixed_rebased",
        "history_rebased",
    ):
        r = d["methods"][m]
        body.append(
            [
                METHODS[m],
                f'{r["within"]:.1%}',
                f'{r["base_loss"]:.5f}',
                f'{r["direction_loss"]:.5f}',
                f'{r["rps"]:.5f}',
                f'{r["brier"]:.5f}',
            ]
        )
    return table("方法|基準機率|基準損失|方向損失|RPS ↓|條件 Brier ↓", body)


def issuer_table(panel, sc):
    body = []
    for k, v in sc.items():
        h, b = v["history"], v["fixed"]
        if h["panel"] != panel:
            continue
        diff = float(h["rps"]) - float(b["rps"])
        margin = 50 + min(0, 430 * diff)
        color = "#b54421" if diff > 0 else "#007c74"
        bar = f'<div class="axis"><span class="bar" style="margin-left:{margin:.3f}%;width:{430*abs(diff):.3f}%;background:{color}"></span></div>'
        body.append(
            [
                k.split("-")[0],
                f'{float(h["y"]):+.2f}',
                f'{float(h["sd"]):.2f}',
                f'{float(h["clip_mass"]):.1%}',
                f'{float(b["rps"]):.5f}',
                f'{float(h["rps"]):.5f}',
                delta(diff),
                bar,
            ]
        )
    return table(
        "公司|實際偏移 pp|歷史 σ|觸及下限|固定 RPS|歷史 RPS|差值|歷史較佳 ← 0 → 固定較佳",
        body,
    )


def archive_panel(fc, sc):
    body = []
    for key, run in fc.items():
        h, b = sc[key]["history"], sc[key]["fixed"]
        detail = run["fit"]
        sd = detail["sd"]
        corr = detail["corr"]
        body.append(
            [
                key,
                run["cutoff"],
                detail["n"],
                f'{detail["t"]:.2f}',
                *[f"{v:.2f}" for v in sd],
                *[f"{v:+.2f}" for v in (corr[0][1], corr[0][2], corr[1][2])],
                f'{float(h["y"]):+.2f}',
                delta(float(h["rps"]) - float(b["rps"])),
            ]
        )
    return table(
        "公司年度|訓練截止|n|t|σ A|σ B|σ 其餘|ρ AB|ρ A餘|ρ B餘|實際 pp|ΔRPS", body
    )


def links():
    names = {c.issuer: c for mod in PANELS.values() for c in sp.cases(mod.INPUT)}
    records = read(HISTORY)
    body = []
    for s, c in names.items():
        source = f'<a href="{escape(c.source)}">Q1</a>'
        mod = next(m for m in PANELS.values() if s in read(m.ROOT / "outcomes.json"))
        src = read(mod.ROOT / "outcomes.json")[s]["source"]
        q2 = f'<a href="{escape(src)}">Q2</a>'
        body.append([s, escape(c.A), escape(c.B), source, q2])
    summary = table("公司|A|B|FY26 輸入|FY26 結算", body)
    body = []
    for r in records:
        key = f'{r["issuer"]}-{r["fy"]}'
        form = f'<a href="{escape(r["url"])}">{key}</a>'
        idx = f'<a href="{escape(r["index"])}">{r["filed"]}</a>'
        nums = (
            [" / ".join(f"{v:g}" for v in r[f]) for f in ("T", "A", "B")]
            if "T" in r
            else [escape(r["excluded"]), "—", "—"]
        )
        body.append([form, idx, *nums])
    return (
        summary
        + """<details><summary>75 份 SEC 10-Q 及原始金額</summary><p class="note">點公司年度開啟報表，點申報日開啟索引。單位為百萬美元，每格依序為當期 Q2、上年 Q2、當期上半年、上年上半年。合併分部以相加後的數字顯示。</p>"""
        + table("報表|申報日|合併|A|B", body)
        + "</details>"
    )


def main():
    reports = read(ROOT / "summary.json")
    decomp = read(ROOT / "decomposition.json")
    fc = read(ROOT / "forecasts.json")
    sc = {}
    for r in rows("scores.csv"):
        sc.setdefault(r["key"], {})[r["method"]] = r
    transfer = reports["transfer"]
    primary = transfer["contrasts"]["rps"]
    a = decomp["transfer"]["methods"]
    share = (a["direct"]["base_loss"] - a["fixed"]["base_loss"]) / (
        a["direct"]["rps"] - a["fixed"]["rps"]
    )
    inside = reports["inside"]["contrasts"]["rps"]["case_delta"]
    outside = reports["outside"]["contrasts"]["rps"]["case_delta"]
    pivot = -outside / (inside - outside)
    mix = (
        reports["rolling"]["methods"]["fixed"]["base"]
        / reports["rolling"]["methods"]["fixed"]["n"]
    )
    briers = {
        m: mean(
            float(r["brier"])
            for r in rows("decomposition.csv")
            if r["panel"] == "transfer" and r["issuer"] != "NVDA" and r["method"] == m
        )
        for m in ("direct", "fixed", "history")
    }
    grouped = table(
        "回測分組|件數|固定 RPS|歷史 RPS|歷史 − 固定|歷史勝場",
        [
            [
                label,
                reports[k]["methods"]["fixed"]["n"],
                f'{reports[k]["methods"]["fixed"]["rps"]:.5f}',
                f'{reports[k]["methods"]["history"]["rps"]:.5f}',
                delta(reports[k]["contrasts"]["rps"]["case_delta"]),
                reports[k]["contrasts"]["rps"]["wins"],
            ]
            for k, label in (
                ("outside", "區外"),
                ("inside", "區內"),
                ("rolling", "全部"),
            )
        ],
    )
    brief = table(
        "條件方向 Brier ↓|直接生成|固定|歷史",
        [
            [label, *[f'{d[m]["brier"]:.5f}' for m in ("direct", "fixed", "history")]]
            for label, d in [
                ("主要 8 家", a),
                (
                    "其中排除 NVDA 的 7 家",
                    {m: dict(brier=v) for m, v in briers.items()},
                ),
                ("另一組 7 家", decomp["development"]["methods"]),
            ]
        ],
    )
    page = f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hypogen ｜ 歷史波動能提高財報假說的方向判斷嗎？</title><style>{CSS}</style></head><body>
<header><div><span class="tag">HYPOGEN　 /　研究紀錄　•　2026.12.14</span>
<h1>歷史波動能幫助判斷營收方向嗎？</h1>
<p>這一輪沒有穩定改善。歷史模型給出更寬的區間，讓更多實際值落在範圍內，但也把部分有用的方向訊號推回接近五五波。保留固定波動作對照，暫不更換預設值。</p></div></header>
<main><nav><a href="#main">8 家主比較</a><a href="#direction">方向拆解</a><a href="#mix">35 案回測</a><a href="#other">另 7 家</a><a href="#method">估計方法</a><a href="#data">資料與來源</a></nav>
<div class="cards"><article>主要 RPS 差值<strong class="bad">{primary["delta"]:+.5f}</strong><small>歷史減固定，負數較佳</small></article>
<article>80% 區間涵蓋<strong>4/8 → 7/8</strong><small>平均寬度由 10.55 增至 59.56 pp</small></article>
<article>方向與兩項金額都命中<strong>0/8 → 0/8</strong><small>已給定正確營收區間後的首選劇本</small></article></div>
<section id="main"><h2>01　換掉固定波動後，平均分數變差</h2>
<p>同一批 FY2026 Q2 財報、同一批 gpt-6.2-astra 原稿。保留模型對三項業務的中位數，將固定的 5 個百分點標準差及 0.35 相關係數換成由歷史資料估計的矩陣。營收偏移超過 ±1 個百分點才算離開基準區。下文 pp 均代表百分點。</p>
{method_table(transfer)}
<p>歷史版逐家公司 5 勝 3 負。配對雙尾符號翻轉 p = {primary["two_sided_flip"]:.3f}，按公司重抽 95% 區間為 [{primary["ci95"][0]:+.5f}, {primary["ci95"][1]:+.5f}]。樣本少，且同行可能一起受景氣衝擊。所有分析都使用已知結果做回溯驗證。</p>
<h3>單一公司的影響有多大？</h3>{issuer_table("transfer",sc)}
<p>以 NVIDIA 為例，資料中心 FY2024 和 FY2025 的 Q2 年增率相對 Q1 分別變動 +156.99 和 −272.18 pp。把這種振幅帶入 FY2026 的權重，歷史版合併標準差達 110.32 pp。排除這一例，主比較的 RPS 差由 +0.01272 變為 −0.00054。主表保留全數公司。</p>
<div class="panel"><b>非負營收是重要的敏感度檢查。</b>「觸及下限」代表模擬中至少一項業務本來會出現負營收的比例。AMD 的其餘項歷史變動曾達 +911.11 pp，觸及下限達 38.9%。逐項將營收限制在零以上後，歷史及固定 RPS 分別為 0.24042、0.24050，差距接近零。這項數值檢查不足以宣稱歷史版勝出。</div>
<p class="note">主欄採未截斷高斯解析解。非負欄使用成對 Sobol 模擬。直接生成採模型原報機率，沒有數值區間。無收縮與權重 5 為穩定化敏感度。限制極端值採 ±3t，這項分析在看過歷史分項後加入。</p>
<h3>原有假說能對上哪一部分財報？</h3>
<p>固定版與歷史版在給定正確立場後，首選同時答對 A、B 方向均為 4/8，直接生成為 1/8。再要求兩項金額都在原先寫下的範圍內，兩個量化版均為 0/8。連營收區也要預先猜中時，兩個量化版的方向得分都是 3/8，並列各分一半。舊版模擬把極小誤差算作勝負，原報的 2/8 仍保留在舊檔。</p>
</section>
<section id="direction"><h2>02　把基準區機率和多空方向分開</h2>
<p>直接生成平均給基準區 43.4% 的機率，這 8 家卻都在區外。固定版相對直接生成的 RPS 降幅有 <b>{share:.1%}</b> 來自基準區這一項。歷史版雖然總分優於直接生成，方向損失卻從 0.24349 升至 0.24788。</p>
{direction_table(decomp["transfer"])}
<p class="note">事後診斷。統一基準率時，用其他公司在截止日可用的歷史資料估計區內比例 (區內筆數 + 0.5)/(總筆數 + 1)，保留原本區外的多空比。這項控制有助於檢查直接生成若同樣做校準，原有差距還剩多少。</p>
<h3>只問已經離開基準區時，往上或往下？</h3>
{brief}
<p>以 P(上行｜區外) 計算二元 Brier 分數，猜五五波為 0.25。固定版在主組的 0.22778 優於直接生成的 0.23764，但雙尾 p = 0.906。移除 NVIDIA 後次序翻轉。歷史版在主組與另一組的方向分數都較直接生成差。</p>
<details><summary>分數如何拆解</summary>
<p>令 b 為模型給基準區的機率，d 為上行機率減下行機率，實際方向 y 依下、平、上為 −1、0、1。三區標準化排序機率分數恰好等於兩項平方損失之和。</p>
<p><code>RPS = (b − 𝟙[y=0])² / 4 + (d − y)² / 4</code></p>
<p>第二項仍受分配給區外的總機率影響，因此另外計算條件 Brier。它只評量實際在區外的案例，無法取代整體評分。</p></details></section>
<section id="mix"><h2>03　為何贏了 31 案，平均仍然落後？</h2>
<p>FY2023–2025 有 13 家公司共 35 個季度，符合至少兩筆可比歷史的條件。這次將三項中位數設為零，以隔離不確定性估計的作用。對稱模型無法押多空，兩版只在基準區機率上有差別。</p>
{grouped}
<p>區內一次的平均損失約為區外一次收益的 {abs(inside/outside):.1f} 倍。依公司等權，歷史減固定為 +0.00203，13 家公司分群的雙尾 p = 0.929。表中按季度等權。分組使用結果，不能當成事前挑選模型的規則。</p>
<div class="panel"><b>試算不同的基準區比例</b>
<p>固定兩組的平均差值，只改變混合比例。當區內比例約為 {pivot:.1%} 時，兩法打平。這個交點來自 4 筆區內紀錄，不能外推成通用門檻。</p>
<svg viewBox="0 0 660 174" width="100%" role="img" aria-label="基準區占比每提高十個百分點，歷史減固定的 RPS 差距升高約 0.0071。橫軸顯示區內占比零至三成。">
<rect x="70" y="16" width="551" height="80" fill="#f7e6dc"/><rect x="70" y="96" width="551" height="40" fill="#d4eee7"/>
<path d="M70 16V136H621M70 96H621" fill="none" stroke="#829498"/>
<g font-size="14" fill="#405968"><text x="10" y="21">+0.016</text><text x="45" y="101">0</text><text x="10" y="138">−0.008</text>
<text x="66" y="156">0%</text><text x="242" y="156">10%</text><text x="428" y="156">20%</text><text x="601" y="156">30%</text>
<text x="86" y="38" fill="#984b25">固定較佳</text><text x="540" y="121" fill="#006d65">歷史較佳</text></g>
<line x1="{70+pivot*551/.3:.2f}" y1="16" x2="{70+pivot*551/.3:.2f}" y2="136" stroke="#526675" stroke-dasharray="5 4"/>
<line x1="70" y1="{96-outside*5000:.2f}" x2="621" y2="{96-(outside*.7+inside*.3)*5000:.2f}" stroke="#19384a" stroke-width="3"/>
<circle id="indicator" cx="{70+mix*551/.3:.2f}" cy="{96-(outside*(1-mix)+inside*mix)*5000:.2f}" r="7" fill="#007b84" stroke="white" stroke-width="2"/>
</svg><div class="range"><label>假設區內占比 <span id="pct">{mix:.2%}</span><input id="mixrate" type="range" min="0" max="30" step="0.01" value="{mix*100:.2f}"></label>
<output id="diff" aria-live="polite">ΔRPS +0.00081</output></div>
<button id="reset" type="button">回到本次樣本 4/35</button></div>
<details><summary>展開回測的全部模型與區間分數</summary>{method_table(reports["rolling"])}</details></section>
<section id="other"><h2>04　另一組 7 家開發樣本</h2>
<p>這組公司先前用來設計固定波動法，單獨呈現。歷史版平均 RPS 小幅改善，但區間分數變差，條件方向 Brier 仍落後直接生成。</p>
{method_table(reports["development"])}{issuer_table("development",sc)}
<details><summary>基準機率與方向拆解</summary>{direction_table(decomp["development"])}</details></section>
"""

    page += f"""<section id="method"><h2>05　如何由報表估計波動和相關性</h2>
<p>每份申報取合併、A、B 三項。合併扣掉 A、B 為其餘項。半年累計減當季還原 Q1。對每項計算年增率的季度變動，三項組成一個向量 x。</p>
<p><code>x = 100 × (Q2 / 上年 Q2 − Q1 / 上年 Q1)</code></p>
<p>同公司只採更早財年、已在截止日前披露且分部連續可比的 n 筆資料。其他公司可用分項的 |x| 中位數除以 0.67448975，得到共同尺度 t。以延續成長為零點，加入相當於兩筆的共同尺度。</p>
<p><code>Σ = (∑ xᵢxᵢᵀ + 2t²I) / (n + 2)</code></p>
<p>這是以零為中心的正則化二階矩。沒有另估歷史平均，也沒有足夠樣本直接估計模型預測殘差。相關係數由矩陣的非對角元素除以兩個標準差得到，可能受共同趨勢影響。MSFT 與 KO 各只有一筆同口徑資料，先驗占三分之二。</p>
<p>各業務占上年 Q2 合併營收的比重為 w，模型中位數為 μ。合併偏移的平均為 wᵀμ，變異為 wᵀΣw。用常態分布積分得三區機率。80% 區間分數等於寬度加上實際值離區間的距離乘 10。區間寬度及分數均以 pp 計。</p>
<p>65,536 組 Sobol 抽樣生成合併三區與 A、B 各三方向的 27 個狀態。方向門檻各為上年合併營收的 0.25%。在同一立場既有候選中按機率重排，保留未涵蓋狀態的機率。未改寫原因、門檻或金額。</p>
<details><summary>展開 50 案的波動、三組相關係數與截止日</summary>{archive_panel(fc,sc)}</details>
<h3>評估限制</h3>
<p>15 個 FY2026 結果在本次研究前已知。歷史回測取季末往前 90 日作訓練截止，權重使用上一年度申報原值。可比性篩檢、Q1 還原與結算用了後來的半年報，無法當作當時已封存的即時預測。樣本為特定公司，模型可能曾經看過歷史財報。這裡沒有新模型呼叫、新一輪盲評、因果驗證或交易回測。</p></section>
<section id="data"><h2>06　分部與來源</h2>
<p>75 份 Q2 申報有 71 份可形成變動向量。另 4 份無法重建指定分部。相鄰申報對上年 Q2 或半年比較數有任何一項差逾 100 萬美元時重新起算，涉及 MSFT FY23 與 FY25、IBM FY24、KO FY25。歷史口徑仍可供同口徑年份及其他公司的尺度估計使用。PEP 舊制合併 FLNA 和 QFNA，AMD 合併 Client 和 Gaming。</p>
{links()}</section>
<footer>Hypogen Event Research　·　2026-12-14　·　資料來源為公司申報、投資人關係資料與封存模型回覆。所有分數均為本次重算。</footer></main>
<script>
const rate=document.getElementById("mixrate"), output=document.getElementById("diff");
function calculate(){{
 const q=rate.valueAsNumber/100, d=q*{inside}+(1-q)*({outside});
 document.getElementById("pct").textContent=(q*100).toFixed(2)+"%";
 output.textContent="ΔRPS "+(d>0?"+":"")+d.toFixed(5)+"　"+(Math.abs(d)<.000005?"兩者打平":d<0?"歷史較佳":"固定較佳");
 document.getElementById("indicator").setAttribute("cx",70+q*551/.3);
 document.getElementById("indicator").setAttribute("cy",96-d*5000);
 output.className=d<0?"good":"bad";
}}
rate.addEventListener("input",calculate);
document.getElementById("reset").onclick=()=>{{rate.value=rate.defaultValue;calculate()}};
calculate();
</script></body></html>"""
    (ROOT / "report.html").write_text(page + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
