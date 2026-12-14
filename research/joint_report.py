"""Build portable figures and a searchable HTML appendix from both locked experiments."""

from __future__ import annotations
import csv
import html
import math
from pathlib import Path
from research import (
    joint_forecast as first,
    joint_transfer as second,
    identification as sp,
)
from research.statement_evaluation import read

NAMES = {
    "direct": "Astra 直接生成",
    "contrast": "前版 Hypogen",
    "contrast_rank": "前版＋機率重排",
    "numeric_native": "量化提示自填",
    "numeric_joint": "分項聯合推算",
    "fixed_width": "保留中位數，固定波動",
    "prior": "零變化中心，固定波動",
    "equal": "三區等機率",
}
SIG = {"up": "↑", "down": "↓", "flat": "→"}
LAB = {"bull": "高於", "bear": "低於", "base": "基準", "wait": "觀望"}


def sig(values):
    return " ".join(SIG[v] for v in values) if values else "缺"


def table(labels, rows):
    return (
        '<div class="scroll"><table><thead><tr>'
        + "".join(f"<th>{x}</th>" for x in labels)
        + "</tr></thead><tbody>"
        + "".join(
            "<tr>" + "".join(f"<td>{x}</td>" for x in row) + "</tr>" for row in rows
        )
        + "</tbody></table></div>"
    )


def intervals(study):
    raw = study.ROOT
    outcomes = read(raw / "outcomes.json")
    pred = read(raw / "predictions.json")
    cases = sp.cases(study.INPUT)
    vals = {}
    for c in cases:
        o = outcomes[c.issuer]
        if o["status"] != "resolved":
            continue
        choices = (
            ("0.35", "prior") if study == first else ("numeric_joint", "fixed_width")
        )

        def point(x):
            return (x - sum(o["reference"])) * 100 / float(c.denominator)

        vals[c.issuer] = [
            [point(x) for x in pred[c.issuer]["laws"][j]["total_p10_p50_p90_m"]]
            for j in choices
        ] + [o["total_pp"]]
    span = max(max(abs(x) for x in (*v[0], *v[1], v[2])) for v in vals.values())
    lim = math.ceil(span / 2 + 0.2) * 2
    step = max(2, 2 * math.ceil(lim / 10))

    def x(v):
        return 442 + 337 * v / lim

    height = 115 + len(vals) * 47

    def text(px, py, msg, anchor="start", size=15, color="#263e4c"):
        return f'<text x="{px:.2f}" y="{py}" text-anchor="{anchor}" font-size="{size}" fill="{color}">{msg}</text>'

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 890 {height}" role="img" aria-label="合併收入預測區間和實際偏差" font-family="Noto Sans TC, sans-serif">',
        '<rect width="100%" height="100%" fill="#fff"/>',
        f'<rect x="{x(-1)}" y="54" width="{x(1)-x(-1)}" height="{height-92}" fill="#e7eef3"/>',
        text(24, 30, "━  模型區間", color="#006d70"),
        text(
            174,
            30,
            "━  零中心固定波動" if study == first else "━  同中心固定波動",
            color="#566cba",
        ),
        text(380, 30, "●  實際值", color="#bc411f"),
        text(866, 30, "單位為去年同期總營收的百分點", "end", 14),
    ]
    for tick in range(-lim, lim + 1, step):
        out += [
            f'<path d="M{x(tick)} 54 V{height-38}" stroke="#d3dce4"/>',
            text(x(tick), height - 13, f"{tick:g}", "middle", 13),
        ]
    for i, (k, v) in enumerate(vals.items()):
        y = 76 + 47 * i
        out.append(text(22, y + 5, k))
        for j, (lo, mid, hi) in enumerate(v[:2]):
            color = ("#006d70", "#566cba")[j]
            row = y - 6 if j == 0 else y + 6
            out.append(
                f'<path d="M{x(lo)} {row} H{x(hi)}" stroke="{color}" stroke-width="5" stroke-linecap="round"/><path d="M{x(mid)} {row-5} v10" stroke="{color}" stroke-width="2"/>'
            )
        out.append(
            f'<circle cx="{x(v[2])}" cy="{y}" r="6.8" fill="#bc411f" stroke="white" stroke-width="1.5"/>'
        )
        out.append(text(858, y + 5, f"{v[2]:+.2f}", "end", 15, "#a83b1e"))
    return "\n".join(out + ["</svg>"])


