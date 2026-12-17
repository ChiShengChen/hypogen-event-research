"""Draw the primary policy result, uncertainty and an explicitly post-hoc step check."""

from html import escape

from ..v27.lock import checked, old
from .data import HERE

INK, GRAY, TEAL, BLUE, RED = "#162f40", "#486376", "#036d5c", "#365895", "#a64128"
ARMS = [
    ("v32", "V32  實績校準"),
    ("v31", "V31  風險重排"),
    ("v30", "V30  原策略"),
    ("higher", "固定門檻 0.02"),
    ("quarter", "原估改善 × ¼"),
    ("free", "只停手或重估"),
]


def render():
    report = old.read(HERE / "summary.json")
    diag = old.read(HERE / "diagnostics.json")
    all_results = checked(report)
    q = all_results["primary"]
    stats = q["arms"]
    check = diag["summary"]
    checked(diag)
    if (
        report["sources"] != diag["sources"]
        or diag["omitted"] != q["v32_minus"]["v31"]["influence"]["issuer"]
    ):
        raise ValueError("Mismatched diagnostics")
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="930" viewBox="0 0 1200 930" role="img">',
        "<title>實績校準增加了查證次數，含成本的預測誤差差異仍不確定</title>",
        "<desc>上方呈現六種方法的讀取次數與誤差。下方呈現 V32 與 V31 的配對差和分步診斷。</desc>",
        '<rect width="1200" height="930" fill="#fff"/>',
        '<g font-family="Noto Sans CJK TC,PingFang TC,Microsoft JhengHei,sans-serif">',
    ]

    def text(x, y, s, size=18, color=INK, weight=400, align="start"):
        parts.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{align}" font-weight="{weight}">{escape(str(s))}</text>'
        )

    def line(x, y, x2, y2, color="#dae5eb", width=1):
        parts.append(f'<line x1="{x}" x2="{x2}" y1="{y}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>')

    def rect(x, y, w, h, c):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" fill="{c}"/>')

    def dot(x, y, r, c):
        parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')

    text(
        42,
        44,
        "HYPOGEN   /   V32                                        歷史回放    ·    下一季稀釋 EPS",
        17,
        TEAL,
        700,
    )
    extra = q["v32_minus"]["v31"]["reads"]
    text(40, 96, f"多查 {extra} 次，能讓預測更準嗎？", 36, INK, 700)
    text(
        42,
        137,
        f"共 {q['eligible']} 筆預測，{q['issuers']} 家公司的 {q['matched']} 筆有實績。每次追加按 0.01 美元／股計入成本，未配對與失敗也計費。",
        19,
        GRAY,
    )
    line(40, 163, 1160, 163, INK, 2)
    text(55, 197, "策略", 18, GRAY, 600)
    text(300, 197, "追加查證次數", 18, GRAY, 600)
    for x, s in [(745, "第二次追加"), (941, "平均絕對誤差"), (1144, "含成本誤差 ↓")]:
        text(x, 197, s, 18, GRAY, 600, "end")
    peak = max(r["attempts"] for r in stats.values())
    for i, (arm, label) in enumerate(ARMS):
        a = stats[arm]
        y = 239 + 48 * i
        color = TEAL if i == 0 else BLUE if i == 1 else INK
        strong = 700 if i < 2 else 400
        if i < 2:
            rect(40, y - 31, 1120, 46, "#e7f5f0" if i == 0 else "#edf2fa")
        text(55, y, label, 20, color, strong)
        rect(300, y - 15, 229, 12, "#e2e9ec")
        rect(300, y - 15, round(229 * a["attempts"] / peak, 2), 12, color if i < 2 else "#7f94a4")
        for x, s in [
            (585, a["attempts"]),
            (745, a["second"]),
            (941, f"{float(a['mae']):.6f}"),
            (1144, f"{float(a['objective']):.6f}"),
        ]:
            text(x, y, s, 20, color, strong, "end")
    line(40, 505, 1160, 505, INK, 2)
    text(43, 555, "含成本誤差差值與 95% 區間", 24, INK, 700)
    text(43, 590, "V32 減 V31，負值代表 V32 誤差較低。", 17, GRAY)
    line(642, 533, 642, 837)

    def at(x):
        return round(144 + (x + 0.05) * 4000, 2)

    for tick in (-0.04, -0.02, 0, 0.02):
        x = at(tick)
        line(x, 617, x, 781, GRAY if tick == 0 else "#dce6ea", 2 if tick == 0 else 1)
        text(x, 808, f"{tick:+.2f}" if tick else "0", 16, GRAY, 400, "middle")
    for i, (scope, title) in enumerate([("primary", "兩批合併"), ("block1", "第一批"), ("block2", "第二批")]):
        result = all_results[scope]["v32_minus"]["v31"]
        value = float(result["objective"])
        lo, hi = result["ci95"]["objective"]
        y = 644 + 56 * i
        col = TEAL if not i else BLUE
        text(43, y + 6, title, 18, col, 600)
        line(at(lo), y, at(hi), y, col, 3)
        for bound in (lo, hi):
            line(at(bound), y - 7, at(bound), y + 7, col, 2)
        dot(at(value), y, 7, col)
        text(605, y + 6, f"{value:+.5f}", 19, col, 600, "end")
    text(43, 841, "以公司為單位配對重抽 10,000 次，三個區間都跨零。", 16, GRAY)
    text(677, 555, "第二次追加的改善集中在一家公司", 23, INK, 700)
    text(677, 590, "事後分析，列出已配對查證的單步平均改善。", 17, GRAY)
    for x, label in [(861, "預估"), (992, "實際"), (1152, "排除 " + diag["omitted"] + " 後")]:
        text(x, 643, label, 17, GRAY, 500, "end")
    for i, title in enumerate(("第一次", "第二次"), 1):
        y = 646 + i * 51
        raw = check[f"all_{i}"]
        rest = check[f"remaining_{i}"]
        line(677, y - 33, 1156, y - 33)
        text(677, y, title, 18, INK, 600)
        for x, v in [(861, raw["prediction"]), (992, raw["realization"]), (1152, rest["realization"])]:
            text(x, y, f"{float(v):+.5f}", 18, RED if float(v) < 0 else INK, 600, "end")
    text(677, 801, "改善為正代表較準，尚未扣除查證成本。", 16, GRAY)
    text(677, 838, "每步均與當下停手或重估相比。", 16, GRAY)
    rect(40, 867, 1120, 47, "#edf4f6")
    diff = q["v32_minus"]["v31"]["influence"]
    text(
        57,
        898,
        f"排除 {diag['omitted']} 的 {diff['matched']} 筆配對後，V32 相對 V31 的含成本誤差差值變為 {float(diff['omit_objective']):+.5f} 美元／股。",
        19,
        INK,
        600,
    )
    return "\n".join([*parts, "</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
