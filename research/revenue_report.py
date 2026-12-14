"""Generate the static figure and a stand-alone, source-linked replay."""

import csv, json
from research.revenue_panel import ROOT, SOURCE, panel, STAGES, packet


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


names = [
    "營收扣除另列項",
    "再給匯率",
    "再給銷量",
    "再給價格區間",
    "改給精確價格",
    "四項全部揭露",
]


def figure():
    rows = read(ROOT / "stages.csv")
    out = [
        """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 436" width="920" height="436" role="img" aria-label="給價格區間後25案有唯一主因，完整揭露後41案唯一、15案並列">
    <rect width="920" height="436" fill="#f7f9f7" rx="14"/>
    <g font-family="Noto Sans CJK TC,Microsoft JhengHei,sans-serif" fill="#122f40">
    <text x="32" y="44" font-weight="700" font-size="25">揭露多少資訊，才足以判斷營收變動的唯一主因？</text>
    <text x="32" y="77" font-size="15" fill="#426271">56 筆事業部季度資料　｜　每格一案，依可辨識狀態排序</text>
    <g font-size="14"><rect x="600" y="64" width="16" height="14" fill="#007668"/><text x="622" y="77">唯一主因</text>
    <rect x="722" y="64" width="16" height="14" fill="#d2dfe4"/><text x="744" y="77">多項可能或並列</text></g>"""
    ]
    for i, (name, r) in enumerate(zip(names, rows, strict=True)):
        n = int(r["unique"])
        y = 108 + 44 * i
        out.append(f'<text x="32" y="{y+18}" font-size="16">{name}</text>')
        for j in range(56):
            col = "#007668" if j < n else "#d2dfe4"
            out.append(
                f'<rect x="{195+11*j}" y="{y}" width="9" height="23" rx="2" fill="{col}"/>'
            )
        out.append(
            f'<text x="885" y="{y+19}" font-size="17" font-weight="700" text-anchor="end">{n} / 56</text>'
        )
    out.append(
        """<path d="M32 380H888" stroke="#c9d9dc"/><text x="32" y="411" font-size="15" fill="#365561">完整揭露後的 15 案均為公布精度下的並列。主因按貢獻絕對值排名，含負向影響。</text></g></svg>"""
    )
    return "\n".join(out)


def report():
    data = []
    actions = {
        (r["id"], r["stage"]): r["asked"]
        for r in read(ROOT / "queries.csv")
        if r["policy"] == "adaptive"
    }
    ws = read(ROOT / "witnesses.csv")
    for c, row in zip(panel(), read(SOURCE), strict=True):
        steps = []
        for s, known in STAGES.items():
            x = packet(c, known, s == "coarse")
            w = {
                r["possible"]: [float(r[k]) for k in "PVMF"]
                for r in ws
                if (r["id"], r["stage"]) == (c["id"], s)
            }
            steps.append([x, w, actions.get((c["id"], s))])
        data.append([c, row["net"], row["other"], row["url"], steps])
    template = (ROOT / "template.html").read_text()
    payload = json.dumps(
        [names, data], ensure_ascii=False, separators=(",", ":")
    ).replace("<", r"\u003c")
    return template.replace("/*DATA*/", payload).replace("<!--FIGURE-->", figure())


if __name__ == "__main__":
    (ROOT / "disclosure.svg").write_text(figure())
    (ROOT / "report.html").write_text(report())