def show_case(c, answer, rows, outcome, method):
    k = c.issuer
    if outcome["status"] != "resolved":
        return f"<p>{k}　{outcome['status']}</p>"
    section = [
        f'<details><summary>{k}　{html.escape(c.A)} ／ {html.escape(c.B)}　｜　實際 {LAB[outcome["stance"]]}　{sig(outcome["signature"])}</summary>',
        f'<p>截止 {c.cutoff}　<a href="{c.source}">第一季</a>　<a href="{c.prior_source}">上年第二季</a>　<a href="{outcome["source"]}">核對財報</a></p>',
    ]
    section.extend(f"<p>{k2}　{html.escape(c.notes[k2])}</p>" for k2 in ("A", "B"))
    section.append(
        table(
            ["方法", "低於", "區間內", "高於", "RPS", "實際區首選", "分項"],
            [
                [
                    NAMES[m],
                    *(f"{r[z]:.1%}" for z in ("below", "within", "above")),
                    f'{r["rps"]:.4f}',
                    r.get("rank") or "—",
                    sig(r.get("signature")) if "rank" in r else "—",
                ]
                for m in NAMES
                if (r := rows.get((k, m)))
            ],
        )
    )
    obs = sp.split((outcome["total"], outcome["A"], outcome["B"]))
    shifts = answer["numeric"]["shift"]
    s = outcome["stance"]
    idx = rows[k, method]["rank"]
    path = answer["numeric"][s]["paths"][idx - 1] if idx else None
    mag = []
    for i, z in enumerate(first.LINES):
        quant = shifts[z]
        diff = float(obs[i] - c.reference()[i])
        b = path["amounts"][z] if path else None
        mag.append(
            [
                z,
                f"{float(c.reference()[i]):,.2f}",
                f"{float(obs[i]):,.2f}",
                f"{diff:+,.2f}",
                f'{b["lo"]:+,} 至 {b["hi"]:+,}' if b else "缺",
                "✓" if b and b["lo"] <= diff <= b["hi"] else "–",
            ]
        )
    section.append(
        "<p>實際營收區間內的量化首選。各金額皆為百萬美元。分項差額範圍是該劇本成立的條件，與整體預測的 80% 區間定義不同。</p>"
    )
    section.append(
        table(["分項", "參照", "實際", "偏差", "劇本要求的偏差", "符合"], mag)
    )
    for z, q in shifts.items():
        section.append(
            f'<p><b>{z} 年增率變動</b>　{q["p10"]:+g} ／ {q["p50"]:+g} ／ {q["p90"]:+g} 個百分點。{html.escape(q["reason"])}</p>'
        )
    for arm, raw in answer.items():
        section.append(
            f'<details><summary>{NAMES["numeric_native" if arm=="numeric" else arm]}　四立場原稿</summary>'
        )
        for z in ("bull", "base", "bear", "wait"):
            section.append(f"<h4>{LAB[z]}</h4>")
            for i, p in enumerate(raw[z]["paths"], 1):
                section.append(
                    f'<p><b>第 {i} 條　{p["focus"]}　{sig((p["A"],p["B"]))}</b></p>'
                )
                for field, name in [
                    ("quote", "線索"),
                    ("condition", "條件"),
                    ("mechanism", "機制"),
                    ("overturn", "推翻條件"),
                    ("confound", "其他解釋"),
                ]:
                    section.append(
                        f"<div><span>{name}</span>　{html.escape(p[field])}</div>"
                    )
                if "amounts" in p:
                    section.append(
                        "<div><span>偏差區間</span>　"
                        + "　".join(
                            f'{item} [{val["lo"]}, {val["hi"]}]'
                            for item, val in p["amounts"].items()
                        )
                        + "</div>"
                    )
            if raw[z]["gap"]:
                section.append("<p>缺口　" + html.escape(raw[z]["gap"]) + "</p>")
        section.append("</details>")
    return "".join(section + ["</details>"])


