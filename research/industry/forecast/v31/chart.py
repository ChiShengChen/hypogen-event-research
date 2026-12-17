"""Offline SVG showing all policy levels and paired contrasts against the new guard."""

from html import escape

from ..v27.lock import checked, digest, old
from .data import HERE

INK, GRAY, TEAL, BLUE = "#102f42", "#456177", "#027566", "#3354a0"
ARMS = [
    ("v30", "V30 原策略"),
    ("higher", "固定提高門檻"),
    ("veto", "只檢查首選"),
    ("v31", "V31 風險重排"),
    ("free", "不追加，保留重估"),
]


def render():
    summary = old.read(HERE / "summary.json")
    q = checked(summary)["primary"]
    diagnostic = old.read(HERE / "diagnostics.json")
    if diagnostic["study"] != digest(summary):
        raise ValueError("Diagnostic does not refer to this score")
    d = checked(diagnostic)["primary"]
    a = q["arms"]
    saved = a["v30"]["attempts"] - a["v31"]["attempts"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="930" viewBox="0 0 1200 930" role="img">',
        "<title>V31 查證次數與下一季 EPS 的配對比較</title>",
        "<desc>各策略的追加次數、誤差和風險。下圖為 V31 減各對照的平均差及按公司重抽的區間。</desc>",
        '<rect width="1200" height="930" fill="white"/>',
        '<g font-family="Noto Sans CJK TC,PingFang TC,Microsoft JhengHei,sans-serif">',
    ]

    def text(x, y, s, size=18, color=INK, weight=400, align="start"):
        parts.append(
            f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{align}" font-weight="{weight}">{escape(str(s))}</text>'
        )

    def line(x, y, x2, y2, color="#d8e4e9", width=1):
        parts.append(f'<line x1="{x}" x2="{x2}" y1="{y}" y2="{y2}" stroke="{color}" stroke-width="{width}"/>')

    def rect(x, y, w, h, c):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{c}"/>')

    text(34, 50, f"追加查證少了 {saved} 次，下一季 EPS 預測更準嗎？", 31, INK, 700)
    text(
        34,
        88,
        f"兩批新公司共 {q['eligible']} 筆預測，其中 {q['issuers']} 家、{q['matched']} 筆可核對實績。上表的誤差單位為美元／股，越低越好。",
        18,
        GRAY,
    )
    for x, label in [
        (34, "策略"),
        (265, "追加次數"),
        (710, "平均絕對誤差"),
        (933, "含成本誤差"),
        (1155, "最差兩成新增誤差"),
    ]:
        text(x, 142, label, 17, GRAY, 600, "start" if x < 300 else "end")
    line(34, 157, 1160, 157)
    maximum = max(1, max(v["attempts"] for v in a.values()))
    for i, (k, label) in enumerate(ARMS):
        y = 191 + 51 * i
        c = TEAL if k == "v31" else INK
        weight = 700 if k == "v31" else 500
        if k == "v31":
            rect(20, y - 32, 1160, 46, "#e7f6f2")
        text(34, y, label, 18, c, weight)
        rect(265, y - 14, 210, 12, "#e4edf2")
        if a[k]["attempts"]:
            rect(
                265, y - 14, round(210 * a[k]["attempts"] / maximum, 2), 12, TEAL if k == "v31" else "#7d9bab"
            )
        text(534, y, a[k]["attempts"], 19, c, weight, "end")
        for x, key in ((710, "mae"), (933, "objective"), (1155, "worst_fifth")):
            text(x, y, f"{float(a[k][key]):.5f}", 19, c, weight, "end")
    text(
        34,
        441,
        "每次追加計 0.01 等值成本，包含未配對與失敗的嘗試。最差兩成只計較不追加多出的誤差，改善或持平記零。",
        16,
        GRAY,
    )
    line(34, 469, 1162, 469)
    text(34, 515, "V31 減各對照的誤差差值", 23, INK, 700)
    text(34, 548, "單位為美分／股。負值代表 V31 較好，橫線為按公司重抽 10,000 次的 95% 區間。", 17, GRAY)
    pairs = q["v31_minus"]
    rows = []
    for label, arm, field in [
        ("含成本 · 對 V30", "v30", "objective"),
        ("含成本 · 對固定高門檻", "higher", "objective"),
        ("含成本 · 對不追加", "free", "objective"),
        ("不含成本 · 對 V30", "v30", "mae"),
    ]:
        rows.append((label, float(pairs[arm][field]), pairs[arm]["ci95"][field]))
    rows.append(
        (
            "等預期次數 · 對 V30",
            float(q["equal_attempts"]["v30"]["v31_minus_control"]),
            d["equal_expected_reads_ci95"],
        )
    )

    def at(v):
        return round(675 + 200 * v, 2)

    for i in (-1.5, -1, -0.5, 0, 0.5, 1, 1.5):
        x = at(i)
        line(x, 575, x, 820, "#8199a6" if not i else "#dbe6ed", 2 if not i else 1)
        text(x, 849, f"{i:g}".replace("-", "−"), 15, GRAY, 400, "middle")
    for j, (name, point, ci) in enumerate(rows):
        color = TEAL if j < 3 else BLUE
        y = 599 + 50 * j
        left, right = [at(x * 100) for x in ci]
        text(34, y + 6, name, 18, color, 600)
        line(left, y, right, y, color, 3)
        for x in (left, right):
            line(x, y - 7, x, y + 7, color, 2)
        parts.append(
            f'<circle cx="{at(point * 100)}" cy="{y}" fill="{color}" stroke="white" stroke-width="2" r="8"/>'
        )
        text(1155, y + 6, f"{point * 100:+.3f}".replace("-", "−"), 19, color, 700, "end")
    line(34, 871, 1162, 871)
    text(
        34,
        906,
        "最後一列按比例保留 V30 整段查證，其餘採免費重估，配對的是預期次數。該列區間為事後分析。",
        16,
        GRAY,
    )
    return "\n".join(parts + ["</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
