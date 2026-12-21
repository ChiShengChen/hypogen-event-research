"""Publish every prompt item, answer, budget and score, including failures."""

import json, csv
from .score import verified, ARMS, MODES, score
from .trial import ROOT, read, DRAWS


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def block(x):
    return "~~~json\n" + dump(x) + "\n~~~"


def table(header, rows):
    def fmt(x):
        return f"{x:.5f}" if type(x) == float else str(x)

    return "\n".join(
        ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        + ["| " + " | ".join(map(fmt, r)) + " |" for r in rows]
    )


def generate():
    data, labels, raw, decoded = verified()
    result = read("results.json")
    if result != json.loads(dump(score())):
        raise ValueError("replay")
    p = read("prompts.json")
    docs = read("filings.json")
    dest = ROOT / "answers"
    dest.mkdir(exist_ok=True)
    titles = dict(
        token="同可見 token 上限",
        price="同標價預算",
        metered="補充分析，按估計用量限制",
    )
    with (ROOT / "cases.csv").open("w", newline="") as fp:
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(
            [
                "mode",
                "symbol",
                "cut",
                "published",
                "sales",
                "cost",
                "margin",
                "inventory",
                *ARMS,
                "sol_calls",
                "sol19_calls",
                "sol_minus_astra19",
                "filing",
            ]
        )
        for mode in MODES:
            for r in result[mode]["rows"]:
                s = r["scores"]
                w.writerow(
                    [
                        mode,
                        r["symbol"],
                        r["cut"],
                        r["published"],
                        r["y"],
                        r["cost"],
                        r["margin"],
                        r["inventory"],
                        *[s[a] for a in ARMS],
                        r["draws"]["sol"],
                        r["draws"]["sol19"],
                        s["sol"] - s["astra19"],
                        docs[r["symbol"] + str(r["i"] - 8)]["url"],
                    ]
                )
    for t in sorted(data):
        lines = [
            f"# {t} · {data[t]['sector']}",
            "[總表](../TABLES.md) · [完整提示](../prompts.json) · [原始 CLI 回傳](../seal.json)",
            "單題 JSON 重新序列化。公司、日期與結算值是在答題後附上的資料。Sol 第一次供同 token 對照，四次共同用於同標價對照。結果顯示 null 時請由原始鍵核對未解析回覆。",
        ]
        for idx, r in enumerate(result["price"]["rows"]):
            if r["symbol"] != t:
                continue
            pos = r["pos"]
            j = r["i"] - 8
            lines.extend(
                [
                    f"## 第 {j+1} 輪 · {r['cut']} → [{r['published']}]({docs[t+str(j)]['url']})",
                    f"批次第 {pos+1} 題，實際營收 {r['y']:.5f}，成本 {r['cost']:.5f}，毛利率 {r['margin']:.5f}%，庫存 {r['inventory']:.5f}。",
                    block(json.loads(p[r["keys"]["native"]].splitlines()[1])[pos]),
                    table(
                        ["預算", *ARMS],
                        [
                            [
                                titles[m],
                                *[result[m]["rows"][idx]["scores"][a] for a in ARMS],
                            ]
                            for m in MODES
                        ],
                    ),
                ]
            )
            for a, k in r["keys"].items():
                lines.extend(["### " + a, p[k].splitlines()[0]])
                for model, n in DRAWS.items():
                    for ix in range(n):
                        key = k + "-" + model + "-" + str(ix)
                        arm = model + ("19" if a == "hybrid" else "")
                        lines.extend(
                            [
                                key
                                + (
                                    " （無效，按事前規則退回基準）"
                                    if r["invalid"][arm][ix]
                                    else ""
                                ),
                                block(decoded[key][pos]),
                            ]
                        )
        (dest / (t + ".md")).write_text("\n\n".join(lines) + "\n")
    lines = [
        "# V19 · 同資訊六組對照",
        "[研究結論](README.md) · [方法](METHOD.md) · [逐題 CSV](cases.csv) · [重播結果](results.json)",
        "stat 為轉折加權統計，det 為無 AI 的 V19。astra、sol 為原生 CLI，後綴 19 表示該模型加 V19。CRPS、區間分數、最差 15 題均值和分量分數越低越好。價格為 API 標價換算的美元估值。",
    ]
    for mode in MODES:
        d = result[mode]
        lines.extend(
            [
                "## " + titles[mode],
                table(
                    [
                        "方法",
                        "CRPS",
                        "呼叫",
                        "無效單題",
                        "可見輸出",
                        "估計美元",
                        "涵蓋率",
                        "寬度",
                        "區間分數",
                        "最差 15 題",
                    ],
                    [
                        [
                            k,
                            d["scores"][k],
                            u["calls"],
                            u["invalid"],
                            u["visible"],
                            u["estimated_usd"],
                            z["cover"],
                            z["width"],
                            z["score"],
                            z["worst15"],
                        ]
                        for k in ARMS
                        for u, z in [(d["usage"][k], d["risk"][k])]
                    ],
                ),
                "正值表示前者勝，重抽單位為公司。勝數只計嚴格較佳。",
                table(
                    [
                        "前者 vs 後者",
                        "平均改善",
                        "下界",
                        "上界",
                        "勝題",
                        "平手",
                        "勝公司",
                    ],
                    [
                        [k, v["gain"], *v["ci"], v["wins"], v["ties"], v["issuers"]]
                        for k, v in d["comparisons"].items()
                    ],
                ),
                table(
                    ["輪次", *ARMS],
                    [[i + 1, *[r[k] for k in ARMS]] for i, r in enumerate(d["rounds"])],
                ),
                "分量以重配之前的相同邊際計分。",
                table(
                    ["方法", "保留原配對", "獨立乘積", "V19", "成本", "毛利率", "庫存"],
                    [
                        [
                            k,
                            d["scores"][k + "_paired"],
                            d["scores"][k + "_product"],
                            d["scores"][k],
                            *[
                                d["metrics"][k + "_" + v]
                                for v in ("cost", "margin", "inventory")
                            ],
                        ]
                        for k in ("det", "astra19", "sol19")
                    ],
                ),
                f"全部所需回答均通過的題數為 {d['complete']['n']}。",
            ]
        )
    lines.extend(
        [
            "## 各公司原文與 CRPS",
            "Astra 的呼叫在兩種主要預算下相同。",
            table(
                [
                    "公司",
                    "Astra",
                    "Astra19",
                    "Sol ×1",
                    "Sol ×4",
                    "Sol19 ×1",
                    "Sol19 ×4",
                ],
                [
                    [
                        f"[{t}](answers/{t}.md)",
                        x["astra"],
                        x["astra19"],
                        x["sol"],
                        y["sol"],
                        x["sol19"],
                        y["sol19"],
                    ]
                    for t in sorted(data)
                    for x, y in [
                        (result["token"]["issuers"][t], result["price"]["issuers"][t])
                    ]
                ],
            ),
        ]
    )
    (ROOT / "TABLES.md").write_text("\n\n".join(lines) + "\n")


if __name__ == "__main__":
    generate()