CSS = """
*{box-sizing:border-box}html{background:#f2f5f6;color:#172e3b;font:16px/1.72 "Noto Sans TC","PingFang TC",sans-serif}
body{max-width:1080px;margin:auto;padding:26px 4% 68px}h1,h2,h3,h4{line-height:1.4}h1{font-size:clamp(28px,4vw,42px);margin:.5em 0}
h2{font-size:25px;margin:1.6em 0 .45em}h3{margin:1.3em 0 .5em}p{margin:.7em 0}a{color:#006865;text-underline-offset:4px}
header{border-top:5px solid #006d70;padding-top:15px}small,span{color:#496376}small{font-weight:700;letter-spacing:.1em}
.lead{font-size:18px}.note{padding:12px 18px;margin:18px 0;border-left:4px solid #007769;background:#e3efec}
.scroll{overflow:auto;background:white;border-radius:7px;margin:12px 0 15px}svg{display:block;width:100%;min-width:650px}
table{width:100%;font-size:15px;text-align:right;font-variant-numeric:tabular-nums;border-collapse:collapse;white-space:nowrap}
th,td{padding:10px;border-bottom:1px solid #d9e4ea}th{color:#fff;background:#173d50;font-weight:600}th:first-child,td:first-child{text-align:left}td:first-child{font-weight:600}
tr:nth-child(even){background:#f7fbfc}summary{cursor:pointer;font-weight:600;color:#10565d;padding:10px 0}details{padding:2px 14px;border:1px solid #dae2e4;border-radius:6px;background:white;margin:7px 0}
details[open]>summary{color:#082f3d}details[open]{padding-bottom:10px}details details{background:#f7fafb}span{font-weight:600}
h4{color:#0e6072}footer{border-top:1px solid #bcd1d9;margin-top:32px;padding-top:16px;color:#456070;font-size:14px}
@media(max-width:650px){details{padding:1px 7px}body{padding:12px 3% 36px}}
@media print{html{background:white}body{padding:0;max-width:none}table{font-size:11px}th,td{padding:6px}.scroll{break-inside:avoid;overflow:visible}h2,h3{break-after:avoid}}
"""


