"""Build the cross-sector audit tables and figure from archived, scored rows."""

import csv
from statistics import mean
from research.sector_evaluation import BASE
from html import escape
from research.sector_forecast import ROOT, MODELS, source
from research.statement_evaluation import read, write_csv


def records(name):
    with (ROOT / name).open() as f:
        return list(csv.DictReader(f))


def lookup(rows, **filters):
    (entry,) = [r for r in rows if all(r[k] == v for k, v in filters.items())]
    return entry


def table(headers, rows):
    return "\n".join(
        "| " + " | ".join(r) + " |"
        for r in [headers, ["---"] + ["---:"] * (len(headers) - 1), *rows]
    )


def fmt(r, k):
    return f"{float(r[k]):.3f}" if r[k] else "—"


def count(r, k, n="n"):
    return str(round(float(r[k]) * int(r[n]))) + "/" + r[n]


def pct(r, k):
    return f"{float(r[k]):.1%}" if r[k] else "—"


def interval(d):
    lo, hi = d["ci95"]
    return f'{d["delta"]:+.4f} [{lo:+.4f}, {hi:+.4f}]，p = {d["two_sided_flip"]:.4f}'


def svg(comp, s):
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 580" role="img" aria-labelledby="title desc">',
        '<title id="title">Matched earnings forecasts and mechanism identification</title>',
        '<desc id="desc">Left shows loss differences by issuer. Right shows the exact set recovery rate across four information conditions.</desc>',
        '<rect width="980" height="580" fill="#fafaf8"/>',
    ]

    def text(x, y, label, size=14, bold=400, fill="#20344b", anchor="start"):
        svg.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="Arial, sans-serif" font-weight="{bold}" font-size="{size}" fill="{fill}">{escape(label)}</text>'
        )

    def line(x, y, b, c, color="#d9e0e5", w=1):
        svg.append(
            f'<line x1="{x}" y1="{y}" x2="{b}" y2="{c}" stroke="{color}" stroke-width="{w}"/>'
        )

    text(28, 43, "A   Earnings error by issuer", 22, 700)
    text(28, 70, "Mechanism minus direct, in pp of year-ago sales", 15)
    text(28, 94, "Lower error", 14, 700, "#08766e")
    text(462, 94, "Higher error", 14, 700, "#af4525", "end")
    line(490, 30, 490, 530)
    line(268, 108, 268, 516, "#899aa7")
    m = max(max(abs(float(x["loss"])) for x in comp), 0.01)
    for i, r in enumerate(sorted(comp, key=lambda x: float(x["loss"]))):
        y = 122 + 25 * i
        d = float(r["loss"])
        c = "#08766e" if d < 0 else "#af4525"
        end = 268 + d * 120 / m
        text(28, y + 5, r["ticker"], 14, 600)
        line(268, y, end, y, c, 9)
        text(
            end + (7 if d >= 0 else -7),
            y + 5,
            f"{d:+.2f}",
            14,
            600,
            c,
            "start" if d >= 0 else "end",
        )
    text(518, 43, "B   Exact hypothesis sets", 22, 700)
    text(518, 70, "Share matching all six feasibility decisions", 15)
    for x, label, c in [(518, "Direct", "#3c5f88"), (672, "Filter", "#08766e")]:
        line(x, 96, x + 25, 96, c, 10)
        text(x + 32, 101, label, 15, 600, c)
    for i, (k, label) in enumerate(
        [
            ("missing", "X only"),
            ("coarse", "Coarse X + Y"),
            ("noise", "Coarse X + Y + irrelevant code"),
            ("fine", "Precise X + Y"),
        ]
    ):
        y = 146 + 98 * i
        text(518, y, label, 15, 700)
        for j, (arm, c) in enumerate([("direct", "#3c5f88"), ("filter", "#08766e")]):
            val = float(s("GPT", arm, k)["exact"])
            z = y + 19 + 25 * j
            line(518, z, 868, z, "#e2e7ea", 14)
            line(518, z, 518 + 350 * val, z, c, 14)
            text(943, z + 5, f"{val:.1%}", 15, 600, c, "end")
    text(28, 554, "16 issuers × 2 quarters. Each bar averages 4 models.", 14)
    text(518, 554, "16 matched worlds per condition, averaged over 4 models.", 14)
    svg.append("</svg>")
    (ROOT / "paired.svg").write_text("\n".join(svg) + "\n")


