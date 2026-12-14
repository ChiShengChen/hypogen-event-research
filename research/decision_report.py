"""Public, self-contained results with inspectable numeric hypotheses."""

import csv, json
from research.decision_inputs import ROOT, AUTO
from research.revenue_panel import SOURCE
from research.decision_utility import METHODS
from research.prior_probe import ABC, CUES


def load(name):
    with (ROOT / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def figure():
    d = {(r["source"], r["policy"]): r for r in load("summary") if r["group"] == "all"}
    out = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="980" height="455" viewBox="0 0 980 455" role="img" aria-label="五種選題方式的最終主因命中數">
    <rect width="980" height="455" rx="14" fill="#f3f7f7"/>
    <g font-family="Noto Sans CJK TC,Microsoft JhengHei,sans-serif" fill="#173746">
    <text x="34" y="45" font-size="25" font-weight="700">追問一次後，Astra 能選對幾次營收主因？</text>
    <text x="34" y="78" font-size="15" fill="#486173">每筆財報在三種提示下各測一次。每列只改變怎麼選題，回答者與資訊預算相同。</text>
    <g font-size="17" font-weight="700"><text x="216" y="125">消費品　56 筆 × 3</text><text x="604" y="125">汽車　8 筆 × 3</text></g>"""
    ]
    for i, (m, label) in enumerate(
        zip(
            METHODS,
            [
                "原生 Astra",
                "最大反證機率",
                "最大資訊增益",
                "決策效用 · 均勻",
                "決策效用 · 高斯",
            ],
        )
    ):
        y = 147 + i * 49
        color = ["#536b7a", "#536b7a", "#536b7a", "#235b99", "#007661"][i]
        out.append(
            f'<text x="34" y="{y+21}" font-size="17" fill="{color}" font-weight="600">{label}</text>'
        )
        for x, s in [(216, "original"), (604, "auto")]:
            r = d[s, m]
            ratio = int(r["hit"]) / int(r["n"])
            out.append(
                f"""<rect x="{x}" y="{y}" width="226" height="28" rx="3" fill="#d9e4e8"/>
            <rect x="{x}" y="{y}" width="{226*ratio:.2f}" height="28" rx="3" fill="{color}"/>
            <text x="{x+238}" y="{y+21}" font-size="17" font-weight="600">{r['hit']} / {r['n']}</text>"""
            )
    out.append(
        """<line x1="34" x2="946" y1="396" y2="396" stroke="#c5d6db"/>
    <text x="34" y="428" font-size="15">高斯先驗為事先指定的敏感度組。每組皆可能有多題並列最佳，主表按既定選單順序解決並列。</text></g></svg>"""
    )
    return "\n".join(out)


def payload():
    with SOURCE.open() as f:
        source = {f"S{i:02}": r for i, r in enumerate(csv.DictReader(f), 1)}
    with AUTO.open() as f:
        source.update(
            {
                r["id"]: dict(r, issuer="Renault", segment="Automotive")
                for r in csv.DictReader(f)
            }
        )
    outcomes = {(r["id"], r["cue"], r["policy"]): r for r in load("outcomes")}
    expanded = {(r["id"], r["cue"]): r for r in load("expanded")}
    fixed = {(r["id"], r["cue"]): r for r in load("fixed")}
    branches = {(r["id"], r["letter"], r["answer"]): r for r in load("branches")}
    truth = {(r["id"], r["letter"]): r for r in load("matrix")}
    out = []
    for i, r in source.items():
        decisions = []
        for c in CUES:
            pack = [outcomes[i, c, m] for m in METHODS]
            ext = expanded[i, c]
            ref = fixed[i, c]
            decisions.append(
                [
                    pack[0]["first"],
                    [
                        [o[k] for k in ["letter", "answer", "top", "hit", "co_optimal"]]
                        for o in pack
                    ],
                    [ext[k] for k in ("query", "answer", "top", "hit", "changed")],
                    [ref[k] for k in ("answer", "top", "hit")],
                ]
            )
        options = []
        for l in ABC:
            t = truth[i, l]
            sides = []
            for answer in ["no", "yes"]:
                v = branches[i, l, answer]
                sides.append(
                    [v["n"], v["best"], v["local_best"], [v[k] for k in "PVMF"]]
                )
            options.append([t["question"], t["answer"], t["top"], t["hit"], sides])
        out.append(
            [
                i,
                r,
                truth[i, "A"]["actual"],
                int(branches[i, "A", "yes"]["units_per_pp"]),
                decisions,
                options,
            ]
        )
    return out


def controls():
    pairs = {
        (r["source"], r["group"]): r
        for r in load("exploratory_pairs")
        if r["a"] == "local" and r["b"] == "fixed"
    }
    rows = []
    for src, industry in [("original", "消費品"), ("auto", "汽車")]:
        for cue, label in zip(
            (*CUES, "all"), ("無提示", "價格主導", "組合主導", "三種合計")
        ):
            r = pairs[src, cue]
            result = [
                industry,
                label,
                r["a_correct"] + " / " + r["n"],
                r["b_correct"] + " / " + r["n"],
                r["wins"] + " / " + r["losses"],
            ]
            tag = "th" if cue == "all" else "td"
            rows.append(
                "<tr>" + "".join(f"<{tag}>{item}</{tag}>" for item in result) + "</tr>"
            )
    return "".join(rows)


if __name__ == "__main__":
    svg = figure()
    (ROOT / "results.svg").write_text(svg)
    data = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    (ROOT / "report.html").write_text(
        (ROOT / "template.html")
        .read_text()
        .replace("<!--GRAPH-->", svg)
        .replace("<!--COMPARISON-->", controls())
        .replace("/*ROWS*/", data)
    )
