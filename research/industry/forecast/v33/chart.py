"""A dependency-free comparison of read counts, policy outcomes and ordering sensitivity."""

from decimal import Decimal as D
from html import escape

from ..v27.lock import checked, digest, old
from .data import HERE

INK, GRAY, TEAL, BLUE, RED, GRID = "#142e3b", "#465f71", "#006e61", "#36568c", "#a34230", "#dbe5e9"


def render():
    summary = old.read(HERE / "summary.json")
    order = old.read(HERE / "order.json")
    if digest(summary) != order["study"]:
        raise ValueError("Mismatched studies")
    q = checked(summary)["primary"]
    checked(order)
    raw = q["v33_minus"]["v32"]
    alt = order["v33_minus_v32"]
    changes = q["changes"]
    credit = -D(changes["switched"]["sum_cost_adjusted"])
    started = -D(changes["started"]["sum_cost_adjusted"])
    fraction = credit / (credit + started)
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="984" viewBox="0 0 1200 984" role="img">',
        "<title>V33 比 V32 的改善，主要來自三次交換查證順序</title>",
        "<desc>七種策略的追加查證次數和含成本誤差，及使用順序平均後的配對差值。</desc>",
        '<rect width="1200" height="984" fill="#fff"/>',
        '<g font-family="Noto Sans CJK TC,PingFang TC,Microsoft JhengHei,sans-serif">',
    ]

    def text(x, y, label, size=18, color=INK, bold=False, align="start"):
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{align}" font-weight="{700 if bold else 400}" fill="{color}">{escape(str(label))}</text>'
        )

    def rect(x, y, w, h, c, rad=4):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rad}" fill="{c}"/>')

    def line(x, y, u, v, c=GRID, w=1):
        parts.append(f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{c}" stroke-width="{w}"/>')

    text(40, 40, "HYPOGEN  /  V33    ·    下一季稀釋 EPS", 17, TEAL, True)
    text(1160, 40, "歷史回放    /    兩批新公司", 16, GRAY, False, "end")
    text(38, 94, "多看一步，改善來自多查資料，還是改變順序？", 33, INK, True)
    text(
        40,
        132,
        f"{q['issuers']} 家公司、{q['eligible']} 筆預測，{q['matched']} 筆有實績。每次追加折算為 0.01 美元／股，查證失敗和未配對的花費也計入。",
        18,
        GRAY,
    )
    line(40, 156, 1160, 156, INK, 2)
    text(53, 190, "策略", 18, GRAY, True)
    text(291, 190, "追加次數", 18, GRAY, True)
    for x, s in [(745, "平均絕對誤差"), (932, "含成本誤差 ↓"), (1146, "限額後含成本誤差 ↓")]:
        text(x, 190, s, 18, GRAY, True, "end")
    names = [
        ("v33", "V33  兩步規劃"),
        ("v32", "V32  單步校準"),
        ("v31", "V31  風險重排"),
        ("v30", "V30  原策略"),
        ("common", "各欄位加分相同"),
        ("one", "V32  最多查一項"),
        ("free", "不追加，保留重估"),
    ]
    top = max(v["attempts"] for v in q["arms"].values())
    for i, (name, label) in enumerate(names):
        y = 233 + 45 * i
        v = q["arms"][name]
        hard = q["queue"]["arms"][name]
        c = TEAL if i == 0 else BLUE if i == 1 else INK
        if i < 2:
            rect(40, y - 30, 1120, 43, "#e7f5f1" if i == 0 else "#eef2fa")
        text(53, y, label, 19, c, i < 2)
        rect(291, y - 15, 198, 12, "#e3eaee")
        rect(291, y - 15, round(198 * v["attempts"] / top, 2), 12, c if i < 2 else "#7d94a3")
        text(545, y, v["attempts"], 19, c, i < 2, "end")
        for x, val, best in [
            (745, v["mae"], "v30"),
            (932, v["objective"], "v30"),
            (1146, hard["objective"], "v31"),
        ]:
            text(x, y, f"{D(val):.5f}", 20, c, name == best or i < 2, "end")
    text(
        51,
        545,
        f"左側次數對應每筆最多兩次的主試驗。最右欄另按申報日排隊，兩批合計最多追加 {q['queue']['cap']} 次。",
        16,
        GRAY,
    )
    line(40, 571, 1160, 571, INK, 2)
    text(42, 619, "V33 減 V32 的含成本差值", 24, INK, True)
    text(42, 652, "負值代表 V33 較佳。橫線為按公司重抽的 95% 區間。", 16, GRAY)

    def pos(v):
        return round(153 + float(v + 0.05) * 4500, 2)

    for v in [-0.04, -0.02, 0, 0.02]:
        x = pos(v)
        line(x, 678, x, 812, GRAY if not v else GRID, 2 if not v else 1)
        text(x, 840, f"{v:+.2f}" if v else "0", 16, GRAY, False, "middle")
    for i, (name, r) in enumerate([("原順序", raw), ("順序平均", alt)]):
        y = 710 + i * 65
        color = TEAL if i == 0 else BLUE
        text(42, y + 6, name, 18, color, True)
        lo, hi = r["ci95"]["objective"]
        val = float(r["objective"])
        line(pos(lo), y, pos(hi), y, color, 3)
        for k in (lo, hi):
            line(pos(k), y - 7, pos(k), y + 7, color, 2)
        parts.append(f'<circle cx="{pos(val)}" cy="{y}" r="7" fill="{color}"/>')
        text(606, y + 6, f"{val:+.5f}", 19, color, True, "end")
    text(42, 877, "順序平均為事後分析，保留原查證選擇與次數。", 16, GRAY)
    line(637, 605, 637, 883)
    text(674, 619, "13 筆決策變動帶來多少淨改善？", 23, INK, True)
    text(674, 652, "按所有事件加總，正值代表節省的誤差超過成本。", 16, GRAY)
    text(674, 719, f"{fraction:.1%}", 48, TEAL, True)
    text(857, 717, "來自 TSEOQ 的三次換序", 19, INK, True)
    rect(674, 743, 473, 17, BLUE, 0)
    rect(674, 743, round(473 * float(fraction), 2), 17, TEAL, 0)
    for i, (name, x, c) in enumerate(
        [("3 筆只改順序，查到相同欄位", credit, TEAL), ("10 筆新增查證，多花 18 次", started, BLUE)]
    ):
        y = 802 + i * 46
        rect(674, y - 14, 12, 12, c, 2)
        text(698, y, name, 18, INK)
        text(1147, y, f"{x:+.5f}", 19, c, True, "end")
    rect(40, 909, 1120, 51, "#eef4f6")
    text(
        58,
        942,
        "兩種順序取平均後，V33 的小幅優勢消失。這批資料尚無法證明兩步規劃能找到更有用的欄位。",
        18,
        INK,
        True,
    )
    return "\n".join([*parts, "</g>", "</svg>", ""])


if __name__ == "__main__":
    (HERE / "comparison.svg").write_text(render(), encoding="utf-8")
