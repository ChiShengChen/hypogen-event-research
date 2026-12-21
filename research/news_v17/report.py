"""Render transcripts and tables directly from the verified replay."""

import csv
import json
from .score import verified, score, ARMS
from .trial import ROOT, read


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def table(header, rows):
    return "\n".join(
        ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
        + [
            "| "
            + " | ".join(str(x) if type(x) != float else f"{x:.5f}" for x in row)
            + " |"
            for row in rows
        ]
    )


def generate():
    results = read("results.json")
    if json.loads(json.dumps(score())) != results:
        raise ValueError("replay mismatch")
    data, _, _, answers = verified()
    prompts = read("prompts.json")
    directory = ROOT / "answers"
    directory.mkdir(exist_ok=True)
    keys = list(results["test"]["crps"])
    cases = results["rows"]
    with (ROOT / "cases.csv").open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(
            [
                "issuer",
                "split",
                "cut",
                "published",
                "actual",
                "group",
                "weight",
                "n_past",
                *keys,
                "gain",
                "mask_gain",
            ]
        )
        for r in cases:
            sel = r["selection"]
            writer.writerow(
                [
                    r["symbol"],
                    "test" if r["i"] > 8 else "warmup",
                    r["cut"],
                    r["published"],
                    r["y"],
                    sel["key"],
                    sel["weight"],
                    sel["n"],
                    *[r["scores"][k] for k in keys],
                    r["gain"],
                    r["mask_gain"],
                ]
            )
    for t in sorted(data):
        lines = [
            f"# {t} · {data[t]['sector']}",
            "首題僅校準。下列為匿名四題批次的單題 JSON，重新序列化，文字與數值取自首答。完整空白、指令、填充與無法解析的原文見 [prompts](../prompts.json) 和 [seal](../seal.json)。每個鍵後加 -0 或 -1 取得兩次原文。",
        ]
        for r in cases:
            if r["symbol"] != t:
                continue
            i = r["i"]
            a, b = data[t]["rows"][i : i + 2]
            lines.extend(
                [
                    f"## [{'校準' if i==8 else '測試'} {r['cut']}]({a['url']}) → [{r['published']}]({b['url']})",
                    f"批次第 {r['pos']+1} 題。實際營收指數 {r['y']:.5f}。AI 權重 {r['selection']['weight']:.4f}。",
                    table(keys, [[r["scores"][k] for k in keys]]),
                ]
            )
            for arm in ARMS:
                key = r["keys"][arm]
                lines.append(f"### {arm} · {key}")
                if arm in ("full", "masked", "v16"):
                    lines.append(
                        "~~~json\n"
                        + dump(json.loads(prompts[key].splitlines()[1])[r["pos"]])
                        + "\n~~~"
                    )
                else:
                    lines.append("輸入數值同 full。")
                for j in range(2):
                    raw = answers[key + "-" + str(j)][r["pos"]]
                    lines.append(
                        f"第 {j+1} 次"
                        + (
                            "（未通過檢查，使用預設退路）"
                            if r["invalid"][arm][j]
                            else ""
                        )
                        + "\n\n~~~json\n"
                        + dump(raw)
                        + "\n~~~"
                    )
            lines.append(
                "V17 最終分布 [機率,營收指數]\n\n~~~json\n"
                + dump(r["forecast"])
                + "\n~~~"
            )
        (directory / (t + ".md")).write_text("\n\n".join(lines) + "\n")
    mean = results["test"]
    lines = [
        "# V17 · 2026 年測試",
        "CRPS 越小越好。勝、平為 V17 相對該列的題數。差額是對照減 V17，正數代表 V17 得分較低。每家公司等權重，以公司為單位重抽 10,000 次。區間未涵蓋跨公司共同衝擊或重新訓練的不確定性。",
        table(
            ["組別", "CRPS", "勝", "平", "差額", "95% 區間"],
            [
                [
                    k,
                    mean["crps"][k],
                    mean["wins"][k],
                    mean["ties"][k],
                    mean["crps"][k] - mean["crps"]["v17"],
                    (
                        ", ".join(
                            f"{x:.5f}" for x in results["intervals"][k]["interval"]
                        )
                        if k in results["intervals"]
                        else ""
                    ),
                ]
                for k in keys
            ],
        ),
        "## 獨立重複",
        "每列 40 次四題呼叫。無效分母 160，gap 為兩次 CRPS 絕對差平均。合併改善為兩次分數平均減去合併分布的分數。full 與 masked 尚未混合統計。",
        table(
            ["組別", "首次", "第二次", "gap", "合併改善", "無效", "輸出 tokens"],
            [[k, *v.values()] for k, v in results["repeat"].items()],
        ),
    ]
    small = ["stat", "native", "v15", "v16", "full", "v17"]
    for key, title in [
        ("groups", "條件"),
        ("by_round", "輪次"),
        ("issuers", "公司與原文"),
    ]:
        lines.extend(
            [
                "## " + title,
                "遮蔽差為 masked 減 full。",
                table(
                    ["組別", "題數", *small, "AI 權重", "統計減 V17", "遮蔽差"],
                    [
                        [
                            f"[{k}](answers/{k}.md)" if key == "issuers" else k,
                            v["n"],
                            *[v["crps"][x] for x in small],
                            v["weight"],
                            v["ai_gain"],
                            v["mask_gain"],
                        ]
                        for k, v in results[key].items()
                    ],
                ),
            ]
        )
    lines.extend(
        [
            "## 次要診斷",
            "詳細定義見 [USAGE](USAGE.md)。",
            "~~~json\n"
            + json.dumps(
                {
                    k: results[k]
                    for k in ("diagnostics", "component_n", "components", "invalid_all")
                },
                indent=2,
            )
            + "\n~~~",
        ]
    )
    (ROOT / "TABLES.md").write_text("\n\n".join(lines) + "\n")


if __name__ == "__main__":
    generate()