def section(study):
    root = study.ROOT
    stats = read(root / "summary.json")
    outcomes = read(root / "outcomes.json")
    answers = read(root / "answers.json")
    events = {(r["issuer"], r["method"]): r for r in read(root / "scores.json")["rows"]}
    rows = []
    for name, label in NAMES.items():
        if name not in stats["methods"]:
            continue
        d = stats["methods"][name]
        rows.append(
            [
                label,
                f'{d["rps"]:.4f}',
                f'{d["mean_within"]:.1%}',
                f'{d["top_credit"]:.2f}'.rstrip("0").rstrip("."),
                d.get("first_hit", "—"),
                d.get("joint_credit", "—"),
                d.get("both_amount", "—"),
            ]
        )
    method = "numeric_joint" if study == first else "fixed_width"
    heading = "原公司跨年度測試" if study == first else "新公司驗證"
    chart = intervals(study)
    (root / "intervals.svg").write_text(chart + "\n")
    body = [
        f"<h2>{heading}　·　{len(outcomes)} 家</h2>",
        table(
            [
                "方法",
                "RPS ↓",
                "基準平均機率",
                "營收命中",
                "條件命中",
                "同時命中",
                "兩項金額",
            ],
            rows,
        ),
        "<p>表內命中欄以公司數計，最高機率並列時均分。條件命中先給定正確營收區間，再看首選的兩項業務方向。同時命中還要求事前選對營收區間。兩項金額另要求該條件首選的 A、B 變動都在它自己寫下的金額範圍。— 表示該方法沒有相應輸出。</p>",
    ]
    if study == second:
        body += [
            """<div class="note"><b>先固定假設，再換公司。</b> 主要比較保留量化版的中位數，把各業務的年增率變化標準差固定在 5 個百分點。與模型自行給定範圍的聯合分布相比，8/8 公司的 RPS 都降低，平均差 −0.0297，按公司重抽的描述性 95% 區間為 −0.0437 至 −0.0164，雙尾符號翻轉檢定 p = 0.0078。相對直接生成的平均差 −0.0512 屬次要比較。</div>""",
            "<h3>範圍變寬後，能涵蓋多少實際結果？</h3>",
            table(
                ["分布", "80% 區間涵蓋", "平均寬度 ↓", "區間分數 ↓"],
                [
                    [
                        NAMES[m],
                        f'{z["covered"]}/{z["n"]}',
                        f'{z["width_pp"]:.2f}',
                        f'{z["interval_score_pp"]:.2f}',
                    ]
                    for m, z in stats["intervals"].items()
                ],
            ),
            "<p>下圖兩條線使用相同的業務中位數。區間分數為區間寬度加上落在界外距離的 10 倍，兩者均以去年同季總營收為分母計算百分點。固定波動改善了平均分數，80% 區間仍只涵蓋一半公司。</p>",
        ]
    else:
        body += [
            """<p>延續 PR #90 的公司及業務定義，Adobe 因<a href="https://www.adobe.com/cc-shared/assets/investor-relations/pdfs/adbe-10q-q126-final.pdf#page=23">改為單一分部</a>而在 Q1 即排除。量化版相對直接生成的主要 RPS 差為 −0.0058，p = 0.6094。只重排前版劇本，已知營收立場下的方向命中從 3/7 增至 4/7。若直接猜兩個業務都隨合併營收同向，會命中完全相同的四家公司。</p>
            <p>模型的 80% 合併區間只涵蓋 2/7 家。這批資料的事後分析保留原中位數並固定波動後，涵蓋升為 5/7，RPS 為 0.2565。因此才在新公司檢查這個假設。下圖第二條線是較簡單的零變化中心對照。</p>"""
        ]
    body += [
        '<div class="scroll">'
        + chart
        + "</div><p>灰底為合併營收基準區。短豎線標示各區間中位數。實際偏差是相對延續 Q1 年增率的差距，並非股價或營收年增率。</p>"
    ]
    if study == second:
        with (root / "analytic.csv").open(encoding="utf8") as f:
            a = {r["issuer"]: r for r in csv.DictReader(f) if r["method"] == "exact"}
        rows = []
        for k, o in outcomes.items():
            if k not in a:
                continue
            r = a[k]
            top = "並列" if "/" in r["top"] else LAB[r["top"]]
            rows.append(
                [
                    k,
                    LAB[o["stance"]],
                    sig(o["signature"]),
                    *(f"{float(r[z]):.2%}" for z in ("below", "within", "above")),
                    top,
                    f'{stats["primary"]["by_issuer"][k]:+.5f}',
                ]
            )
        body += [
            """<h3>事後數值核對　·　四家公司的多空其實並列</h3>
             <p>下表用解析公式重算固定波動版的三區機率。最後一欄保留原先模擬的主要比較差，負值代表固定波動降低誤差。</p>""",
            table(
                [
                    "公司",
                    "實際區間",
                    "A B",
                    "低於",
                    "區間內",
                    "高於",
                    "解析首選",
                    "Δ RPS",
                ],
                rows,
            ),
            """<p>MSFT、META、TSLA、PG 的三個業務中位數全是零。原先抽樣會讓其中一邊偶然略高。解析公式得到四案平手，其餘四案方向符合財報。按並列拆分記 6 分，其中有 2 分來自四個平手。原始模擬計 4 分，兩種算法都無法支持八案均有方向把握。</p>
             <p>固定波動的解析 RPS 為 0.2404，將中位數也全部設為零則為 0.2594。差異的 78% 來自 NVIDIA。把「低於、高於各一半，基準零」當作事後壓力測試，RPS 為 0.2500。兩組公司都沒有落在基準區的案例，尚不清楚壓低基準機率的代價。</p>""",
        ]
    body.append("<h3>公司資料、分項金額與生成原文</h3>")
    for c in sp.cases(study.INPUT):
        body.append(show_case(c, answers[c.issuer], events, outcomes[c.issuer], method))
    return "".join(body)


