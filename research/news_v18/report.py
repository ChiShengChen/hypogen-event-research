"""Build audit tables from the committed archive. No calls to external services."""

import csv, json
from .score import verified, score
from .trial import ROOT, read
from .drivers import reconcile


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def table(header, rows):
    def fmt(x):
        return f"{x:.5f}" if type(x) == float else str(x)

    return "\n".join(
        ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        + ["| " + " | ".join(map(fmt, row)) + " |" for row in rows]
    )


def block(x):
    return "~~~json\n" + dump(x) + "\n~~~"


def report():
    d = read("results.json")
    if json.loads(dump(score())) != d:
        raise ValueError("inconsistent replay")
    data, _, _, answers = verified()
    p = read("prompts.json")
    docs = read("filings.json")
    rows = d["rows"]
    drivers = reconcile(rows)
    keys = [
        "native",
        "stat",
        "v16",
        "adaptive",
        "fixed",
        "v18",
        "prior",
        "ai",
        "no_tail",
        "v17_ai",
        "seasonal",
        "flat",
    ]
    with (ROOT / "cases.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "symbol",
                "cut",
                "published",
                "past",
                "actual",
                "cost",
                "margin",
                "inventory",
                *keys,
                "v18_covered",
                "v18_width",
                "v18_interval_score",
                "v18_energy",
                "independent_energy",
                "filing",
            ]
        )
        for r in rows:
            z = r["intervals"]["v18"]
            w.writerow(
                [
                    r["symbol"],
                    r["cut"],
                    r["published"],
                    r["past"],
                    r["y"],
                    r["c"],
                    r["m"],
                    r["inventory"],
                    *[r["scores"][k] for k in keys],
                    z["cover"],
                    z["width"],
                    z["score"],
                    r["metrics"]["energy"],
                    r["metrics"]["independent"],
                    docs[r["symbol"] + str(r["i"] - 8)]["url"],
                ]
            )
    dest = ROOT / "answers"
    dest.mkdir(exist_ok=True)
    for t in sorted(data):
        lines = [
            f"# {t} · " + data[t]["sector"],
            "[成績表](../TABLES.md) · [完整提示](../prompts.json) · [CLI 原始回覆](../seal.json)",
            "以下單題 JSON 重新序列化，保留可解析原答的數值與說明。所有組共用歷史，V16 另列衍生選單。每個鍵後接 -0 或 -1 即為原答鍵。統計組無 CLI 作答，V17 兩種策略共用原答。",
        ]
        for r in rows:
            if r["symbol"] != t:
                continue
            idx = r["i"] - 8
            pos = r["pos"]
            k = r["keys"]["v18"]
            lines.extend(
                [
                    f"## 第 {idx+1} 輪 · {r['cut']} → [{r['published']}]({docs[t+str(idx)]['url']})",
                    f"批次第 {pos+1} 題。可用過去結果 {r['past']} 筆。",
                    p[k].splitlines()[0],
                    block(json.loads(p[k].splitlines()[1])[pos]),
                    f"實際營收 {r['y']:.5f}，成本 {r['c']:.5f}，毛利率 {r['m']:.5f}%，期末庫存 {r['inventory']:.5f}。",
                    table(keys[:6], [[r["scores"][x] for x in keys[:6]]]),
                ]
            )
            for arm in ("v18", "native", "v17", "v16"):
                key = r["keys"][arm]
                lines.append(f"### {arm} · {key}")
                if arm != "v18":
                    lines.append(p[key].splitlines()[0])
                if arm == "v16":
                    lines.append(block(json.loads(p[key].splitlines()[1])[pos]))
                for j in (0, 1):
                    lines.extend(
                        [
                            f"第 {j+1} 次"
                            + (
                                "（無效，按規則退回基準）"
                                if r["invalid"][arm][j]
                                else ""
                            ),
                            block(answers[key + "-" + str(j)][pos]),
                        ]
                    )
            lines.extend(
                ["V18 最終分布，每列為機率、營收、成本、期末庫存。", block(r["atoms"])]
            )
        (dest / (t + ".md")).write_text("\n\n".join(lines) + "\n")
    lines = [
        "# V18 · 100 題結果",
        "[規則](PROTOCOL.md) · [方法與欄位](METHOD.md) · [逐題 CSV](cases.csv) · [完整 JSON](results.json)",
        "差額為該組減 V18，正數代表 V18 較佳。勝為 V18 勝過該組。區間按公司配對重抽 10,000 次。",
        table(
            ["方法", "CRPS", "差額", "95% 下", "95% 上", "勝題", "勝公司"],
            [
                [k, z["crps"], z["delta"], *z["ci"], z["wins"], z["issuers"]]
                for k in keys
                for z in [d["comparisons"][k]]
            ],
        ),
        "## 風險",
        "80% 中央區間。最差十題各自排序。",
        table(
            [
                "方法",
                "涵蓋",
                "低於下限",
                "高於上限",
                "寬度",
                "區間分數",
                "最差十題 CRPS",
            ],
            [
                [
                    k,
                    *[
                        d["comparisons"][k][v]
                        for v in (
                            "cover",
                            "below",
                            "above",
                            "width",
                            "score",
                            "worst10",
                        )
                    ],
                ]
                for k in keys
            ],
        ),
        "## 各輪與公司原文",
        table(
            ["輪次", *keys[:6]],
            [[j + 1, *[o[k] for k in keys[:6]]] for j, o in enumerate(d["rounds"])],
        ),
        table(
            ["公司", *keys[:6]],
            [
                [f"[{t}](answers/{t}.md)", *[o[k] for k in keys[:6]]]
                for t, o in d["issuers"].items()
            ],
        ),
        "## 重複抽樣",
        "每組 40 次呼叫，每次五題。無效分母 200。V17、V18 此表為混合前提案，V16 是每輪已選擇的分布。",
        table(
            ["提示", "首次", "第二次", "無效", "可見輸出 tokens"],
            [
                [k, *o["crps"], o["invalid"], o["tokens"]]
                for k, o in d["repeat"].items()
            ],
        ),
        "## 財務機制",
        "分數越低越好。turn 為成本除以期末庫存。build、expand、clear 依序為增庫、毛利率上升、庫存與毛利率同降的 Brier 分數。",
        table(
            ["指標", "聯合先驗", "AI 原答", "V18"],
            [
                [
                    key,
                    *[d["metrics"][arm + "_" + key] for arm in ("prior", "ai", "v18")],
                ]
                for key in (
                    "cost",
                    "margin",
                    "inventory",
                    "turn",
                    "build",
                    "expand",
                    "clear",
                    "cost_effect",
                    "margin_effect",
                )
            ],
        ),
        f"兩次 V17 原答有效共 {d['matched']} 題。",
        block(
            {
                k: v
                for k, v in d["metrics"].items()
                if k.startswith(("energy", "matched", "independent", "v17_"))
            }
        ),
        "## 管理層揭露與代理指標",
        "探索性子集。數值為年增百分點，CHD 的價格含組合。每列連結到原申報書。成本與毛利率方向也是年比，與上表季比事件分開解讀。",
        table(
            [
                "申報",
                "營收年增",
                "量",
                "價或組合",
                "匯率",
                "業務變動",
                "成本增",
                "毛利率升",
            ],
            [
                [
                    f"[{x['key']}]({docs[x['key']]['url']})",
                    *[
                        x[k]
                        for k in (
                            "growth",
                            "volume",
                            "price",
                            "fx",
                            "portfolio",
                            "cost_up",
                            "margin_up",
                        )
                    ],
                ]
                for x in drivers
            ],
        ),
    ]
    (ROOT / "TABLES.md").write_text("\n\n".join(lines) + "\n")


if __name__ == "__main__":
    report()
