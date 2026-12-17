"""Show paired absolute-error differences on separate scales for new and development panels."""

from html import escape
from math import ceil, floor, log10

from ..v27.lock import checked, old
from .data import HERE

INK = "#102d3d"
GRAY = "#4a6471"
TEAL = "#08766a"
VIOLET = "#4b4ca0"
ROWS = (
    ("primary", "新公司合計"),
    ("block1", "第一批"),
    ("block2", "第二批"),
    ("legacy_calendar", "舊資料 · 錯開財季"),
    ("legacy_transfer", "舊資料 · 轉移組"),
    ("legacy_v28", "舊資料 · V28"),
)


def signed(value):
    return f"{100 * float(value):+.3f}".replace("-", "−")


def extent(scores, rows):
    largest = max(
        (
            100 * abs(v)
            for key, _ in rows
            for comp in ("adaptive", "statistical")
            for v in scores[key]["seasonal_minus"][comp]["ci95"] or [0]
        ),
        default=0,
    )
    ref = max(largest, 0.01)
    unit = 10 ** floor(log10(ref)) / 2
    return ceil(ref / unit) * unit


def render():
    src = checked(old.read(HERE / "summary.json"))
    limits = (extent(src, ROWS[:3]), extent(src, ROWS[3:]))
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800" role="img">',
        "<title>同財季與特殊損益調整對 EPS 預測誤差的影響</title>",
        "<desc>比較 V30 與固定修正及原有延續判斷，各列顯示配對的平均誤差差值和按公司重抽的區間。舊公司只作回查。</desc>",
        '<rect width="1200" height="800" fill="white" rx="14"/>',
        '<g font-family="Noto Sans CJK TC, PingFang TC, Microsoft JhengHei, sans-serif">',
    ]

    def label(x, y, value, size=16, color=INK, weight=400, anchor="start"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>'
        )

    def line(x1, y1, x2, y2, color, width=1):
        parts.append(
            f'<line x1="{x1}" x2="{x2}" y1="{y1}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>'
        )

    label(32, 48, "同財季與特殊損益能降低 EPS 預測誤差嗎？", 29, INK, 700)
    label(
        33,
        85,
        "絕對誤差的配對平均差（美分／股）。負值代表 V30 較準，橫線是按公司重抽 10,000 次的 95% 區間。",
        17,
        GRAY,
    )
    label(35, 142, "歷史回放", 17, INK, 600)
    label(260, 142, "筆數", 16, GRAY, 500, "end")
    for i, (key, name) in enumerate(ROWS):
        y = 201 + 67 * i + (76 if i >= 3 else 0)
        if i == 0:
            parts.append('<rect x="20" y="167" width="1160" height="75" rx="10" fill="#ebf5f6"/>')
        if i == 3:
            label(35, 394, "新公司刻度（美分／股）", 14, GRAY)
            label(35, 680, "舊資料刻度（美分／股）", 14, GRAY)
            line(32, y - 55, 1167, y - 55, "#bfced5")
        label(35, y + 6, name, 17, INK, 700 if i == 0 else 500)
        label(260, y + 6, f"{src[key]['matched']:,}", 17, GRAY, 500, "end")
    for j, (control, text, color) in enumerate(
        [("statistical", "V30 − V28 固定修正", TEAL), ("adaptive", "V30 − V29 延續判斷", VIOLET)]
    ):
        start = 305 + 445 * j

        def at(cents, limit):
            return round(start + 145 + 145 * cents / limit, 2)

        label(start, 142, text, 19, color, 700)
        label(start + 398, 142, "差值", 16, GRAY, 500, "end")
        for (top, bottom), limit in zip(((164, 365), (446, 651)), limits):
            for unit in [-1, -0.5, 0, 0.5, 1]:
                x = at(unit * limit, limit)
                line(x, top, x, bottom, "#8da3aa" if unit == 0 else "#dbe6e9", 2 if unit == 0 else 1)
                label(x, bottom + 29, f"{unit * limit:g}".replace("-", "−"), 14, GRAY, 400, "middle")
        for i, (key, _) in enumerate(ROWS):
            limit = limits[int(i >= 3)]
            y = 201 + 67 * i + (76 if i >= 3 else 0)
            pair = src[key]["seasonal_minus"][control]
            if pair["ci95"] is None:
                label(at(0, limit), y + 5, "無差異", 15, GRAY, 400, "middle")
                continue
            left, right = [at(100 * v, limit) for v in pair["ci95"]]
            line(left, y, right, y, color, 3)
            for x in (left, right):
                line(x, y - 6, x, y + 6, color, 2)
            parts.append(
                f'<circle cx="{at(100 * float(pair["delta"]), limit)}" cy="{y}" r="7" stroke="white" stroke-width="1.7" fill="{color}"/>'
            )
            label(start + 398, y + 6, signed(pair["delta"]), 18, color, 700, "end")
    line(32, 707, 1167, 707, "#bfced5")
    primary = src["primary"]
    v28 = primary["seasonal_minus"]["statistical"]
    v29 = primary["seasonal_minus"]["adaptive"]
    label(
        33,
        744,
        f"新公司的 {primary['matched']} 筆實績中，V30 與 V28 的預測有 {v28['changed']} 筆不同，與 V29 有 {v29['changed']} 筆不同。",
        17,
        INK,
        600,
    )
    label(
        33,
        775,
        "上、下兩組刻度不同，左右兩欄刻度相同。新公司合計涵蓋兩批，舊資料只作開發回查。各版查證路徑相同。",
        16,
        GRAY,
    )
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
