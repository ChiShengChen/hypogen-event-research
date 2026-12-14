"""Offline financial hypothesis cards with side-by-side forecasts, tests and SEC links."""

from html import escape
from research import airline_generation as gen, airline_evaluation as ev
from research.airline_scenarios import thresholds
from research.historical_report import CSS, table
from research.statement_evaluation import read

ROOT = gen.ROOT
LABELS = {
    "direct": "直接生成",
    "direct_closed": "直接生成＋公式",
    "economic_raw": "機制提示原值",
    "economic": "機制提示＋公式",
    "carry": "延續基準",
    "prior": "上年同期",
    "special": "調整特殊費用",
}
TERMS = dict(
    price="客運收益",
    traffic="旅客里程",
    other="其他營收",
    unit_cost="單位費用",
    capacity_cost="運能費用",
)
ZONES = dict(bull="高", base="平", bear="低")


def count(v, n):
    return f"{v*n:g}/{n}"


def main_table(group):
    body = []
    for m, r in group["methods"].items():
        n = r["n"]
        body.append(
            [
                LABELS[m],
                *[f"{r[k]:.4f}" for k in ("total_brier", "op_brier")],
                *[f"{r[k]:.2f}" for k in ("total_abs_pp", "op_abs_pp")],
                *[
                    count(r[k], n)
                    for k in ("directions", "joint", "leader", "mechanism_joint")
                ],
            ]
        )
    return table(
        "方法|營收 Brier ↓|利益 Brier ↓|營收誤差|利益誤差|雙方向|方向＋金額|主因及正負|三項全中",
        body,
    )


def sensitivity(results):
    rows = []
    labels = {
        "all": "全樣本",
        "2024": "2024",
        "2025": "2025",
        "exclude_ALK_2025": "排除 ALK 2025",
        "exclude_ALGT": "排除 ALGT",
    }
    for g, label in labels.items():
        for m in ("direct", "economic"):
            r = results[g]["methods"][m]
            rows.append(
                [
                    label + " · " + LABELS[m],
                    r["n"],
                    f'{r["total_brier"]:.4f}',
                    f'{r["op_brier"]:.4f}',
                    *[count(r[k], r["n"]) for k in ("tight", "joint", "wide")],
                ]
            )
    return table("組別|件數|營收 Brier ↓|利益 Brier ↓|2% / 1%|3% / 2%|4% / 3%", rows)


def bar(v, peak):
    w = 49 * abs(v) / peak
    start = 50 if v >= 0 else 50 - w
    color = "#00796d" if v >= 0 else "#ad4d2d"
    return f'<div class="axis"><span class="bar" style="margin-left:{start:.3f}%;width:{w:.3f}%;background:{color}"></span></div>'


def verdict(r):
    if not r["valid"]:
        return "無效"
    if r["joint"]:
        return "方向和金額皆中"
    if r["directions"]:
        return "方向皆中，金額未過"
    return "方向未過"


