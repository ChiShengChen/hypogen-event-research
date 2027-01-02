"""Build auditable paired tables linked to all 20 raw transcript groups."""

from .trial import read

NAMES = dict(
    native="原生 Astra",
    empirical="四季等權統計",
    stat="V15 轉折統計",
    v15="V15",
    raw="V16 只採 AI 選案",
    half="固定混合 50%",
    v16="V16 自適應",
    masked="遮蔽後只採 AI",
    masked_policy="遮蔽後固定原權重",
    guide="財測中點",
)


def render():
    r = read("results.json")
    data = read("releases.json")
    print("# V16 · 配對評分表\n")
    print(
        "CRPS 越低越好。營收、成本均以當期營收為 100，毛利率用百分點。各表增益為參考組損失減去待評估組損失，正值代表改善。\n"
    )
    a = r["all"]
    print("| 方法 | 平均 CRPS | V16 勝 | 平 | 負 |\n|---|---:|---:|---:|---:|")
    for k, v in NAMES.items():
        w = a["wins"][k]
        t = a["ties"][k]
        print(f"| {v} | {a['crps'][k]:.5f} | {w} | {t} | {100-w-t} |")
    print("\n## 公司與逐題原答\n")
    print("點選代號查看該公司的五題資料、原答、遮蔽對照與結果。\n")
    print(
        "| 代號 | 產業 | 原生 | 等權 | 轉折 | V15 | V16 | 相對轉折增益 |\n|---|---|---:|---:|---:|---:|---:|---:|"
    )
    for t, v in r["by_issuer"].items():
        vals = " | ".join(
            f"{v['crps'][k]:.4f}" for k in ["native", "empirical", "stat", "v15", "v16"]
        )
        print(
            f"| [{t}](answers/{t}.md) | {data[t]['sector']} | {vals} | {v['ai_gain']:+.4f} |"
        )
    print("\n## 條件增量效益\n")
    print(
        "shift 表示 V15 的偏差轉折規則觸發。similar 表示當期輔助值除以營收後，與最近似的歷史比例差距不超過 0.10。相對轉折增益比較自適應與統計，原始證據增益比較遮蔽與未遮蔽的選案。\n"
    )
    for group, name in [
        ("by_condition", "事先定義的狀態"),
        ("by_field", "輔助資料"),
        ("by_round", "各公司預測輪次"),
    ]:
        print(
            f"### {name}\n\n| 分組 | n | 轉折統計 | V16 | 相對轉折增益 | 原始證據增益 | 固定權重證據增益 |\n|---|---:|---:|---:|---:|---:|---:|"
        )
        for k, v in r[group].items():
            print(
                f"| {k} | {v['n']} | {v['crps']['stat']:.4f} | {v['crps']['v16']:.4f} | {v['ai_gain']:+.4f} | {v['mask_gain']:+.4f} | {v['policy_mask_gain']:+.4f} |"
            )
        print()
    print("## 公司層級敏感度\n")
    print(
        "以公司為單位重抽 10,000 次，每次保留整家公司五季資料。區間是既有配對損失的描述性百分位數。逐一移除公司也只重算均值，未重新訓練政策，無法消除共同景氣與跨公司學習相依性。\n"
    )
    print(
        "| 參考方法 | V16 平均增益 | 勝出公司數 | 95% 重抽區間 | 移除一家後範圍 |\n|---|---:|---:|---|---|"
    )
    for k, v in r["sensitivity"].items():
        fmt = lambda xs: " ～ ".join(f"{x:+.4f}" for x in xs)
        print(
            f"| {NAMES[k]} | {v['gain']:+.4f} | {v['wins']}/20 | {fmt(v['descriptive_interval'])} | {fmt(v['omit_one'])} |"
        )


if __name__ == "__main__":
    render()
