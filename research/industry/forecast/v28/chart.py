"""Render two paired contrasts in cents per diluted share with separate, labelled axes."""

from html import escape

from .data import HERE, old

INK = "#12333a"
GRAY = "#4f656d"
SEA = "#047466"
INDIGO = "#4855a3"
ROWS = (
    ("primary", "2026 主批次", "Q2 → Q3"),
    ("rotation1", "2026 輪替一", "Q1 → Q2"),
    ("rotation2", "2026 輪替二", "Q1 → Q2"),
    ("scheduled_2025", "2025", "原訂歷史測試"),
    ("extension", "2022–24", "補充歷史測試"),
)


def render():
    scores = old.read(HERE / "summary.json")
    controls = old.read(HERE / "controls.json")["cases"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1240" height="674" viewBox="0 0 1240 674" role="img">',
        "<title>歷史淨利率修正與追加查證各自對預測誤差的影響</title>",
        "<desc>基準修正在五組的點估計均降低誤差。追加查證相對只重估營收的成本調整區間均含零。</desc>",
        '<rect width="1240" height="674" rx="14" fill="#ffffff"/>',
        '<g font-family="Noto Sans CJK TC, PingFang TC, Microsoft JhengHei, sans-serif">',
    ]

    def label(x, y, value, size=16, color=INK, weight=400, anchor="start"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{escape(str(value))}</text>'
        )

    def line(x1, y1, x2, y2, color, width=1):
        parts.append(
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>'
        )

    label(34, 49, "修正去年同期基準後，還值得多查一欄嗎？", 29, weight=700)
    label(
        34,
        87,
        "每股盈餘平均絕對誤差的差值（美分／股）。負值代表誤差降低，橫線為按公司重抽的 95% 區間。",
        17,
        GRAY,
    )
    label(34, 145, "回放批次", 17, GRAY, 600)
    label(198, 145, "核對／入選", 16, GRAY, 600, "middle")
    label(301, 139, "只加淨利率修正，與 V27.9 比", 19, SEA, 700)
    label(301, 166, "保持原本的查證和重估決策", 15, GRAY)
    label(774, 139, "再查新欄位，與只重估營收比", 19, INDIGO, 700)
    label(774, 166, "事後對照，兩者均已修正且計入追加成本", 15, GRAY)
    line(735, 119, 735, 564, "#d6e0e2")
    for i, (key, name, subtitle) in enumerate(ROWS):
        y = 243 + 72 * i
        x = scores[key] if key in scores else scores["cases"][key]
        line(32, y - 36, 1208, y - 36, "#dce7e9")
        label(34, y - 2, name, 17, weight=600)
        label(34, y + 21, subtitle, 14, GRAY)
        label(198, y + 6, f"{x['matched']} / {x['eligible']}", 16, anchor="middle")
    for left, ticks, color, value_x in [
        (302, [-36, -24, -12, 0, 6], SEA, 708),
        (776, [-8, -4, 0, 4, 8, 10], INDIGO, 1193),
    ]:

        def pos(v, origin=left, low=ticks[0], high=ticks[-1]):
            if not low <= v <= high:
                raise ValueError("Increase axis range")
            return round(origin + 318 * (v - low) / (high - low), 3)

        for tick in ticks:
            line(
                pos(tick), 207, pos(tick), 563, "#96aaaf" if tick == 0 else "#e3ebec", 1.5 if tick == 0 else 1
            )
            label(pos(tick), 196, str(tick).replace("-", "−"), 14, GRAY, anchor="middle")
        for i, (key, _, _) in enumerate(ROWS):
            y = 243 + 72 * i
            s = scores[key] if key in scores else scores["cases"][key]
            if color == SEA:
                d = s["comparisons"]["statistical_minus_original"]
                point, interval = d["delta"], d["ci95"]
            else:
                d = controls[key]["statistical_minus"]["rethink_clip"]
                point, interval = d["adjusted_delta"], d["adjusted_ci95"]
            point = float(point) * 100
            x1, x2 = (pos(float(n) * 100) for n in interval)
            line(x1, y, x2, y, color, 3)
            for x in (x1, x2):
                line(x, y - 6, x, y + 6, color, 2)
            parts.append(
                f'<circle cx="{pos(point)}" cy="{y}" r="6" fill="{color}" stroke="white" stroke-width="1.4"/>'
            )
            label(value_x, y + 6, f"{point:+.2f}".replace("-", "−"), 17, color, 600, "end")
    line(32, 567, 1208, 567, "#c8d8db")
    label(
        34,
        604,
        "右圖每次追加折算 1 美分／股的誤差，重估成本設為零。兩圖橫軸不同，數字為各自的差值。",
        16,
        GRAY,
    )
    label(34, 637, "三個 2026 批次分開評分。歷史批次按公司保留重複季度，共重抽 10,000 次。", 16, GRAY)
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
