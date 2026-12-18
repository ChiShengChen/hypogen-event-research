"""Generate the budget figure from the scored panels with no plotting dependencies."""

from decimal import Decimal as D
from html import escape

from ..lock import old
from .data import HERE

SERIES = [
    ("gain", "預期改善", "#10675F"),
    ("reserve", "預留風險名額", "#DD7435"),
    ("risk", "純風險", "#5A71A0"),
]


def render():
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="526" viewBox="0 0 1120 526" role="img">',
        "<title>不同預算下，各種追加查證方式相對隨機分配的平均絕對誤差改善</title>",
        '<rect width="1120" height="526" fill="#ffffff"/>',
        '<g font-family="Noto Sans CJK TC, PingFang TC, Microsoft JhengHei, sans-serif" fill="#172F39">',
    ]

    def label(x, y, text, size=16, anchor="start", weight=400, color="#172F39"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{color}">{escape(text)}</text>'
        )

    label(42, 44, "相同查證預算下，比隨機分配少了多少誤差？", 26, weight=700)
    label(
        42,
        76,
        "隨機分配的預期 MAE 減去各策略的 MAE，單位為美分／股。數值愈高，改善愈多。",
        16,
        color="#435966",
    )
    for x, (_, name, color) in zip((720, 840, 987), SERIES):
        parts.append(f'<rect x="{x}" y="26" width="16" height="16" rx="2" fill="{color}"/>')
        label(x + 23, 41, name, 16)
    for start, panel, header in [(68, "fresh", "新公司　Q1 → Q2"), (606, "temporal", "跨期　Q2 → Q3")]:
        data = old.read(HERE / panel / "results.json")
        label(start, 128, header, 19, weight=700)
        label(start + 458, 128, f"核對 {data['matched']} 家", 16, "end", color="#435966")
        for i in range(5):
            y = 396 - 55 * i
            line = "#81969C" if not i else "#D8E2E5"
            parts.append(f'<path d="M{start} {y}h458" stroke="{line}"/>')
            label(start - 12, y + 5, str(i), 14, "end", color="#435966")
        for j, percent in enumerate(("25", "50", "75")):
            menu = data["budgets"][percent]
            center = start + 77 + j * 152
            label(center, 424, percent + "%", 17, "middle", 700 if percent == "50" else 400)
            label(center, 446, f"追加 {menu['extras']} 項", 14, "middle", color="#435966")
            for i, (policy, _, color) in enumerate(SERIES):
                methods = menu["methods"]
                delta = 100 * (D(methods["random"]["mae"]) - D(methods[policy]["mae"]))
                x = center + (i - 1) * 43
                h = float(delta) * 55
                if not 0 <= h <= 246:
                    raise ValueError("Recheck chart scale")
                parts.append(
                    f'<rect x="{x - 16}" y="{396 - h:.3f}" width="32" height="{h:.3f}" rx="1" fill="{color}"/>'
                )
                label(x, round(387 - h, 2), f"{delta:.2f}", 14, "middle", 600)
    label(
        42,
        494,
        "橫軸為追加額度占公司家數的比例。0% 與 100% 時所有策略相同。圖示為歷史點估計，未呈現抽樣不確定性。",
        16,
        color="#435966",
    )
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "budgets.svg").write_text(render(), encoding="utf-8")
