"""Build a case index with both anonymous reasons and the observed retry decisions."""

from .audit import stage
from .design import FIRST, HERE, IDS, read
from .score import evaluate, verify_or_write


def cell(text):
    return text.replace("|", r"\|").replace("\n", " ")


def mark(row):
    return "中" if row["hit"] else ("未過" if row["selected"] else "無卡")


def describe(name, record, view):
    label = f"[{name} {record['alias']}]({record['sheet']}.json)"
    if not view:
        return f"| {label} | {cell(record['failure'])} | 未送評 | 未送評 |"
    metric = cell(f"{view['metric']}（{view['unit']}）。{view['baseline']}")
    notes = []
    for panel in "uv":
        vote = record["votes"][panel]
        verdict = "".join("✓" if vote[f] else "×" for f in ("fit", "test"))
        notes.append(f"[{verdict}]({vote['sheet']}.json) " + cell(vote["reason"]))
    return f"| {label} | {metric} | {notes[0]} | {notes[1]} |"


def render(result, cases):
    ledger = result["cases"]
    targets = {r["id"]: r["target"] for r in read(HERE / "key.json")}
    lines = [
        "# 直接重試與口徑補提逐題對照",
        "",
        "[結果](README.md) · [評分規則](PROTOCOL.md) · [完整紀錄](cases.jsonl)",
        "",
        "首稿、直接重試、口徑補提都採用相同季度規則。後兩欄是各自整條策略的結果。首稿若已有效，兩欄共用同一份答案與評語。「無卡」表示未通過檢查或棄答，「未過」表示已送評但雙評未通過。點選有第二份答案的題號可核對個別提案。",
        "",
        "| 題號 | 公司 | 首稿 | 直接重試 | 口徑補提 | #169 工作台 |",
        "|---|---|---|---|---|---|",
    ]
    for k in IDS:
        rec = ledger[k]
        link = f"[{k}](#event-{k})" if len(rec["drafts"]) > 1 else k
        marks = [
            mark(rec["outcomes"][m])
            for m in ("shared", "retry", "economic", "deployed")
        ]
        lines.append(
            f"| {link} | {cell(cases[k]['event']['issuer'])} | "
            + " | ".join(marks)
            + " |"
        )
    lines.extend(
        [
            "",
            "## 觸發原版補提的題目",
            "",
            "評審符號先表示經濟口徑、再表示可查性，✓ 是通過，× 是未過。指標和基準取自實際送審內容。點選提案代碼可讀兩種成因與推導，點選評審符號可核對原票。",
        ]
    )
    for k in IDS:
        rows = ledger[k]["drafts"]
        if len(rows) == 1:
            continue
        event = cases[k]["event"]
        note = (
            "兩臂各用一次補提。"
            if rows[FIRST]["status"] == "invalid"
            else "季度換寫讓首稿通過。下列補提只供核對工作台原流程，不計入主比較。"
        )
        lines.extend(
            [
                "",
                f'<a id="event-{k}"></a>',
                "",
                f"### {k}　{event['issuer']}　{event['period']}",
                "",
                event["event"],
                "",
                f"**參考條件**　{targets[k]}",
                "",
                note,
                "",
                "| 來源 | 主指標與基準，或退回理由 | 甲 | 乙 |",
                "|---|---|---|---|",
            ]
        )
        for arm, name in [(FIRST, "首稿"), ("direct", "直接"), ("focus", "口徑")]:
            lines.append(describe(name, rows[arm], cases[k]["rows"][arm]["view"]))
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    records = evaluate()
    verify_or_write(records)
    (HERE / "CASES.md").write_text(render(records, stage()[3]), encoding="utf8")
