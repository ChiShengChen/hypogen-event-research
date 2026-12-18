"""Build the human-readable side-by-side audit from the frozen ballots."""

from .design import ARMS, HERE, JUDGES, WRITERS, packets, read, references, require
from .score import evaluate


def render():
    votes = read(HERE / "ratings.json")
    result = evaluate(votes)
    criteria = references(HERE / "key.json")
    index = {x["id"]: x for x in read(HERE / "events.json")}
    reasons = {j: {r["id"]: r["reason"] for r in rows} for j, rows in votes.items()}
    aliases, _ = packets()
    originals = {
        (aliases[x["id"]], WRITERS[w][0]): x["proposal"]
        for w, rows in read(HERE / "answers.json").items()
        for x in rows
    }
    lines = [
        "# 12 對事件，逐題比較",
        "",
        "[回到結果](README.md) · [評讀標準](PROTOCOL.md) · [原始提案](answers.json) · [原始評語](ratings.json)",
        "",
        "先讀兩份事件的差別，再看各組怎麼量。表格列出通過的事件編號，兩題都通過才計一對。甲、乙是兩個分開的模型評讀工作階段。下方的「改查條件」未提供給評讀者。",
        "",
        "| 配對 | 公司 | 直接組 | P4 |",
        "| --- | --- | --- | --- |",
    ]
    cases = result["cases"]
    for pair in result["pairs"]:
        passed = [
            "、".join(s for s in (pair + "a", pair + "b") if cases[s][arm]["pass"])
            or "無"
            for arm in ARMS
        ]
        lines.append(
            f"| [{pair}](#pair-{pair}) | {index[pair + 'a']['issuer']} | {passed[0]} | {passed[1]} |"
        )
    for sid, arms in cases.items():
        item = index[sid]
        key = criteria[sid]
        if sid.endswith("a"):
            lines.extend(
                [
                    "",
                    f"## Pair {sid[:2]}",
                    "",
                    f"**{item['issuer']} · {item['period']}**",
                ]
            )
        lines.extend(
            [
                "",
                f"### {sid}",
                "",
                item["event"],
                "",
                "**事前目標**　" + key["target"],
                "",
                "**接受範圍**　" + key["accept"],
                "",
                "**原因**　" + key["why"],
                "",
            ]
        )
        for arm, label in zip(ARMS, ("直接組", "P4"), strict=True):
            row = arms[arm]
            proposal = originals[sid, arm]
            mark = "通過" if row["pass"] else "未通過"
            lines.extend([f"**{label} · {mark} · {row['review']}**", ""])
            if row["rejection"]:
                lines.extend([row["rejection"], ""])
            else:
                lines.extend(
                    [
                        f"- 主查指標（{proposal['unit']}）　{proposal['metric']}",
                        f"- 基準　{proposal['baseline']}",
                        f"- 改查條件　{proposal['switch_if']} → {proposal['alternative_metric']}",
                    ]
                )
            for name, j in zip(("甲", "乙"), JUDGES, strict=True):
                lines.append(f"- 評讀者{name}　{reasons[j][row['review']]}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


if __name__ == "__main__":
    require(
        render() == (HERE / "CASES.md").read_text(encoding="utf8"),
        "case report changed",
    )
