"""Build a readable index of the two judgments, preserving failures and abstentions."""

from research.hypogen2.p4.design import read

from .audit import stage
from .design import HERE
from .score import evaluate


def cell(value):
    return str(value).replace("|", r"\|").replace("\n", " ")


def build():
    cases = evaluate()["cases"]
    _, sheets, order, _ = stage()
    proposals = {
        pair: item["proposal"]
        for name, sheet in sheets.items()
        if name[0] == "u"
        for pair, item in zip(order[name], sheet, strict=True)
    }
    key = {r["id"]: r for r in read(HERE / "key.json")}
    events = read(HERE / "events.json")
    lines = [
        "# 50 對事件的兩份首稿與評語",
        "",
        "[主要結果](README.md) · [雙評規則](PROTOCOL.md) · [原始票與耗用量](results.json)",
        "",
        "表中列出各組通過的題號。每份提案須由兩組評審同時認可經濟口徑和可查性。各組票先列口徑、再列可查性，✓ 表示通過，× 表示未過。未送評者列出程式退回理由，仍計入分母。",
        "",
        "| 配對 | 公司 | 直接提案 | 口徑優先 |",
        "|---|---|---|---|",
    ]
    for e in events[::2]:
        i = e["id"][:2]
        hits = [
            "、".join(i + s for s in "ab" if cases[i + s][arm]["hit"]) or "無"
            for arm in ("direct", "focus")
        ]
        lines.append(
            f"| [{i}](#pair-{i}) | {cell(e['issuer'])} | {hits[0]} | {hits[1]} |"
        )
    for event in events:
        k = event["id"]
        if k.endswith("a"):
            lines.extend(
                [
                    "",
                    f'<a id="pair-{k[:2]}"></a>',
                    "",
                    f"## {k[:2]}　{event['issuer']}　{event['period']}",
                ]
            )
        lines.extend(
            [
                "",
                f"### {k}",
                "",
                event["event"],
                "",
                f"**參考條件**　{key[k]['target']}",
                "",
                "| 項目 | 主指標和比較基準 | 評審甲 | 評審乙 |",
                "|---|---|---|---|",
            ]
        )
        for arm, name in [("direct", "直接"), ("focus", "口徑")]:
            r = cases[k][arm]
            path = r["writer"] + ".json"
            label = f"[{name} {r['alias']}]({path})"
            if not r["valid"]:
                lines.append(f"| {label} | {cell(r['failure'])} | 未送評 | 未送評 |")
                continue
            p = proposals[k, arm]
            measure = f"{p['metric']}（{p['unit']}）。{p['baseline']}"
            votes = []
            for panel in "uv":
                v = r["votes"][panel]
                symbols = "".join("✓" if v[x] else "×" for x in ("fit", "test"))
                votes.append(symbols + " " + cell(v["reason"]))
            lines.append(f"| {label} | {cell(measure)} | {votes[0]} | {votes[1]} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    (HERE / "CASES.md").write_text(build(), encoding="utf8")