def card(c, o, forecasts, ans):
    s = c["issuer"]
    year = c["year"]
    labels = ev.labels(c, o)
    ref = labels["base"]
    actual = labels["data"]
    observed = labels["implied"]
    d = labels["denom"]
    metrics = {}
    breakdown = {}
    body = []
    for m in ev.METHODS:
        f = forecasts[m]["first"]
        r, t = ev.assess(labels, f)
        metrics[m] = r
        breakdown[m] = t
        if r["valid"]:
            body.append(
                [
                    LABELS[m],
                    f'{f["total"]["amount"]:,.2f}',
                    ZONES[r["total_direction"]],
                    f'{f["op"]["amount"]:,.2f}',
                    ZONES[r["op_direction"]],
                    f'{r["total_abs_pp"]:.2f}',
                    f'{r["op_abs_pp"]:.2f}',
                    verdict(r),
                ]
            )
    r = metrics["economic"]
    body.insert(
        0,
        [
            "實際",
            f'{actual["total"]:,.2f}',
            ZONES[r["total_actual"]],
            f'{actual["op"]:,.2f}',
            ZONES[r["op_actual"]],
            "—",
            "—",
            "—",
        ],
    )
    a = table("首選|營收|方向|營業利益|方向|營收誤差|利益誤差|判定", body)
    b = ""
    if r["valid"]:
        terms = breakdown["economic"]
        real = labels["realized"]
        peak = max(1, *[abs(x) for x in [*terms.values(), *real.values()]])
        b = table(
            "營業利益貢獻|機制預測|減少 ← 0 → 增加|實際|減少 ← 0 → 增加",
            [
                [
                    TERMS[k],
                    f"{terms[k]:+,.2f}",
                    bar(terms[k], peak),
                    f"{real[k]:+,.2f}",
                    bar(real[k], peak),
                ]
                for k in ev.TERMS
            ],
        )
        path = forecasts["economic"]["first"]
        th = thresholds(c, path)
        v = path["implied"]
        b += f"""<div class="panel"><b>可以推翻這個預測的數字</b>
        <p>按首選預測的 {v["rpm"]:,.1f} 百萬旅客英里和其他營收，客運每旅客英里收益低於 {th["-1"]["yield_c_for_R"]:.3f} 美分，營收會落在下界以下，高於 {th["1"]["yield_c_for_R"]:.3f} 美分則超過上界。</p>
        <p>按預測營收及運能，每座位英里合併費用高於 {th["-1"]["casm_c_for_O"]:.3f} 美分，營業利益會低於下界，低於 {th["1"]["casm_c_for_O"]:.3f} 美分則超過上界。損益兩平為 {th["break_even"]:.3f} 美分。</p>
        <small>每次只變一個條件。若運量和成本同時改變，需代入完整公式重新計算。</small></div>"""
        b += table(
            "業務量|延續基準|首選預測|實際",
            [
                [name, *[f"{row[k]:,.3f}" for row in (ref, v, observed)]]
                for k, name in [
                    ("yield_c", "客運收益（美分）"),
                    ("rpm", "旅客里程（百萬）"),
                    ("asm", "座位里程（百萬）"),
                    ("load_pct", "載客率（%）"),
                    ("casm_c", "單位費用（美分）"),
                    ("other", "其他營收（百萬美元）"),
                ]
            ],
        )
    text = ""
    for prompt, rank in (
        ("economic", "first"),
        ("economic", "rival"),
        ("direct", "first"),
        ("direct", "rival"),
    ):
        raw = ans[prompt][rank]
        name = ("機制提示" if prompt == "economic" else "直接生成") + (
            "首選" if rank == "first" else "競爭解釋"
        )
        text += f'<h4>{name}</h4><p>{escape(raw["mechanism"])}</p><p class="note">原文反證　{escape(raw["falsifier"])}</p>'
    refs = "　".join(
        f'<a href="{escape(src["url"])}">{label} · {src["reported"]}</a>'
        for label, src in [
            ("同期基準", c["prior_source"]),
            ("第一季", c["q1_source"]),
            ("第二季實績", o["source"]),
        ]
    )
    return f"""<details class="case" data-y="{year}" data-s="{s}" data-hit="{int(r["joint"])}"><summary>{s}　{year} Q2　｜　{verdict(r)}</summary>
    <p>首選指機制提示經公式加總的版本。金額為百萬美元，誤差以去年同期營收 {d:,.2f} 百萬美元為分母、單位為百分點。多空門檻為參照額加減 {d*.01:.2f} 百萬美元。</p>
    {a}{b}<details><summary>兩組的首選與競爭假說原文</summary>{text}</details>
    <p class="note">SEC 10-Q　{refs}</p></details>"""