def crossings(rows):
    """Post hoc diagnostic. Distinguish a change against the anchor from a change of sign."""
    prior = {
        (x["q"], x["ticker"]): float(x["pred_O"]) for x in rows if x["arm"] == "prior"
    }
    zero = []
    for x in rows:
        p = prior[x["q"], x["ticker"]]
        y = float(x["actual_O"])
        if p * y >= 0:
            continue
        hit = x["valid"] == "1" and float(x["pred_O"]) * y > 0
        direction = x["O_direction"] == x["O_side"]
        zero.append(
            {
                **{
                    k: x[k]
                    for k in [
                        "ticker",
                        "q",
                        "model",
                        "arm",
                        "anchor_O",
                        "actual_O",
                        "pred_O",
                    ]
                },
                "year_ago_O": p,
                "hit_sign": int(hit),
                "hit_direction": int(direction),
                "hit_both": int(hit and direction),
            }
        )
    write_csv(ROOT / "crossings.csv", zero)
    output = []
    for method in ("direct", "economic", "prior", "anchor", "half", "grid"):
        group = [x for x in zero if x["arm"] == method]
        output.append(
            [
                method,
                *[
                    str(sum(x[k] for x in group)) + "/" + str(len(group))
                    for k in ("hit_direction", "hit_sign", "hit_both")
                ],
            ]
        )
    return table(["方法", "利益相對方向", "最終盈虧", "兩項都對"], output)


