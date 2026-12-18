"""Trace every change in purchases or estimates on the two new blocks back to dated sources."""

from decimal import Decimal as D

from research_app.sec_quarters import Snapshot

from ..v27.lock import checked
from .data import BLOCKS, HERE, inputs
from .freeze import frozen
from .outcomes import actual

FIELDS = {"gross_margin": "毛利率", "opex": "營業費用", "tax_rate": "稅率"}


def path(arm):
    labels = [FIELDS[k] + ("" if ok else "（失敗）") for k, ok in arm["asks"]]
    if arm["rethink"]:
        labels.append(f"重估 {D(arm['rethink']):.0%}")
    return " → ".join(labels) or "停手"


def explain(row):
    left, right = row["arms"]["v30"], row["arms"]["v31"]
    for i, check in enumerate(row["checks"]):
        if left["asks"][: i + 1] == right["asks"][: i + 1]:
            continue
        label = FIELDS[check["original"]]
        before = D(check["raw_surplus_eps"])
        penalty = D(check["original_penalty_eps"])
        after = D(check["surplus_eps"])
        new = FIELDS[check["proposed"]]
        action = "不追加" if check["blocked"] else "改查" + new
        detail = f"第 {i + 1} 次{action}。{label}原淨改善 {before:+.5f}，風險扣減 {penalty:.5f}"
        return detail + f"。評估後最佳為{new}，淨改善 {after:+.5f}。"
    raise ValueError("No changed decision")


def ledger(panel):
    lock = frozen(panel)
    targets, _ = actual(panel, lock)
    books = inputs(panel)
    lines = []
    for key, row in checked(lock).items():
        left, right = row["arms"]["v30"], row["arms"]["v31"]
        if left == right:
            continue
        source = Snapshot.model_validate(books[key]["snapshot"])
        event = source.quarters[-1]
        href = source.source(event)["source"]
        a, b = D(left["eps"]), D(right["eps"])
        label, diff = "未配對", "—"
        if key in targets:
            q = targets[key]
            url = source.source(q)["source"]
            label = f"[{q.eps}]({url})"
            diff = f"{abs(b - q.eps) - abs(a - q.eps):+.5f}"
        lines.append(
            f"| [{key}]({href}) | {path(left)} | {path(right)} | {a:.5f} | {b:.5f} | {label} | {diff} | {explain(row)} |"
        )
    return lines


def render():
    body = [
        "# V31 的查證決策改在哪一步？",
        "",
        "列出兩批新公司所有查證路徑、重估或預測有變化的案例。公司連結指向事件季 10-Q，實績連結指向下一季 10-Q。未配對實績的事件也列入。",
        "",
        "金額單位為美元／股。誤差差值為 V31 減 V30 的絕對誤差，負值表示 V31 較準。淨改善是查證前的歷史試算，扣除 0.01 查證門檻與放棄重估的代價。風險扣減針對原首選，重排後最佳欄位可能不同。重估百分比是採信比例。",
        "",
    ]
    for i, p in enumerate(BLOCKS, 1):
        lines = ledger(p)
        body.extend(
            [
                f"## 第 {i} 批，共 {len(lines)} 筆",
                "",
                "| 公司與事件季末 | V30 | V31 | V30 EPS | V31 EPS | 實績 | 誤差差值 | 首次不同的判斷 |",
                "|---|---|---|---:|---:|---:|---:|---|",
                *lines,
                "",
            ]
        )
    return "\n".join(body)


if __name__ == "__main__":
    (HERE / "changes.md").write_text(render(), encoding="utf-8")
