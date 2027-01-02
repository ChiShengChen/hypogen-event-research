"""Render all sealed answers by issuer. Match exact batches by prompt IDs."""

from .trial import read, packet, show
from .score import verified
import json
import sys
import csv


def render(symbol):
    data, _, decoded, _ = verified()
    cases = read("results.json")["cases"]
    print(f"# {symbol} · {data[symbol]['sector']}\n")
    print(
        "日期與公司在揭盲時補上。原始批次識別碼可回查 prompts.json 和 seal.json。案例內的數值與文字取自原答，重新排版為 JSON。\n"
    )
    for r in cases:
        if r["symbol"] != symbol:
            continue
        f = packet(data[symbol], r["i"])
        print(f"## {r['cut']} → {r['published']}\n")
        print("### V16 題目資料\n")
        print(
            "```json\n"
            + json.dumps(show(f, "bridge"), ensure_ascii=False, indent=2)
            + "\n```\n"
        )
        for arm, name in [
            ("native", "原生 Astra"),
            ("v15", "V15"),
            ("bridge", "V16"),
            ("masked", "V16 遮蔽當期輔助欄位"),
        ]:
            key = r["keys"][arm]
            answer = decoded[key][r["pos"]]
            print(f"### {name} · {key} · 第 {r['pos']+1} 題\n")
            print(
                "```json\n"
                + json.dumps(answer, ensure_ascii=False, indent=2)
                + "\n```\n"
            )
        print(
            f"實際營收 {r['y']:.4f}，實際成本 {r['cost']:.4f}，毛利率 {r['margin_pp']:.2f}%。可用往績 {r['selection']['n']} 題，AI 權重 {r['used']:.0%}。\n"
        )
        print("| 原生 | 統計 | V15 | V16 | V16 遮蔽 |\n|---:|---:|---:|---:|---:|")
        print(
            "| "
            + " | ".join(
                f"{r['scores'][k]:.4f}"
                for k in ("native", "stat", "v15", "v16", "masked_policy")
            )
            + " |\n"
        )


def table():
    cases = read("results.json")["cases"]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "issuer",
            "cutoff",
            "published",
            "actual",
            "condition",
            "past_n",
            "last_training",
            "ai_weight",
            *cases[0]["scores"],
            "stat_minus_v16",
            "masked_minus_raw",
        ]
    )
    for r in cases:
        writer.writerow(
            [
                r["symbol"],
                r["cut"],
                r["published"],
                r["y"],
                r["selection"]["key"],
                r["selection"]["n"],
                r["last_training"],
                r["used"],
                *r["scores"].values(),
                r["gain"],
                r["mask_gain"],
            ]
        )


if __name__ == "__main__":
    if sys.argv[1] == "csv":
        table()
    else:
        render(sys.argv[1])