FILTER = (
    """<div id="filters">
<label>年度 <select id="year"><option value="">全部</option><option>2024</option><option>2025</option></select></label>
<label>公司 <select id="issuer"><option value="">全部</option>"""
    + "".join(f"<option>{s}</option>" for s in gen.ISSUERS)
    + """</select></label>
<label>機制首選 <select id="hit"><option value="">全部結果</option><option value="1">方向及金額命中</option><option value="0">未同時命中</option></select></label>
<button id="expand">展開篩選結果</button> <output id="count"></output>
</div>"""
)
SCRIPT = """<script>
const el=id=>document.getElementById(id), cases=[...document.querySelectorAll('details.case')];
function show(){
 let n=0;
 for (let d of cases){
   let select=[['year','y'],['issuer','s'],['hit','hit']];
   d.hidden=select.some(([x,y])=>el(x).value && el(x).value!==d.dataset[y]);
   if (!d.hidden)n++;
 }
 el('count').textContent=n+' 案';
}
for (let k of ['year','issuer','hit'])el(k).onchange=show;
el('expand').onclick=()=>{
 let selected=cases.filter(d=>!d.hidden);
 let opening=selected.some(d=>!d.open);
 for(let d of selected)d.open=opening;
 el('expand').textContent=opening?'收合篩選結果':'展開篩選結果';
};
show();
</script>"""


def details():
    cases = []
    for year in gen.YEARS:
        folder = ROOT / str(year)
        ans = read(folder / "answers.json")
        forecasts = read(folder / "predictions.json")
        for c, o in zip(gen.inputs(year), ev.actuals(year), strict=True):
            s = c["issuer"]
            cases.append(card(c, o, forecasts[s], ans[s]))
    return "".join(cases)


def diagnostic_table(audit):
    rows = []
    for m, name in [
        ("direct", "直接生成"),
        ("economic", "機制提示＋公式"),
        ("prior", "上年同期"),
        ("always_bear", "永遠低於基準"),
    ]:
        rows.append(
            [
                name,
                *[
                    v
                    for k in ("total", "op")
                    for v in (
                        f'{audit[k][m]["correct"]:g}/{audit[k]["outside"]}',
                        f'{audit[k][m]["brier"]:.4f}',
                    )
                ],
            ]
        )
    return table("方法|營收方向|營收 Brier|利益方向|利益 Brier", rows)


def twin_table(data):
    rows = []
    for kind, name in [("all", "合計"), ("revenue", "客運收入"), ("cost", "營業費用")]:
        for m, label in (
            ("direct", "直接"),
            ("economic", "給逆推順序"),
            ("solver", "公式解"),
        ):
            v = data[kind][m]
            rows.append(
                [
                    name + " · " + label,
                    f'{v["sides"]}/{2*v["n"]}',
                    f'{v["pair_ok"]}/{v["n"]}',
                    f'{v["both"]}/{v["n"]}',
                    v["same"],
                    v["reversed"],
                ]
            )
    return table("合成題|單側主因|雙側主因|雙側主因及金額|兩側同答|兩側皆反", rows)


def precision_table(data):
    body = []
    for r in data["rows"]:
        label = (
            "隱藏"
            if r["step_pp"] == "hidden"
            else ("完整" if not r["step_pp"] else f'{r["step_pp"]:g} pp')
        )
        n = r["certified"]
        body.append(
            [
                label,
                f'{n}/{r["worlds"]}',
                f'<div style="width:160px;background:#d8e5e9"><div style="height:12px;background:#007a73;width:{n*100/r["worlds"]:.4f}%"></div></div>',
                f'{r["paired_oracle"]:.1%}',
            ]
        )
    return table(
        "載客率捨入單位|主因可確定|確定比例|已知兩個候選世界的正確率上限", body
    )


def rounded_table():
    r = read(ROOT / "twins" / "rounded" / "results.json")
    body = []
    for m, name in (("direct", "直接判斷"), ("boundary", "提供分界公式")):
        v = r["all"][m]
        body.append(
            [
                name,
                f'{v["correct"]}/{v["n"]}',
                f'{v["clear_correct"]}/{v["clear"]}',
                f'{v["forced"]}/{v["unclear"]}',
                f'{v["overabstain"]}/{v["clear"]}',
                f'{v["abstain"]}/{v["n"]}',
            ]
        )
    body.append(["一律不判", "24/64", "0/40", "0/24", "40/40", "64/64"])
    return table(
        "整數載客率|三分類正確|可判時主因正確|不可判卻單選 ↓|可判卻拒答 ↓|總拒答", body
    )


