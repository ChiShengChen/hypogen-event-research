"""Publish every changed decision, its pre-read estimates and the eventual SEC source."""

from decimal import Decimal as D

from research_app.sec_quarters import Snapshot

from ..v27.lock import checked
from ..v31.cases import FIELDS, path
from .data import BLOCKS, HERE, inputs
from .freeze import frozen
from .outcomes import actual

BANDS = {"nonpositive": "非正", "small": "小幅正值", "large": "較大正值"}


def explain(row):
    a, b = [row["arms"][arm]["asks"] for arm in ("v31", "v32")]
    for i, menu in enumerate(row["menus"]):
        if a[: i + 1] != b[: i + 1]:
            top = menu[0]
            raw, value = D(top["raw_eps"]), D(top["value_eps"])
            n = top["issuers"]
            support = f"{n} 家" if top["supported"] else f"僅 {n} 家，以零計"
            return (
                f"第 {i + 1} 次，{FIELDS[top['driver']]}（{BANDS[top['band']]}，{support}）。"
                f"原估 {raw:+.5f}，校準後 {value:+.5f}。"
            )
    raise ValueError("No difference in paid path")


def ledger(panel):
    lock = frozen(panel)
    targets, _ = actual(panel, lock)
    books = inputs(panel)
    lines = []
    for key, row in checked(lock).items():
        a, b = [row["arms"][arm] for arm in ("v31", "v32")]
        if a == b:
            continue
        book = Snapshot.model_validate(books[key]["snapshot"])
        event = book.source(book.quarters[-1])["source"]
        left, right = [D(arm["eps"]) for arm in (a, b)]
        label, diff = "未配對", "—"
        if key in targets:
            target = targets[key]
            label = f"[{target.eps}]({book.source(target)['source']})"
            diff = f"{abs(right - target.eps) - abs(left - target.eps):+.5f}"
        lines.append(
            f"| [{key}]({event}) | {path(a)} | {path(b)} | {left:.5f} | {right:.5f} | {label} | {diff} | {explain(row)} |"
        )
    return lines


def render():
    body = [
        "# 哪些季度改變了查證選擇？",
        "",
        "列出 V31 和 V32 查證路徑、重估或 EPS 估計有差異的全部事件。公司連結指向事件季的 SEC 10-Q，實績連結指向下一季。重估百分比為採信比例。未配對的季度仍計入查證成本。",
        "",
        "金額為美元／股。誤差差值為 V32 減 V31 的絕對誤差，負值代表 V32 較準。最後一欄比較兩者首次不同時，V32 排名第一的欄位在校準前後的相對改善，兩者都還沒扣除 0.01 的成本。原估值是該欄位相對停手或重估的預測改善，另見[計算方法](README.md)。",
        "",
    ]
    for i, panel in enumerate(BLOCKS, 1):
        lines = ledger(panel)
        body.extend(
            [
                f"## 第 {i} 批，共 {len(lines)} 筆",
                "",
                "| 公司與事件季末 | V31 | V32 | V31 EPS | V32 EPS | 實績 | 誤差差值 | V32 首次改變路徑時的評估 |",
                "|---|---|---|---:|---:|---:|---:|---|",
                *lines,
                "",
            ]
        )
    return "\n".join(body)


if __name__ == "__main__":
    (HERE / "changes.md").write_text(render(), encoding="utf-8")