def build():
    page = f"""<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hypogen · Astra 財報假說跨公司檢驗</title><style>{CSS}</style><body>
<header><small>HYPOGEN　 /　2026.12.14　 /　FY2026 Q2</small>
<h1>固定業務波動後，Astra 的營收機率更準了嗎？</h1>
<p class="lead">八家新公司中，固定波動版的平均 RPS 比 Astra 直接生成低 17.6%。即使先給定正確營收區間，首選假說同時符合兩項業務金額的公司仍是 0/8。</p></header>
<div class="note">本輪用 37 次 gpt-6.2-astra 單次生成，先在七家原公司開發，再換八家新公司。兩批各自封存回答和排序再核對歷史財報，沒有新增模型盲評。公司和季度皆可識別，無法排除歷史記憶。結果只反映這組財報資料。</div>
{section(second)}{section(first)}
<h2>方法與可重算範圍</h2>
<p>每家公司選兩項公開業務 A、B，合併扣掉兩者為其他業務。各項上年 Q2 金額乘上本年 Q1 相對上年 Q1 的倍數，得到分項參照。合併偏差超出去年 Q2 總營收的 ±1% 才算高於或低於，分項偏差則以同一分母的 ±0.25% 為界。各公司按財年核對，日期依實際公告，部分財年季度落在 2025 年。</p>
<p>量化提示在一次回覆內估計三項業務年增率變化的第 10、50、90 百分位。用中位數兩側各自的常態尺度和相關係數 0.35 生成 65,536 組 Sobol 模擬，營收最低限制為零。每次加總三項金額，取得三個營收區間和九個分項方向組合的 27 格機率。只對同立場內原本寫出的劇本排序，不把其餘機率分給它們。觀望只作改判條件。</p>
<p>固定波動保留中位數，兩側標準差均取 5 個百分點。零中心對照將三個中位數改為零。若各項上年營收權重為 w，固定波動下合併偏差的解析平均為 Σ wᵢ mᵢ，變異數為 25 × (0.35 + 0.65 Σ wᵢ²)。這批案例忽略營收零下限的機率上界小於 10⁻⁶⁸。解析法僅核對邊際機率，沒有更改封存的劇本排序。</p>
<p>RPS 是低區及高區機率相對其實際指示值的平方差平均，越小越好。統計單位是公司。兩輪均為單次歷史測試，提示長度不同，檢定假設公司配對差值可獨立翻轉正負，同行業的共同衝擊可能削弱該假設。這些分數沒有檢驗客戶行為與營收之間的因果關係。</p>
<footer>固定版本 <a href="https://github.com/ChiShengChen/hypogen-event-research/commit/b751a0ef7616d126d2698f83159256bc579bb207">b751a0e</a>　·　原始研究 <a href="https://github.com/ChiShengChen/hypogen-event-research/pull/90">PR #90</a>　·　新實驗數據來源見各公司明細。</footer></body></html>"""
    (second.ROOT / "report.html").write_text(page, encoding="utf8")


if __name__ == "__main__":
    build()
