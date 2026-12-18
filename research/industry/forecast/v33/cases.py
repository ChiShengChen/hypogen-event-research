"""Join each changed purchase to the dated filings, sealed values and order audit."""

from decimal import Decimal as D

from research_app.sec_quarters import Snapshot

from ..v27.lock import checked, digest, old
from ..v31.cases import path
from .data import BLOCKS, HERE, inputs
from .freeze import PRICE, frozen
from .outcomes import actual


def render():
    report = old.read(HERE / "summary.json")
    order = old.read(HERE / "order.json")
    if order["study"] != digest(report):
        raise ValueError("Different order analysis")
    audit = checked(order)
    result = {"started": [], "switched": []}
    for panel in BLOCKS:
        lock = frozen(panel)
        targets, _ = actual(panel, lock)
        books = inputs(panel)
        for k, r in checked(lock).items():
            a, b = r["arms"]["v32"], r["arms"]["v33"]
            if a == b:
                continue
            group = "switched" if a["asks"] else "started"
            top = r["menu"][0]
            f, g = D(a["eps"]), D(b["eps"])
            book = Snapshot.model_validate(books[k]["snapshot"])
            src = book.source(book.quarters[-1])["source"]
            y = "未配對"
            diff = "—"
            if k in targets:
                q = targets[k]
                y = f"[{q.eps}]({book.source(q)['source']})"
                value = abs(q.eps - g) - abs(q.eps - f) + PRICE * (len(b["asks"]) - len(a["asks"]))
                diff = f"{value:+.6f}"
            extra = ""
            if group == "switched":
                pair = audit[panel + "/" + k]
                extra = f" {D(pair['v32']['symmetric']):.6f} / {D(pair['v33']['symmetric']):.6f} |"
            result[group].append(
                f"| [{k}]({src}) | {path(a)} | {path(b)} | {D(top['immediate']):.6f} + {D(top['credit']):.6f} | {f:.6f} | {g:.6f} | {y} | {diff} |"
                + extra
            )
    lines = [
        "# V33 相對 V32 的全部決策變動",
        "",
        "公司連結指向事件季申報，實績連結指向下一季申報。表內為美元／股。重估百分比表示採信比例。",
        "",
        "單步值是 V33 首選相對停手或重估的預估改善。後續值已扣除可能的下一次成本，兩者合計需高於首查成本 0.01。含成本差值為 V33 減 V32，負值代表 V33 較佳。",
        "",
    ]
    for group, title in (
        ("started", "原先停手或重估，這次開始追問"),
        ("switched", "原先已查證，這次改變首選"),
    ):
        n = checked(report)["primary"]["changes"][group]["n"]
        if len(result[group]) != n:
            raise ValueError("Missing changed paths")
        switch = group == "switched"
        lines.extend([f"## {title}，共 {n} 筆", ""])
        if switch:
            lines.extend(["最後一欄為事後分析。保留各自已取得的兩個欄位，將正反順序的預測取平均。", ""])
        lines.extend(
            [
                "| 公司與事件季末 | V32 | V33 | 單步值 + 後續值 | V32 EPS | V33 EPS | 實績 | 含成本差值 |"
                + (" 順序平均 V32 / V33 |" if switch else ""),
                "|---|---|---|---:|---:|---:|---:|---:|" + ("---:|" if switch else ""),
                *result[group],
                "",
            ]
        )
    return "\n".join(lines)


if __name__ == "__main__":
    (HERE / "changes.md").write_text(render(), encoding="utf-8")
