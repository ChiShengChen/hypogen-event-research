"""Plot successive paired contrasts with their own scales, in US cents per share."""

from html import escape

from ..v27.lock import checked, digest, old
from .data import HERE

INK = "#122f3e"
GRAY = "#475f6c"
SEA = "#007568"
BLUE = "#4148a2"


def signed(value):
    return f"{float(value) * 100:+.2f}".replace("-", "−")


def render():
    report = old.read(HERE / "summary.json")
    diagnostic = old.read(HERE / "diagnostics.json")
    if diagnostic["summary"] != digest(report):
        raise ValueError("Summary mismatch")
    scores, checks = checked(report), checked(diagnostic)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1190" height="686" viewBox="0 0 1190 686" role="img">',
        "<title>V28 與 V29 各自改變了多少 EPS 預測誤差？</title>",
        "<desc>V28 在兩組回放的平均誤差均下降。V29 相對 V28 的兩個區間均跨零，且排除一家公司的結果就會反轉。</desc>",
        '<rect width="1190" height="686" rx="15" fill="white"/>',
        '<g font-family="Noto Sans CJK TC, PingFang TC, Microsoft JhengHei, sans-serif">',
    ]

    def label(x, y, text, size=16, color=INK, weight=400, anchor="start"):
        parts.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" fill="{color}" font-weight="{weight}">{escape(str(text))}</text>'
        )

    def line(x1, y1, x2, y2, color, width=1):
        parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>'
        )

    label(35, 47, "修正去年同期的異常有幫助，保留部分異常的效果仍不確定", 29, INK, 700)
    label(
        36,
        84,
        "每股盈餘平均絕對誤差的差值（美分／股）。負值代表較準，橫線為按公司重抽 10,000 次的 95% 區間。",
        17,
        GRAY,
    )
    for index, (title, color, ticks) in enumerate(
        [
            ("V28 固定修正 − V27.9 原估", SEA, [-40, -30, -20, -10, 0, 10]),
            ("V29 依延續幅度調整 − V28 固定修正", BLUE, [-4, -3, -2, -1, 0, 1]),
        ]
    ):
        y = 140 + 238 * index

        def x(t):
            return round(207 + 485 * (t - ticks[0]) / (ticks[-1] - ticks[0]), 2)

        label(35, y, title, 22, color, 700)
        label(840, y, "平均差", 16, GRAY, 500, "end")
        label(977, y, "較準 / 較差", 16, GRAY, 500, "end")
        label(1154, y, "排除影響最大公司", 16, GRAY, 500, "end")
        line(35, y + 15, 1155, y + 15, "#cfdee2")
        for t in ticks:
            line(x(t), y + 28, x(t), y + 153, "#8199a2" if not t else "#e0e8eb", 2 if not t else 1)
            label(x(t), y + 179, str(t).replace("-", "−"), 15, GRAY, 400, "middle")
        for j, (name, key) in enumerate([("主測試", "calendar"), ("轉移測試", "transfer")]):
            row = scores[key]
            pair = row["adaptive_minus"]["statistical"] if index else checks[key]["v28_minus_original"]
            v = y + 61 + 61 * j
            label(35, v + 6, name, 17, INK, 600)
            label(174, v + 6, f"{row['matched']} 筆", 15, GRAY, 400, "end")
            left, right = [x(a * 100) for a in pair["ci95"]]
            line(left, v, right, v, color, 3)
            for z in (left, right):
                line(z, v - 6, z, v + 6, color, 2)
            parts.append(
                f'<circle cx="{x(float(pair["delta"]) * 100)}" cy="{v}" r="7" fill="{color}" stroke="white" stroke-width="1.7"/>'
            )
            label(840, v + 6, signed(pair["delta"]), 20, color, 700, "end")
            label(977, v + 6, f"{pair['better']} / {pair['worse']}", 17, INK, 500, "end")
            omit = pair["influence"]
            label(1154, v + 6, omit["issuer"] + "   " + signed(omit["omit_delta"]), 17, INK, 500, "end")
    line(35, 595, 1155, 595, "#cfdee2")
    label(
        35, 631, "上下圖的橫軸刻度不同。右欄刪除該公司所有季度後重算差值，其餘公司的預測保持不變。", 16, GRAY
    )
    label(
        35, 661, "兩組各自採用相同的查證路徑。較準與較差只計入誤差有變化的季度。圖中均為歷史回放。", 16, GRAY
    )
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
