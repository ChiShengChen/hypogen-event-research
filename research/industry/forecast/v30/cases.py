"""Render the entire new-cohort disagreement set with filing links and reproducible inputs."""

import argparse
import json
from decimal import Decimal as D

from research_app import risk_budget as rb
from research_app.seasonal_baseline import TITLES

from ..v27.lock import checked, digest, old
from .data import BLOCKS, HERE
from .freeze import frozen, inputs, prev

EXAMPLE = "CPRI@2024-06-29"


def example():
    books, records, _ = inputs("block1")
    return {"CPRI.json": books[EXAMPLE], "CPRI-base.json": {"CPRI": records[EXAMPLE]}}


def replay(raw, filing, lock, key):
    book = rb.Snapshot.model_validate(raw)
    at = book.quarters[-1].published
    batch = rb.Batch(
        snapshots=[book],
        pool=prev.peers(),
        policy="think_or_ask",
        additional_budget=2,
        cost_eps=".01",
        rethink_cost_eps="0",
        baseline_mode="seasonal",
        compare_reuse=True,
        base_filings={book.issuer: filing},
    )
    row = rb.run(batch, at)["cases"][book.issuer]
    if digest(row["baseline"]) != lock["cases"][key]["audit"]:
        raise ValueError("Audit differs from the sealed run")
    return row["baseline"], book.source(book.quarters[-1])


def number(value):
    return f"{D(value):+.4f}" if value is not None else "未配對"


def percentage(value):
    return f"{D(value) * 100:.2f}%" if value is not None else "資料不足"


def render():
    ledger = checked(old.read(HERE / "outliers.json"))
    output = [
        "# 新樣本中，哪些 EPS 估計跟 V29 不同？",
        "",
        "以下列出兩批新公司所有 V30 與 V29 不同的估計，依事件日期排列。保留幅度是模型試算的權重。待查證問題只依預測當時可見的資料生成，實績另列。",
        "",
    ]
    rows = []
    for p in BLOCKS:
        lock = frozen(p)
        labels = old.read(HERE / p / "outcomes.json")
        if labels["forecast"] != digest(lock):
            raise ValueError("Unbound outcomes")
        actual = checked(labels)
        books, records, _ = inputs(p)
        for key, r in lock["cases"].items():
            if r["eps"]["adaptive"] == r["eps"]["seasonal"]:
                continue
            a, event = replay(books[key], records[key], lock, key)
            result = ledger[p + "/" + key]
            if result["eps"] != r["eps"]:
                raise ValueError("Incorrect EPS")
            rows.append((result["event"], key, a, event, actual[key], result))
    output += [
        "| 公司與事件季末 | V28 | V29 | 只加季節性 | V30 | 實績 | 絕對誤差變化 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    details = []
    for end, key, a, event, actual, r in sorted(rows):
        s = a["seasonality"]
        title = f"{r['issuer']} · {end}"
        delta = D(r["loss"]["seasonal"]) - D(r["loss"]["adaptive"]) if "loss" in r else None
        prices = [a[k + "_eps"] for k in ("statistical", "adaptive", "season_only", "seasonal")]
        output.append(
            "| " + title + " | " + " | ".join(number(v) for v in prices + [r.get("actual"), delta]) + " |"
        )
        links = [
            f"[基準季 {a['base']['period_end']}]({a['base']['source']})",
            f"[事件季 {end}]({event['source']})",
        ]
        if "source" in actual:
            links.append(f"[實績 {r['end']}]({actual['source']})")
        details.extend(
            [
                "## " + title,
                "",
                " · ".join(links),
                "",
                f"{s['reason']}。異常保留比例從 {percentage(a['persistence']['retained'])} 變為 {percentage(s['retained'])}。",
                "",
            ]
        )
        for profile in [s["base"], *s["intervening"]]:
            if not profile["enough"]:
                details.extend(
                    [f"{profile['period_end']} 的 {profile['quarter']} 同財季可比資料不足三年。", ""]
                )
                continue
            refs = "、".join(f"[{x['period_end']}]({x['source']})" for x in profile["references"])
            details.extend(
                [
                    f"[{profile['period_end']}]({profile['source']}) 的 {profile['quarter']} 與 {refs} 比較。同季淨利率中位數為 {percentage(profile['median'])}，營業利益率中位數為 {percentage(profile['operating'])}。",
                    "",
                ]
            )
        if s["component"]:
            item = s["component"]
            details.extend(
                [
                    f"申報的{TITLES[item['kind']]}科目為 `{item['tag']}`，估計對基準 EPS 影響 {number(item['effect_eps'])} 美元。",
                    "",
                ]
            )
        if s["bridge"]:
            b = s["bridge"]
            c = b["contributions"]
            terms = [f"{D(c[k]) * 100:+.2f}" for k in ("gross", "expense", "other")]
            details.extend(
                [
                    f"基準季相較 {b['reference']['period_end']}，毛利率、費用率及營業外與稅負等差額分別貢獻 {'、'.join(terms)} 個百分點，淨利率共變化 {D(b['net_change']) * 100:+.2f} 個百分點。",
                    "",
                ]
            )
        details.extend(["> " + s["question"], ""])
    return "\n".join(
        output
        + ["", "單位為美元／股。負差值代表 V30 比 V29 準。表格數字四捨五入，計分使用封存的八位小數估計。", ""]
        + details
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example", action="store_true")
    args = parser.parse_args()
    if args.example:
        for name, raw in example().items():
            (HERE / name).write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n")
    else:
        (HERE / "changes.md").write_text(render(), encoding="utf-8")
