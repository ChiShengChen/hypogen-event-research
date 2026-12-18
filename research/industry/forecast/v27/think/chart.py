"""Plot the trade-off between paid reads and adjusted loss, using only the released scores."""

from html import escape
from math import ceil

from ..lock import old
from .data import HERE, folder
from .freeze import PRIMARY

NAMES = {"fresh": "新公司｜Q1 → Q2", "temporal": "新公司｜Q2 → Q3", "followup": "補充組｜Q2 → Q3"}
INK = "#173442"
TEAL = "#006F68"
MUTED = "#516778"
GRAY = "#B1C4CF"


def render():
    data = {k: old.read(folder(k) / "results.json") for k in NAMES}
    trials = {k: r["trials"][PRIMARY] for k, r in data.items()}
    estimates = {k: t["comparisons"]["joint_minus_v278"] for k, t in trials.items()}
    radius = max(1, ceil(max(abs(float(v)) * 100 for e in estimates.values() for v in e["adjusted_ci95"])))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="555" viewBox="0 0 1120 555" role="img">',
        "<title>V27.9 重估與追加查證，和 V27.8 的配對比較</title>",
        '<rect width="1120" height="555" rx="14" fill="#FFFFFF"/>',
        '<g font-family="Noto Sans CJK TC, PingFang TC, Microsoft JhengHei, sans-serif">',
    ]

    def text(x, y, s, size=16, color=INK, weight=400, align="start"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" text-anchor="{align}" fill="{color}">{escape(str(s))}</text>'
        )

    def line(x, y, x2, y2, color=GRAY, width=1):
        parts.append(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>')

    def pos(value):
        return round(795 + float(value) * 100 * 164 / radius, 2)

    text(34, 45, "少查幾次，預測誤差有何變化？", 27, weight=700)
    text(
        34,
        78,
        "每次追加查證折算 1 美分／股，重估不計費。右側為 V27.9 減去 V27.8，負值代表新版較好。",
        17,
        MUTED,
    )
    text(34, 126, "可核對／入選", 16, MUTED)
    text(250, 126, "追加次數", 16, MUTED)
    text(630, 126, "成本調整後誤差差值與 95% 區間（美分／股）", 16, MUTED)
    for x in (-radius, 0, radius):
        pixel = pos(x / 100)
        line(pixel, 166, pixel, 452, GRAY if x else MUTED, 1 if x else 1.5)
        text(pixel, 155, x, 14, MUTED, align="middle")
    for i, (k, title) in enumerate(NAMES.items()):
        y = 205 + 100 * i
        r = data[k]
        metrics = trials[k]["methods"]
        line(34, y - 43, 1086, y - 43, "#DEE7EA")
        text(34, y - 4, title, 17, weight=600)
        text(34, y + 24, f"{r['matched']} / {r['n']} 家", 16, MUTED)
        for j, (arm, name, c) in enumerate([("v278", "V27.8", MUTED), ("joint", "V27.9", TEAL)]):
            base = y - 13 + j * 32
            text(250, base + 6, name, 16, c, 600)
            count = metrics[arm]["extra"]
            width = round(224 * count / r["n"], 2)
            parts.append(f'<rect x="312" y="{base - 8}" width="224" height="16" rx="3" fill="#EFF4F5"/>')
            parts.append(f'<rect x="312" y="{base - 8}" width="{width}" height="16" rx="3" fill="{c}"/>')
            text(550, base + 6, count, 16, c, 600)
        e = estimates[k]
        lo, hi = e["adjusted_ci95"]
        point = e["adjusted_delta"]
        line(pos(lo), y, pos(hi), y, TEAL, 2.5)
        for x in (lo, hi):
            line(pos(x), y - 7, pos(x), y + 7, TEAL, 2)
        parts.append(f'<circle cx="{pos(point)}" cy="{y}" r="6" fill="{TEAL}"/>')
        text(1084, y + 5, f"{float(point) * 100:+.2f}", 18, TEAL, 700, "end")
    line(34, 458, 1086, 458, "#DEE7EA")
    text(
        34,
        491,
        "長條以各組查證上限為滿格，不含每家公司共同查詢的一次營收。區間以固定決策做 10,000 次公司配對重抽。",
        15,
        MUTED,
    )
    text(34, 522, "前兩組使用互斥的新公司。補充組採上一輪名單的下一季，可能重複公司，分開報告。", 15, MUTED)
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
