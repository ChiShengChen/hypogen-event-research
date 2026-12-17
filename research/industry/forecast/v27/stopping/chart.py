"""Render paired intervals directly from the two published result files."""

from html import escape
from math import ceil

from ..lock import old
from .data import HERE, PANELS
from .freeze import PRIMARY

INK = "#183143"
MUTED = "#526C7C"
TEAL = "#0A716C"
GRAY = "#C7D5DE"


def rows(results):
    primary = results["budgets"]["100"][PRIMARY]
    for label, pair in [
        ("逐次重排 － 固定分配", "adaptive_minus_gain"),
        ("只提早停 － 固定分配", "stop_minus_gain"),
        ("逐次重排 － 只提早停", "adaptive_minus_stop"),
        ("逐次重排 － 同額固定", "adaptive_minus_equal_gain"),
    ]:
        if pair not in primary["comparisons"]:
            continue
        a, b = pair.split("_minus_")
        diff = primary["comparisons"][pair]
        attempts = [str(primary["methods"][k]["extra"]) for k in (a, b)]
        yield (
            label,
            " / ".join(attempts),
            float(diff["adjusted_delta"]) * 100,
            *(float(x) * 100 for x in diff["adjusted_ci95"]),
        )


def render():
    cases = {k: old.read(HERE / k / "results.json") for k in PANELS}
    panels = {k: list(rows(data)) for k, data in cases.items()}
    radius = max(1, ceil(max(abs(x) for panel in panels.values() for row in panel for x in row[2:])))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="645" viewBox="0 0 1120 645" role="img">',
        "<title>逐次查證、提早停手與固定分配的成本調整誤差差值及信賴區間</title>",
        '<rect width="1120" height="645" rx="14" fill="white"/>',
        '<g font-family="Noto Sans CJK TC, PingFang TC, Microsoft JhengHei, sans-serif">',
    ]

    def text(x, y, s, size=16, color=INK, align="start", weight=400):
        parts.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{align}" font-weight="{weight}">{escape(str(s))}</text>'
        )

    def pos(value):
        return round(586 + value * 193 / radius, 2)

    def line(x1, y1, x2, y2, c, w=1):
        parts.append(f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" stroke="{c}" stroke-width="{w}"/>')

    text(38, 42, "查證值得繼續嗎？", 26, weight=700)
    text(38, 76, "每多查一欄折算 1 美分／股。比較成本調整後的平均絕對誤差，負值代表前一策略較佳。", 17, MUTED)
    text(38, 121, "策略比較", 15, MUTED)
    text(286, 121, "追加次數", 15, MUTED, "middle")
    text(1080, 121, "差值及 95% 區間（美分／股）", 15, MUTED, "end")
    for x in (-radius, 0, radius):
        text(pos(x), 121, str(x), 15, MUTED, "middle")
    for i, (panel, label) in enumerate([("fresh", "Q1 → Q2"), ("temporal", "Q2 → Q3")]):
        data = cases[panel]
        top = 135 + i * 215
        parts.append(f'<rect x="28" y="{top}" width="1064" height="37" rx="5" fill="#EFF5F6"/>')
        text(
            39,
            top + 25,
            label + "　｜　" + str(data["n"]) + " 家入選，" + str(data["matched"]) + " 家可核對",
            17,
            weight=600,
        )
        for x in (-radius, 0, radius):
            line(pos(x), top + 38, pos(x), top + 202, GRAY if x else "#7D949F", 1 if x else 1.5)
        for j, (name, attempts, delta, lo, hi) in enumerate(panels[panel]):
            y = top + 62 + j * 39
            c = TEAL if j == 0 else INK
            text(40, y + 5, name, 16, c, weight=700 if j == 0 else 400)
            text(286, y + 5, attempts, 16, c, "middle")
            line(pos(lo), y, pos(hi), y, c, 2)
            for x in (lo, hi):
                line(pos(x), y - 5, pos(x), y + 5, c, 2)
            parts.append(f'<circle cx="{pos(delta)}" cy="{y}" r="5.5" fill="{c}"/>')
            text(1082, y + 5, f"{delta:+.2f}  [{lo:+.2f}, {hi:+.2f}]", 16, c, "end", 600 if j == 0 else 400)
    line(38, 568, 1082, 568, GRAY)
    text(
        38, 596, "固定分配依預期改善排序，每家最多追加一項。同額固定只取與逐次重排相同的查證次數。", 15, MUTED
    )
    text(38, 621, "每批按公司配對重抽 10,000 次，保留原分配與成本差。每批第一列為主比較。", 15, MUTED)
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "stopping.svg").write_text(render(), encoding="utf-8")
