"""Render the numerical hypotheses without claiming observed causes."""

LABELS = {
    "recent": "沿用最近一季",
    "carry": "延續營收與成本年增、保留其餘負擔的年變化",
    "growth": "延續營收年增、維持最近一季費用率",
    "seasonal": "回到去年同期水準",
    "two_year__fixed": "沿用兩年平均季節變化、固定其餘營運負擔金額",
    "learned__shared": "採模型估計營收、成本率與其餘負擔率各取最近一季和去年同期平均",
    "center": "歷史變動模型的中心估計",
    "r1": "歷史情境中心",
    "damped": "年增幅度折半",
}
FIELDS = {"R": "營收", "C": "銷售成本", "O": "營業利益", "E": "其餘營運淨負擔"}
TERMS = {
    "sales": "營收變動",
    "cost_share": "銷售成本率變動",
    "other_share": "其餘負擔率變動",
}


def label(key):
    return LABELS.get(key, "歷史聯合變動情境 " + key)


def brief(result):
    q = result["next_question"]
    picks = result["picks"]
    lines = [
        "Hypogen R4 ｜ 單位為百萬美元",
        "命中版選擇「"
        + label(picks["hit"])
        + "」，誤差版選擇「"
        + label(picks["error"])
        + "」。",
        f"優先查核{FIELDS[q['field']]}是否低於 {q['threshold']:.6g}。若低於此值，與 {len(q['below'])} 個情境方向一致。",
        "以下為條件假說。各項貢獻是會計分解，無法單獨確立因果。",
    ]
    for n, card in result["candidates"].items():
        f, test, b = card["forecast"], card["test"], card["bridge"]
        side = "高於" if test["predicted_side"] == "above" else "低於"
        terms = "、".join(f"{TERMS[k]} {v:+.4f}" for k, v in b["terms"].items())
        lines.extend(
            (
                "",
                label(n),
                f"預估營收 {f['R']:.4f}，營業利益 {f['O']:.4f}，較上季變化 {b['delta']:+.4f}。",
                terms + "。",
                f"相對「{label(test['alternative'])}」，此情境預期{FIELDS[test['field']]}{side} {test['threshold']:.8g}。",
            )
        )
    return "\n".join(lines)