def main():
    r = read(ROOT / "results.json")
    audit = read(ROOT / "direction_audit.json")
    t = read(ROOT / "twins" / "results.json")
    prec = read(ROOT / "twins" / "precision.json")
    ab = r["all"]["comparisons"]["economic-vs-direct"]
    masks = precision_table(prec)
    styles = CSS + """
    h4{margin:16px 0 4px}h4+p{margin-top:0}
    #filters{display:flex;align-items:center;gap:10px 16px;flex-wrap:wrap;margin:16px 0}
    select,button{font:inherit;padding:6px;border:1px solid #b6c8cf;background:#f3f9f9;border-radius:6px;color:#113746;cursor:pointer}
    details.case{border-top:1px solid #d9e5e4;padding:12px 0;margin:0}details.case>summary{font-weight:700}
    tr:hover td{background:#e4f7f3}
    td:first-child{font-weight:550}.small{font-size:.88em}
    @media print{#filters{display:none}}
    """
    page = f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Hypogen ｜ 猜中財報，能否辨認背後的經濟機制？</title><style>{styles}</style></head><body>
    <header><div><span class="tag">HYPOGEN　 /　2026.12.14　 /　財報假說實驗</span>
    <h1>猜中財報，能否辨認背後的經濟機制？</h1>
    <p>8 家航空公司，兩年第二季。採用單位經濟提示後，有 7 案同時答對營收、營業利益的方向與金額。最大的限制是營收區外全都偏低，單靠偏空也能得到很高的方向分數。</p></div></header>
    <main><nav><a href="#real">真實財報</a><a href="#direction">方向對照</a><a href="#cards">逐案查核</a><a href="#twins">同額雙情境</a><a href="#math">可辨識性</a><a href="#paper">投稿判斷</a></nav>
    <div class="cards"><article>營收及利益方向皆中<strong>5 → 10 / 16</strong><small>定義為高於、落在或低於基準區</small></article>
    <article>方向與金額皆中<strong>2 → 7 / 16</strong><small>兩組使用相同容許誤差</small></article>
    <article>最大會計貢獻與符號皆中<strong>7 → 11 / 16</strong><small>以五項貢獻的絕對值判定</small></article></div>
    <section id="real"><h2>01　將每條首選假說換成可核對的金額</h2>
    <p>直接組與機制組各用同一個 gpt-6.2-astra 生成首選和競爭解釋。輸入僅含本年與上年第一季、上年第二季及依此計算的參照，不給公司名與年度。每年各 16 份回答都在擷取該年第二季實績前封存。兩組皆知道會計公式和評分規則。機制組另要求比較季節性、價格與運量抵銷、單位成本與逆轉門檻。</p>
    {main_table(r["all"])}
    <p class="note">Brier 越低越好，只計實際偏離基準區的案例。營收與利益誤差均為絕對金額誤差除以上年同期營收，單位百分點。共同命中要求營收及營業利益的方向同時判對，誤差分別不超過 3 及 2 個百分點。主因指分解中最大一項及正負號。三項全中再加上主因命中，無法證明經濟因果。上年同期對照直接使用上年同季數字。</p>
    <div class="panel"><b>主要改善出現在模型選擇的分項數字。</b> 將模型原報營收及營業利益換成按分項重算的金額，直接組與機制組的共同命中數都沒變。機制組多命中 5 案，來自 JetBlue、Alaska Air、Frontier 三家公司。每次只抽一次回答，尚未排除抽樣差異。</div>
    <h3>門檻與公司口徑的敏感度</h3>{sensitivity(r)}
    <p>排除 2025 年 Alaska Air 併入 Hawaiian 後的比較，機制版仍為 6/15，直接版為 2/15。Allegiant 使用定期客運里程及座位里程，費用含其他業務。JetBlue 2023 Q2 燃油費用在當期及翌年報表的比較數不同，原始輸入保留當期版本，總費用和營業利益未改動。</p>
    <p>配對推論先計每家公司內的平均差。機制減直接的營收區外 Brier 差為 {ab["total_brier"]["delta"]:+.4f}，雙尾符號翻轉 p = {ab["total_brier"]["two_sided_flip"]:.4f}，Holm 調整後 p = {ab["total_brier"]["holm"]:.4f}。共同命中率差為 {ab["joint"]["delta"]:+.2%}，原始及調整後 p 均為 0.25。表列分數按事件等權，區外樣本數不同時與公司等權的差有別。只有 8 個公司群，還有共同行業衝擊。</p>
    <p>競爭解釋至少改變一項方向的案件，直接組為 15/16，機制組為 12/16。首選提高的同時，第二條路徑有時只改變金額，須繼續檢查假說多樣性。</p></section>
    <section id="direction"><h2>02　方向對照揭露樣本偏向</h2>
    <p>以第一季同比變動延續至上年第二季作為參照，差額超過上年第二季營收的 ±1% 才離開基準區。營收低、平、高分別為 12、4、0 案，營業利益為 13、2、1 案。下表在區外判斷高低，另列看過結果後加入的單邊壓力測試。</p>
    {diagnostic_table(audit)}
    <p>永遠猜低的分數代表這批資料的偏向。不能拿它當未來預測準確度。營收樣本沒有高於基準的例子，因此無法計算兩側平均正確率。營業利益上行只有一例，也不適合外推。</p>
    <details><summary>兩組如何統一機率校準與參照</summary>
    <p>不改動舊版固定波動。新實驗將客運與其他收入的上年同期占比記作 w，σ = 5√(0.35 + 0.65∑w²)。同案同一 σ，基準機率 b = 2Φ(1/σ) − 1。營收與營業利益分開計算預測偏移 m，單位為上年同期營收的百分點。</p>
    <p>令 Z 服從 N(m, σ²)，以 q = P(Z &gt; 1) / P(|Z| &gt; 1) 衡量區外上行機率。三區機率為 ((1−b)(1−q), b, (1−b)q)。用此共同映射排除一組單獨縮放區間的優勢。它是統一尺度，沒有從測試資料學校準器。</p>
    <p>令客運收益 P、單位費用 C 以美分計，運能 A、里程 Q 以百萬英里計，載客率 L 以百分數計。Q = AL/100，總營收 R = PQ/100 + X，營業利益 O = R − CA/100。對 P、A、L、C、X 各延續第一季同比趨勢，L 上限 100。另列扣掉第一季獨立揭露特殊營業費用後的對照。</p>
    <p>營業利益相對參照的五項貢獻為客運收益變動乘平均里程、里程變動乘平均收益、其他營收變動、單位費用變動乘負的平均運能、運能變動乘負的平均單位費用。乘積均換回百萬美元。交互項均分。旅客每英里收入會受航線及旅客組合影響，單位費用也含特殊項目。</p></details></section>
    <section id="cards"><h2>03　逐案對讀原文與申報</h2>
    <p>先看 AAL 2024、JBLU 2024，再看 ALGT 2025。最後一例雖判對費用拖累，但把營業虧損預測成獲利。每案可展開兩組原文和 10-Q 連結。藍綠代表正貢獻，橘色代表負貢獻。</p>
    {FILTER}{details()}</section>
    <section id="twins"><h2>04　同樣的總額，可以有相反的主導因子</h2>
    <p>這項後續測試另建 32 對合成情境。每對共享營收、費用及營業利益，只有載客率不同，兩個主導因子對調。收入題要區分收益與旅客量，費用題要區分單位成本與運能。兩側分批，每側只能看到自己的數字。每種題型均有增減兩個方向。這是歸因題，不是新增的真實預測樣本。</p>
    {twin_table(t)}
    <p class="note">單側按 64 個世界計。雙側要求兩個對應世界都答對。金額要求四個貢獻估計的絕對誤差各不超過當題總變動絕對值的 15%。逆推組取得明示的運算順序。公式解用同一組可見數字。其他數字全部相同時，隱藏載客率的確定性逐題方法每對最多猜中一側。這個界限來自設計，並非實測模型表現。</p>
    <p><b>完整訊號下，兩組模型和直接公式都拿到 32/32。</b> 這套題只夠核對資料與公式，沒有區分兩種提示的能力。</p><p>以 8 家公司的配對差進行描述性檢查，雙側主因差 {t["pair_ok"]["delta"]:+.1%}，p = {t["pair_ok"]["two_sided_flip"]:.4f}。雙側主因及金額差 {t["both"]["delta"]:+.1%}，p = {t["both"]["two_sided_flip"]:.4f}。同一批次共享上下文，兩筆試題不是獨立觀測。</p>
    </section>
    <section id="math"><h2>05　揭露精度決定能否辨認主因</h2>
    <p>設基期乘積金額為 U，兩因子變成原值的 x 和 y 倍，總額倍數 g = xy。按中點分解，兩項貢獻之和為 U(g−1)，之差為 U(x−y)。因此絕對貢獻相等的分界為 x = y = √g，前提是總額有變動，且兩因子為正。</p>
    <p>在固定運能的客運題，臨界載客率是原載客率乘 √g。在固定里程的費用題，臨界載客率是原載客率除以 √g。將觀測捨入後，只有在整個可能區間都位於臨界值同一側時才給出確定答案。</p>
    {masks}
    <p class="note">這是解析敏感度試算，未讓模型重跑每一檔精度。上限假設事前知道每對僅有兩個候選世界及其等權分布，按觀測值分組取最多數標籤。區間判定允許所有與捨入數字相符的連續值，條件更嚴。遮罩與捨入指合成題本期載客率，基期資料保持不變。</p>
    <h3>整數載客率下，模型知道何時應該保留兩種解釋嗎？</h3>
    <p>看過上述敏感度後，再用相同案例獨立重跑整數載客率。兩組只看到整數與 ±0.5 個百分點的容許範圍。這次接受區間中的任意連續真值，選項為第一因子、第二因子或證據不足。邊界組額外取得臨界值的公式，代表明確給規則的輔助效應。</p>
    {rounded_table()}
    <p class="note">直接組和公式組都辨認出 40 個可判主因，並在 24 個資訊不足的世界拒答，沒有顯示公式提示的額外效益。這一輪用了相同的 64 個合成世界。結果不能當成新公司或無提示泛化的證據。</p></section>
    <section id="paper"><h2>06　距離 ICML 主會還有什麼缺口？</h2>
    <p>目前是單一模型、單一產業的小型先導研究。優先檢驗「當資訊足以辨認機制時，模型能否利用它；當資訊不足時，是否知道應該保留多個假說」。比較能區分資訊不足、判斷失準與算術錯誤的評估方法。</p>
    <p><a href="https://arxiv.org/abs/2610.38293">EPSBench</a> 已用共用計算器評估財報分項預測。<a href="https://proceedings.mlr.press/v267/huang25n.html">POPPER</a> 已研究可反駁假說的自動檢驗。<a href="https://icml.cc/Conferences/2027/ContributionTypes">ICML 2027 官方貢獻類型</a> 包含評估方法。下一步須在未見產業及模型上檢驗可辨識性和真實預測表現的關係，明確控制方向分布、模型記憶、調用成本和資料時點。</p>
    </section><footer>Hypogen Event Research　 /　回溯研究，無投資報酬推論。模型可能識別歷史數字，本地雜湊未經第三方時間認證。每季原始資料由 SEC 10-Q 轉錄。所有營運機制結論受分解方式與資料範圍限制。</footer></main>
    {SCRIPT}</body></html>"""
    (ROOT / "report.html").write_text(page + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