def make():
    forecasts = records("scores.csv")
    masks = records("sets/scores.csv")
    ci = read(ROOT / "statistics.json")
    sc = read(ROOT / "sets/statistics.json")

    def f(model, arm, subset="all"):
        return lookup(forecasts, model=model, arm=arm, subset=subset)

    def s(model, arm, kind="all"):
        return lookup(masks, model=model, arm=arm, kind=kind)

    companies = records("by_company.csv")
    svg(companies, s)
    real = [
        ("GPT", "direct", "直接回答"),
        ("GPT", "direct_recalc", "直接提示＋重算"),
        ("GPT", "economic_raw", "機制提示原報"),
        ("GPT", "economic", "機制提示＋重算"),
        ("rule", "prior", "上年同季"),
        ("rule", "anchor", "趨勢延續"),
        ("rule", "half", "前兩者等權"),
        ("Qwen", "grid", "Qwen 受限數字"),
    ]
    a = []
    for model, arm, label in real:
        r = f(model, arm)
        a.append(
            [
                label,
                fmt(r, "loss"),
                fmt(r, "R_error"),
                fmt(r, "O_error"),
                *[
                    count(r, k)
                    for k in ["directions", "joint", "leader", "joint_driver"]
                ],
                r["invalid"],
            ]
        )
    t1 = table(
        [
            "方法",
            "平均損失 ↓",
            "營收誤差",
            "利益誤差",
            "雙方向",
            "再中雙金額",
            "主項含符號",
            "全部",
            "無效",
        ],
        a,
    )
    b = []
    for model, arm, label in real:
        r = f(model, arm)
        for k, name in [("R", "營收"), ("O", "營業利益")]:
            b.append(
                [
                    label,
                    name,
                    *[r[k + "_" + side + "_events"] for side in ["up", "down"]],
                    *[
                        fmt(r, k + "_" + suffix)
                        for suffix in ["up_brier", "down_brier", "balanced"]
                    ],
                    pct(r, k + "_up_recall"),
                    pct(r, k + "_down_recall"),
                ]
            )
    t2 = table(
        [
            "方法",
            "端點",
            "高案",
            "低案",
            "高側 Brier",
            "低側 Brier",
            "等權 ↓",
            "高召回",
            "低召回",
        ],
        b,
    )
    sectors = dict(
        semiconductors="半導體",
        retail="零售",
        energy_services="能源服務",
        manufacturing="製造",
    )
    c = []
    for model, sub, label in [(k, "all", k) for k in MODELS] + [
        ("GPT", k, v) for k, v in {**sectors, "2": "Q2", "3": "Q3"}.items()
    ]:
        d, h = f(model, "direct", sub), f(model, "economic", sub)
        omit = ci["omit_sector"].get(sub)
        c.append(
            [
                label,
                fmt(d, "loss"),
                fmt(h, "loss"),
                f'{float(h["loss"])-float(d["loss"]):+.3f}',
                fmt(f("rule", "half", sub), "loss"),
                count(d, "joint"),
                count(h, "joint"),
                f"{omit:+.3f}" if omit is not None else "—",
            ]
        )
    t3 = table(
        [
            "分組",
            "直接",
            "機制",
            "差值 ↓",
            "等權基準",
            "直接共同命中",
            "機制共同命中",
            "排除此產業後差值",
        ],
        c,
    )
    sets = [
        (model, arm)
        for model in ["GPT", *MODELS, "Qwen"]
        for arm in ("direct", "filter")
    ] + [("rule", arm) for arm in ("first", "all", "linear", "enumerate")]
    d = []
    for model, arm in sets:
        r = s(model, arm)
        d.append(
            [
                model + " " + arm,
                count(r, "exact"),
                fmt(r, "jaccard"),
                pct(r, "truth_covered"),
                pct(r, "all_covered"),
                fmt(r, "size"),
                pct(r, "false_singleton"),
                pct(r, "empty"),
                pct(r, "noise_stability"),
                pct(r, "non_nested"),
                pct(r, "exact_path"),
            ]
        )
    t4 = table(
        [
            "模型與方法",
            "全對",
            "Jaccard",
            "涵蓋真值",
            "涵蓋全解",
            "解數",
            "錯誤單選",
            "空答",
            "抗干擾",
            "違反縮小",
            "四題全對",
        ],
        d,
    )
    e = []
    for k, name in [
        ("missing", "只見粗 X"),
        ("coarse", "粗 X、Y"),
        ("noise", "粗 X、Y 加干擾"),
        ("fine", "精細 X、Y"),
    ]:
        r = s("GPT", "direct", k)
        e.append(
            [
                name,
                fmt(r, "feasible_size"),
                count(r, "exact"),
                count(s("GPT", "filter", k), "exact"),
                count(s("Qwen", "direct", k), "exact"),
                count(s("Qwen", "filter", k), "exact"),
                count(s("rule", "linear", k), "exact"),
            ]
        )
    t5 = table(
        [
            "資訊",
            "平均解數",
            "直接",
            "逐項篩選",
            "Qwen 直接",
            "Qwen 篩選",
            "忽略非線性",
        ],
        e,
    )
    rest = []
    allfilings = []
    for y, k in [(2024, 2), (2024, 3), (2025, 1), (2025, 2), (2025, 3)]:
        for row in source(y, k):
            allfilings.append(
                {
                    **{
                        a: row[a]
                        for a in [
                            "ticker",
                            "year",
                            "q",
                            "period",
                            "filed",
                            "url",
                            "index",
                        ]
                    },
                    **row["values"],
                    **{"prior_" + a: v for a, v in row["comparative"].items()},
                }
            )
    write_csv(ROOT / "filings.csv", allfilings)
    for k in (2, 3):
        for old, new in zip(source(2024, k), source(2025, k), strict=True):
            for key in "RCO":
                x, y = old["values"][key], new["comparative"][key]
                if x != y:
                    rest.append(
                        [
                            old["ticker"],
                            "Q" + str(k),
                            key,
                            f'[{x}]({old["url"]})',
                            f'[{y}]({new["url"]})',
                        ]
                    )
    t6 = table(["公司", "同期", "科目", "初報", "後續比較欄"], rest)
    usage = []
    for name in ["q2", "q3", "sets", "query"]:
        for arm in (
            ["direct", "filter"]
            if name == "sets"
            else ["direct", "formula"] if name == "query" else ["direct", "economic"]
        ):
            receipts = [
                read(p)["receipt"]["usage"]
                for p in (ROOT / name / "calls").glob("*.json")
                if arm in p.stem.split("-")
            ]
            usage.append(
                [
                    name + " " + arm,
                    str(len(receipts)),
                    *[
                        f"{mean(v[k] for v in receipts):.1f}"
                        for k in [
                            "input_tokens",
                            "output_tokens",
                            "reasoning_output_tokens",
                        ]
                    ],
                ]
            )
    t7 = table(["組別", "請求數", "輸入 token", "輸出 token", "推理 token"], usage)
    qc = read(ROOT / "query/statistics.json")
    t8 = table(
        ["單次查詢", "平均剩餘 ↓", "距離最優 ↓", "選中最優", "可直接識別"],
        [
            [
                r["model"] + " " + r["arm"],
                fmt(r, "expected"),
                fmt(r, "regret"),
                pct(r, "optimal"),
                pct(r, "singleton"),
            ]
            for r in records("query/scores.csv")
        ],
    )
    doc = f"""# 三個實驗的完整分數

[摘要與判讀](README.md) · [預測逐案](forecasts.csv) · [公司差值](by_company.csv) · [揭露集合](sets/masks.csv) · [查詢決策](query/choices.csv)

![每家公司損失差與各種證據下的正確率](paired.svg)

## A　財報金額、方向與主因

32 個公司季度，GPT 四模型各 32 筆，合計每臂 128 筆。模型欄的比例以預測為單位。統計檢定以 16 家公司為單位。金額誤差單位為上年同季營收的百分點，平均損失對營收與營業利益各給一半權重。方向是高、平、低三區。共同命中要求兩個方向及兩個金額都正確。主項以對利益偏移量的最大絕對貢獻判定並檢查正負，完全並列時比較整組。只按 R、C、E 分項，對原報利益以隱含 E 閉合。這項指標無法辨別售價和數量。

{t1}

直接組原報有 {f("GPT","direct")["identity_errors"]} 筆、機制組原報有 {f("GPT","economic_raw")["identity_errors"]} 筆的利益與 R − C − E 差超過 0.01 百萬美元。直接回答保留完整題意和欄位。GPT 採原報對重算為主要比較，其餘兩列交叉控制分開檢查重算和提示。Qwen 以三個數字分別選擇相對延續基準 −6、−3、0、+3、+6 pp 偏移，另由 R、C、O 反推 E，沒有自由生成機制的文字欄。

### 配對差與穩健性

- 主量為機制減直接的損失差，負值較好。{interval(ci["primary"])}。
- 共同命中率的差為 {interval(ci["joint"])}。此處正值較好。
- 相對上年同期、趨勢延續、等權平均的損失差依序為 {interval(ci["vs_prior"])}、{interval(ci["vs_anchor"])}、{interval(ci["vs_half"])}。
- 在 {sum(float(x["loss"])<0 for x in companies)} 家公司觀察到損失下降。每次排除一家公司，剩餘平均差介於 {min(ci["omit_company"].values()):+.3f} 與 {max(ci["omit_company"].values()):+.3f} pp。

中括號為沿用專案方法的 10,000 次公司分群重抽 95% 百分位區間。雙尾 p 值來自公司配對差的完整符號翻轉，假設虛無假說下各單位差值可獨立換號。無法消除共同市場衝擊，同業只有四家公司。只指定 A 的主損失與 B 的完全相符率各為各自研究的主比較。其餘為探索，未做跨分析多重校正。區間跨零也不能證明等效。

{t3}

### 把正負方向分開

兩端點都固定 σ = 5 pp，區內機率為 {BASE:.5f}。以常態高低尾端比計算區外條件上行機率。Brier 只用實際落在區外的事件，先算每側平均，再讓兩側等權。此為按方向平衡的診斷分數，不能解讀成自然盛行率下的校準度。召回用三區硬判，判「平」會漏掉區外事件。高案及低案是唯一事件數。

{t2}

### 事後檢查盈虧反轉

NINE 的 Q2 和 Q3、INTC 與 LBRT 的 Q3 各發生相對上年同期的盈虧反轉。下表只選取實際變號的事件，包含三家公司，無法據此推論未來命中率。零視為未命中。[逐筆對照](crossings.csv)

{crossings(records("forecasts.csv"))}

### 當期可得資料

80 份申報的 [期間、申報日、SEC 原文與數值](filings.csv)。跨年檢查後，下列科目在 2025 年的比較欄與 2024 年初報有差異。預測用當時資訊，保留原數。Q3 的前季年增比較採當期 Q2 報表所列比較欄。金額為百萬美元。

{t6}

## B　給定證據能否找齊假說

每模型、每臂共 16 個情境各四種揭露。GPT 合併列平均四個模型，相同情境內的模型輸出與變體一併保留。篩選提示減直接提示的完全相符率差為 {interval(sc["primary"])}。分群單位是 16 個原始情境。

{t4}

「涵蓋真值」只要求包含用來產生觀測的機制，「涵蓋全解」要求不漏掉任何相容解。錯誤單選的分母只計粗略、干擾、缺失三種多解題。空答代表沒有選任何候選，沒有將全選、空答或保留多解視為同一種行為。抗干擾比較相同證據有無辦公室代號。違反縮小檢查「缺失→粗略、粗略→精細」是否出現新增解。四題全對要求同一案例四個條件都完全相符。穩定不代表正確。linear 忽略容量懲罰，enumerate 是產生標籤的數值規則，另以十進位重算驗證。

{t5}

## C　一次揭露的選擇價值

在 B 結果已知後設計的追試。每題六個機制等可能。16 題中有 {qc["informative"]} 題不同查詢會改變期望，{qc["unique"]} 題只有一個最優查詢。群組大小公式提示減直接選擇的期望剩餘差為 {interval(qc["paired"])}。越低越好。不同查詢可能有相同期望但不同的唯一識別率。

{t8}

X 為增產成本、Y 為折價收入、Q 為產量、F 為固定成本。uniform 為隨機期望，optimal 為使用給定讀值矩陣的確定性規則。各固定項可作事後比較，不據此回頭改預測。原始矩陣與每個選項的欄位名稱都在 [封存題面](query/plan.json)。

## 推論預算

表中是各組每次請求的平均用量，包含執行環境注入的固定內容。A 每請求一案，B、C 每請求四題。GPT 四模型用相同推論設定、每臂相同請求數，生成長度可能不同。沒有使用輸出長度加權。另有本機 Qwen 共 32 次三位數回答與 128 次六位元回答。

{t7}
"""
    (ROOT / "RESULTS.md").write_text(doc)


if __name__ == "__main__":
    make()
