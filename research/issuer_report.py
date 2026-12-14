"""Build an offline, fully embedded transfer audit from the published CSVs."""

import csv
import json
from research.issuer_transfer import ROOT, raw

LABELS = {
    "astra": "原生 Astra",
    "price": "固定問價格",
    "mix": "固定問 M",
    "decision": "高斯決策效用",
    "information": "高斯資訊增益",
    "falsify": "高斯反證",
    "uniform": "均勻決策效用",
}


def read(file):
    with (ROOT / (file + ".csv")).open() as f:
        return list(csv.DictReader(f))


def figure():
    summary = {
        (r["method"], r["group"]): r for r in read("summary") if r["issuer"] == "all"
    }
    svg = [
        """<svg width="960" height="508" viewBox="0 0 960 508" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="新公司一次追問後的主因辨識結果">
<rect width="960" height="508" rx="16" fill="#f1f6f6"/>
<g font-family="Noto Sans CJK TC,Microsoft JhengHei,sans-serif" fill="#163342" font-size="17">
<text x="32" y="45" font-size="25" font-weight="700">初判跟著錯誤提示走，問一次能救回多少？</text>
<text x="32" y="79" font-size="16">三家公司共 52 筆分部或集團資料。每筆有三種提示條件，每種方法只取得一個答案。</text>
<g font-weight="700"><text x="212" y="123">初判採信錯誤提示</text><text x="588" y="123">全部提示條件</text></g>"""
    ]
    for j, (m, name) in enumerate(LABELS.items()):
        y = 146 + j * 43
        color = {"price": "#2e6397", "decision": "#007764"}.get(m, "#596f7e")
        svg.append(
            f'<text x="32" y="{y+18}" fill="{color}" font-weight="600">{name}</text>'
        )
        for x, g in [(212, "followed_wrong"), (588, "all")]:
            d = summary[m, g]
            n = int(d["n"])
            h = int(d["hit"])
            width = 215 * h / n
            svg.append(
                f'<rect x="{x}" y="{y}" width="215" height="25" rx="3" fill="#d9e5e6"/><rect x="{x}" y="{y}" width="{width:.2f}" height="25" rx="3" fill="{color}"/><text x="{x+228}" y="{y+19}">{h} / {n}</text>'
            )
    svg.append(
        '<path d="M32 455H928" stroke="#bfd1d3"/><text x="32" y="486" font-size="15">每列由同一個 Astra 模型更新首選。左欄是右欄的子集。三家公司對 M、F 的定義略有差異。</text></g></svg>'
    )
    return "\n".join(svg)


def payload():
    audit = {r["id"]: r for r in read("audit")}
    links = {r["id"]: r["url"] for r in raw()}
    pairs = {r["id"]: r for r in read("pair_cases") if r["cohort"] == "transfer"}
    panels = {}
    for r in read("matrix"):
        i, c = r["id"], r["cue"]
        p = panels.setdefault(
            (i, c),
            dict(
                id=i,
                c=c,
                first=r["first"],
                neutral=r["neutral_first"],
                questions={},
                policies={},
            ),
        )
        p["questions"][r["letter"]] = [
            r[k] for k in ("question", "answer", "top", "hit", "gold", "confidence")
        ]
    for r in read("outcomes"):
        panels[r["id"], r["cue"]]["policies"][r["method"]] = [r["letter"], r["optimal"]]
    details = {}
    for i, r in audit.items():
        if i not in pairs:
            continue
        details[i] = dict(
            **r, url=links[i], pair=pairs[i]["pair"], choice=pairs[i]["chosen_top"]
        )
    delta = next(
        r
        for r in read("paired")
        if r["scope"] == "all"
        and r["group"] == "followed_wrong"
        and r["b"] == "price"
        and r["metric"] == "hit"
    )
    return dict(cases=details, panels=list(panels.values()), names=LABELS, delta=delta)


if __name__ == "__main__":
    svg = figure()
    (ROOT / "results.svg").write_text(svg)
    data = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace(
        "<", r"\u003c"
    )
    (ROOT / "report.html").write_text(
        (ROOT / "template.html")
        .read_text()
        .replace("<!--FIG-->", svg)
        .replace("/*DATA*/", data)
    )
