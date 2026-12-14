"""Build an offline, client-side-script-free Chinese report with both generators and all ballots."""

from html import escape
import json
import csv
from pathlib import Path
from astra_experiment.score import ROOT as R
from astra_experiment.run import GENERATORS, PANEL
from research.identification import ARMS, STANCES


def read(path):
    return json.loads((R / path).read_text(encoding="utf8"))


def table(headers, rows):
    head = "".join(f"<th>{x}</th>" for x in headers)
    body = "".join("<tr>" + "".join(f"<td>{x}</td>" for x in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def sign(s):
    return " ".join({"up": "↑", "down": "↓", "flat": "→"}[x] for x in s)


def name(m):
    return {"direct": "直接生成", "contrast": "＋ Hypogen", "tie": "平手"}[m]


def sym(v):
    return "✓" if v else "·"


lab = dict(bull="多方", base="基準", bear="空方", wait="觀望")
A = read("answers.json")
O = read("outcomes.json")
S = read("summary.json")
P = read("plan.json")
C = {v["issuer"]: v for v in P["cases"]}
F = {g: read(g + "/checked.json") for g in GENERATORS}
E = {
    g: {(v["issuer"], v["method"]): v for v in read(g + "/events.json")["rows"]}
    for g in GENERATORS
}
B = {
    g: {
        (v["issuer"], v["judge"]): v
        for v in csv.DictReader((R / g / "ballots.csv").open())
    }
    for g in GENERATORS
}


def first(g, k, m):
    r = E[g][k, m]
    paths = A[g][k][m][r["stance"]]["paths"]
    return (sign([paths[0]["A"], paths[0]["B"]]) if paths else "缺") + (
        " ✓" if r["first_hit"] else ""
    )


def showpath(p, i):
    fields = [
        ("線索", "quote"),
        ("條件", "condition"),
        ("機制", "mechanism"),
        ("推翻", "overturn"),
        ("其他解釋", "confound"),
    ]
    bits = "".join(f"<dt>{n}</dt><dd>{escape(p[x])}</dd>" for n, x in fields)
    return f'<section><strong>劇本 {i}　主因 {p["focus"]}　{sign([p["A"], p["B"]])}</strong><dl>{bits}</dl></section>'


def showarm(g, k, m, s):
    q = A[g][k][m][s]
    passed = F[g][k][m][s]
    tags = "　".join(
        f"{n} {sym(passed[x])}"
        for n, x in [
            ("結構", "structural"),
            ("Sol", "Sol"),
            ("Luna", "Luna"),
            ("嚴格", "strict"),
        ]
    )
    gap = f'<p class="gap">留缺說明　{escape(q["gap"])}</p>' if q["gap"] else ""
    return (
        "<article><h4>"
        + name(m)
        + "</h4><small>"
        + tags
        + "</small>"
        + "".join(showpath(p, i) for i, p in enumerate(q["paths"], 1))
        + gap
        + "</article>"
    )


def detail(g, k):
    c, o = C[k], O[k]
    html = f'<details class="issue"><summary>{k}　{escape(c["A"])} ／ {escape(c["B"])}</summary>'
    html += f'<p>資訊截止 {c["cutoff"]}　<a href="{c["source"]}">當期資料</a>　<a href="{c["prior_source"]}">比較期資料</a>　<a href="{o["source"]}">財報核對</a></p>'
    html += "".join(
        f'<p><b>{line} · {escape(c[line])}</b>　{escape(c["notes"][line])}</p>'
        for line in ("A", "B")
    )
    rows = [
        [t, f'{c["reference"][t]:,.2f}', f"{o[t]:,.2f}", f"{val:+.3f}"]
        for t, val in zip(
            ("A", "B", "total"), [*o["contributions_pp"][:2], o["total_pp"]]
        )
    ]
    html += table(
        ("項目", "參照額（百萬美元）", "實際額（百萬美元）", "相差百分點"), rows
    )
    html += table(
        ("方法", "低於", "區間內", "高於", "RPS"),
        [
            [
                name(m),
                *(
                    str(A[g][k][m]["forecast"][z]) + "%"
                    for z in ["below", "within", "above"]
                ),
                f'{E[g][k,m]["rps"]:.4f}',
            ]
            for m in ARMS
        ],
    )
    for s in STANCES:
        tag = "　實際落點" if o["stance"] == s else ""
        html += (
            f'<details><summary>{lab[s]}{tag}</summary><div class="grid">'
            + "".join(showarm(g, k, m, s) for m in ARMS)
            + "</div></details>"
        )
    html += "<details><summary>解盲與評審理由</summary>"
    for j in PANEL:
        v = B[g][k, j]
        html += f'<h4>{j} ・ {name(v["winner"])}</h4>'
        for pos, (vote, reason) in enumerate(
            [("first", "reason"), ("swap", "swap_reason")]
        ):
            x, y = P["order"][f"{k}-{j}"][:: -1 if pos else 1]
            result = {"left": x, "right": y, "tie": "tie"}[v[vote]]
            html += f"<p>左為{name(x)}，右為{name(y)}，本票為{name(result)}。{escape(v[reason])}</p>"
    return html + "</details></details>"


def results():
    rows = []
    for g, s in S.items():
        for m in ARMS:
            d = s["methods"][m]
            rows.append(
                [
                    g + " " + name(m),
                    f'{d["strict"]}/32',
                    f'{d["structural"]}/32',
                    f'{d["top_credit"]*8:g}/8',
                    f'{d["preselected_first"]}/8',
                    f'{d["joint_credit"]*8:g}/8',
                    f'{d["rps"]:.4f}',
                ]
            )
    return table(
        (
            "生成方法",
            "嚴格通過",
            "結構通過",
            "營收命中",
            "條件命中",
            "同時命中",
            "RPS ↓",
        ),
        rows,
    )


def by_judge():
    rows = []
    for g, s in S.items():
        for j, p in s["preference"].items():
            rows.append(
                [
                    g,
                    j,
                    *(p.get(x, 0) for x in ["contrast", "tie", "direct"]),
                    *(str(s["methods"][m][j]) + "/32" for m in ARMS),
                ]
            )
    return table(
        ("底模", "評審", "Hypogen 勝", "平手", "直接勝", "直接通過", "加提示後通過"),
        rows,
    )


def breakdown(g):
    rows = []
    for k, o in O.items():
        rows.append(
            [
                k,
                lab[o["stance"]],
                sign(o["signature"]),
                *(first(g, k, m) for m in ARMS),
                " → ".join(str(int(E[g][k, m]["strict_rate"] * 4)) for m in ARMS),
                *(name(B[g][k, j]["winner"]) for j in PANEL),
            ]
        )
    return table(
        (
            "公司",
            "實際營收區間",
            "實際 A B",
            "直接首選",
            "加入後首選",
            "嚴格組數",
            "Sol 選",
            "Luna 選",
        ),
        rows,
    )


def metrics():
    rows = []
    for g, s in S.items():
        for metric, n in [
            ("strict_rate", "嚴格通過率"),
            ("structural_rate", "結構通過率"),
            ("first_hit", "條件命中率"),
            ("joint_credit", "同時命中率"),
            ("rps", "RPS"),
        ]:
            d = s["delta"][metric]

            def fmt(v):
                return f"{v:+.4f}" if metric == "rps" else f"{100*v:+.2f} pp"

            rows.append(
                [
                    g,
                    n,
                    fmt(d["delta"]),
                    " 至 ".join(map(fmt, d["ci95"])),
                    d["nonzero"],
                    f'{d["two_sided_flip"]:.4f}',
                ]
            )
    return table(
        ("底模", "指標", "平均差", "描述性 95% 區間", "有差異的公司", "雙尾 p"), rows
    )


STYLE = """
*{box-sizing:border-box}html{background:#f2f5f6;color:#142f3b;font:16px/1.7 "Noto Sans TC","PingFang TC",system-ui,sans-serif}
body{max-width:1130px;margin:auto;padding:24px 4% 64px}
h1,h2,h3,h4{line-height:1.38;letter-spacing:-.01em}h1{font-size:clamp(28px,4vw,42px);max-width:930px;margin:.5em 0}h2{margin:1.55em 0 .45em;font-size:24px}
h3{margin-top:1.5em}h4{margin:10px 0}p{margin:.7em 0}a{color:#006e70;text-underline-offset:4px}
header{border-top:5px solid #075763;padding:18px 0 8px}small,.muted{color:#486671;font-size:14px}
.kicker{letter-spacing:.12em;color:#165d66;font-size:13px;font-weight:700}
.lede{font-size:18px}.note{padding:12px 18px;margin:18px 0;border-left:4px solid #15807d;background:#e2f0ed}.gap{color:#754413}
.scroll{overflow:auto;background:white;border-radius:7px;margin:12px 0 14px}
table{width:100%;font-size:15px;text-align:right;font-variant-numeric:tabular-nums;border-collapse:collapse;white-space:nowrap}
th,td{padding:10px;border-bottom:1px solid #dde6e8}th{color:#fff;background:#164350;font-weight:600}th:first-child,td:first-child{text-align:left}td:first-child{font-weight:600}
tr:nth-child(even){background:#f7fbfc}summary{cursor:pointer;font-weight:600;color:#115667;padding:10px 0}
details{padding:1px 14px;border-top:1px solid #d6e2e5}details.issue{background:white;border:1px solid #dae2e4;border-radius:6px;margin:8px 0}
details[open]>summary{color:#08323e}details[open]{padding-bottom:12px}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}article{padding:10px 14px;background:#f1f5f6;border-radius:8px}article+article{background:#eef7f4}
section{margin:14px 0 12px;border-top:1px solid #ccdadb;padding:10px 0 0}dl{font-size:15px;margin:.5em 0}dt{font-weight:600;color:#3c6974}dd{margin:0 0 8px}footer{margin-top:36px;padding-top:12px;border-top:1px solid #ccdadb;color:#586b75;font-size:14px}
@media(max-width:700px){.grid{grid-template-columns:1fr}details,details.issue{padding-left:8px;padding-right:8px}body{padding:14px 3% 40px}}
@media print{html{background:white}body{padding:0;max-width:none}table{font-size:11px}th,td{padding:5px}h2,summary{break-after:avoid}.scroll{break-inside:avoid}}
"""


def main():
    assert S["Astra"]["methods"]["contrast"]["strict"] == 1
    assert F["Astra"]["AAPL"]["contrast"]["wait"]["strict"]
    assert all(
        A["Astra"][k][m]["forecast"]["within"]
        > max(A["Astra"][k][m]["forecast"][z] for z in ("above", "below"))
        for m in ARMS
        for k in O
    )
    assert [k for k in O if E["Astra"][k, "contrast"]["match"] == "second"] == [
        "GOOG",
        "IBM",
        "MCD",
        "SBUX",
    ]
    assert [k for k in O if E["Astra"][k, "contrast"]["first_hit"]] == ["WMT"]
    assert [k for k in O if E["Astra"][k, "direct"]["first_hit"]] == ["AMZN"]
    shortfall = O["WMT"]["reference"][0] - O["WMT"]["A"]
    assert (
        round(shortfall, 2) == 595.14
        and "808.16" in A["Astra"]["WMT"]["contrast"]["bear"]["paths"][0]["condition"]
    )
    page = f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Astra × Hypogen｜八家公司財報盲評</title><style>{STYLE}</style><body>
<header><div class="kicker">HYPOGEN　 /　研究紀錄　 /　2026.12.14</div>
<h1>評審較常選擇加上 Hypogen 的答案，<br>但 Astra 的財報命中率持平</h1>
<p class="lede">8 家公司，財年 2025 年第二季。用相同資料比較 Astra 直接生成和加入 Hypogen 聯合劇本提示的結果。兩組都把 8 家公司的合併營收首選放在基準區，實際只有 2 家落在區間內。</p>
<p><a href="#votes">盲評</a>　 <a href="#Astra">Astra 原稿</a>　 <a href="#Terra">Terra 原稿</a>　 <a href="#methods">計分與限制</a></p></header>
<h2>一組劇本有沒有可驗證的差異？</h2>
{results()}
<p><b>嚴格通過</b>是主要指標。每家公司四個立場，每立場要有兩條不同且有依據的劇本。Astra 只多通過 Apple 的觀望組，差 3.125 個百分點，按公司配對檢定 p = 1.00。多方、基準、空方仍各為 0/8。</p>
<p>每組可填兩條假說。Astra 直接生成有 62/64 條有效，加提示後有 61/64 條。直接生成有三組的兩條劇本給出相同方向，加入提示後降為零，但多了一組留缺。</p>
<div class="note"><b>兩個不同的問題</b><p>「條件命中」先指定財報實際落在哪一區，再看該立場預先排第一的劇本有沒有同時猜中 A、B 的方向。「同時命中」還要求模型事先選對合併營收區間。Astra 的兩個版本在這項更貼近事前預測的指標都是 0/8。</p>
<p>RPS 衡量低、基準、高三區的機率誤差，越小越好。兩種 Astra 的分數都高於三區等機率的 0.2361。</p></div>
<h2 id="votes">評審選誰？</h2>
{by_judge()}
<p>Sol 與 Luna 分別交換左右順序評兩次。兩次選擇不一致或未分勝負都記平手。每位評審每個底模共 8 案，兩人看的是同一批公司。整份較受偏好，仍可能有多組劇本未達嚴格條件。</p>
<p>兩位評審對 Astra 兩組各自給的通過數沒有增加，Sol 都是 12 組，Luna 都是 1 組。加提示後兩人在 Apple 觀望組重疊。Terra 加提示後，先前 Sol 與 Astra 的交集有 7 組，這次換為 Sol 與 Luna 後是 0 組。評審組成會影響結論。</p>
<h2>哪些地方值得修改？</h2>
<p><b>先拆開營收區間與劇本排序。</b> Astra 兩組都把基準區列為所有公司的第一選擇，實際為 5 家偏高、2 家基準、1 家偏低。即使給定正確區間，加入提示後也僅 Walmart 的首選方向吻合。Alphabet（Google）、IBM、麥當勞及星巴克的吻合方向都排第二，不能事後改選來增加命中數。</p>
<p><b>再核對條件裡的金額。</b> Walmart 空方首選要求美國和國際業務各低於參照逾 808.16 百萬美元。實際差額分別為 −595.14 及 −1,378.40 百萬美元。兩項都向下，美國業務卻沒達到假說寫下的幅度。Google 多方第二條也有類似情況，雲端超過參照 374.13 百萬美元，低於劇本要求的 423.71 百萬美元。這兩筆金額核對屬於事後診斷，沒有改動原分數。</p>
<p><b>下一輪可檢驗的修改。</b> 先讓每條劇本列出兩個業務和其餘業務的金額區間、各自機率與可推翻條件，再把機率加總成營收區間。用未參與設計的新公司或未來季，比較金額條件、排序與機率誤差能否一起改善。</p>
"""
    for g in GENERATORS:
        page += f'<h2 id="{g}">{g}｜逐公司核對</h2>' + breakdown(g)
        page += '<p class="muted">箭頭為相對參照額的 A、B 方向，→ 表示仍在容許區間。首選欄的 ✓ 表示給定實際營收區間後，兩項方向皆中。嚴格組數以直接生成、加提示後的順序顯示，每家最多 4 組。</p><h3>展開公司查看原文、預測與盲評理由</h3>'
        page += "".join(detail(g, k) for k in O)
    page += f"""<h2 id="methods">以公司為單位的差異</h2>{metrics()}
<p>差異為加提示後減直接生成，pp 代表百分點。按 8 家公司配對，以公司為單位重抽 10,000 次計算描述性區間。雙尾 p 值枚舉各公司差值正負號，零差值不影響結果。各指標未做多重比較校正。八家公司曾用於設計方法，數字僅供探索。</p>
<h2>方法與限制</h2>
<p>本次生成使用 gpt-6.2-astra。對照組按共同格式一次寫出多、基準、空、觀望四個立場，實驗組多一段 Hypogen 提示，要求比較單項與共同變動，核對變動幅度及證據。兩組讀到相同的數字、文字線索、敏感度試算表，呼叫次數相同。每家公司每組只生成一次，提示長度和輸出字數有差異。這次只測這一段提示的增益。</p>
<p>評審使用 gpt-6.2-sol 和 gpt-6-luna。兩組生成模型都不擔任評審。共新跑 16 份 Astra 原稿、32 張 Astra 答案評票和 16 張 Luna 對 Terra 的評票。沿用先前 16 份 gpt-6.1-terra 原稿和 16 張 Sol 原票。每次盲評只比較同一底模的兩種生成法。</p>
<p>結構要求每條都有對應業務的原文引用及必要欄位，兩條的業務焦點、機制文字和 A、B 方向組合都需不同。嚴格通過再要求兩位評審於兩種順序都認定機制能獨立成立，有公司證據、可區分的財報讀數和合理量級。留缺的組別保留在分母。</p>
<p>財年依公司口徑。各業務去年 Q2 的營收乘以本年 Q1 相對上年 Q1 的倍數，得出各自參照額。A、B 和其餘業務合計為總參照額。實際金額減參照額，以去年 Q2 總營收為分母，合併偏差超過 ±1 個百分點才變區，分項超過 ±0.25 個百分點才記升降。觀望是改判規則，不分配營收機率。</p>
<p>模型只收到截止日資料，財報結果在答案與評票固定後才進入計分。這是歷史回測，設計提示時已看過同批結果，也無法排除模型曾見過歷史財報。營收方向無法確認客戶行為、成本、利潤或因果機制。</p>
<footer>Hypogen · <a href="https://github.com/ChiShengChen/hypogen-event-research/tree/{P['base']}">基準程式及資料版本 {P['base'][:8]}</a>　·　全部原稿、評票與離線重算程式見隨附壓縮檔。</footer></body></html>"""
    Path("Hypogen_Astra_20261214.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    main()
