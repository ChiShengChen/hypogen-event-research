"""Fill the Nr4 comparison tables in REVISE-TABLE.md and write the original questions and cards.

REVISE-TABLE.md is written by hand in Traditional Chinese, the language of the prompts and the cards.
This script replaces what stands between its `<!-- NAME:START -->` and `<!-- NAME:END -->` markers:
the result table, one row per event, and the prompts word for word. REVISE-TABLE-CARDS.md is written
whole: for each event the question, the evidence the models saw and the cards that were judged.

    python -m research.economic_eval_revise_table --study dev72 --backbones Terra,Astra \
        --run <output>/dev72-revise-v4 --also dev=<output>/dev-revise-v4
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

from research import economic_eval as ev
from research import economic_eval_revise_v4 as r4
from research_app.research import build_context

DOCS = Path("docs/experiments/economic-mechanism-generation")
PAIR, JUDGE = "Nr4vN", "sol"
LABELS = {"mechanism": "機制", "condition": "條件與替代解釋", "prediction": "預測", "invalidation": "否證條件",
          "financial_effect": "財務影響", "baseline": "基準", "public_check": "公開查核"}
ARMS = {"N": "原生答案（N）", "Nr4": "審稿修補後（Nr4）"}
OUTCOMES = {"Nr4": "Nr4 勝", "N": "原生勝", "tie": "平手", "": "未完成"}
VOTES = {"Nr4": "Nr4", "N": "原生", "tie": "平手", "": "未投"}


def flat(text: str | None) -> str:
    return " ".join((text or "").split()).replace("|", "｜")


def outcome_label(row: dict) -> str:
    """The pair's result; a tie from two differing ballots shows both."""
    label = OUTCOMES[row["outcome"] or ""]
    if row["identical"] == "True":
        return label + "（審稿未列缺陷，卡片未改，不投票）"
    if row["outcome"] == "tie" and row["vote_1"] != row["vote_2"]:
        label += f"（兩票：{VOTES[row['vote_1']]}、{VOTES[row['vote_2']]}）"
    return label


def card_block(title: str, card: dict | None) -> list[str]:
    if not card:
        return [f"<details><summary>{title}</summary>", "", "沒有交付卡片。", "", "</details>", ""]
    lines = [f"<details><summary>{title}（{sum(len(card.get(f) or '') for f in ev.FIELDS)} 字）</summary>", ""]
    lines += [f"- **{LABELS[field]}**：{flat(card.get(field)) or '（空白）'}" for field in ev.FIELDS]
    return lines + ["", "</details>", ""]


def fill(text: str, name: str, body: str) -> str:
    """Replace what stands between the named markers; the markers must be there once."""
    pattern = re.compile(f"(<!-- {name}:START -->\n).*?(<!-- {name}:END -->)", re.S)
    if len(pattern.findall(text)) != 1:
        raise ValueError(f"marker {name} not found once")
    return pattern.sub(lambda match: match.group(1) + body + "\n" + match.group(2), text)


def summary_row(backbone: str, study: str, comparison: dict, records: list[dict]) -> str:
    chars, source, n = comparison["median_chars"], comparison["no_source_per_card"], comparison["events"]
    seconds = sorted(record["seconds"] for record in records if record["attempts"] == 1)  # one clean call
    return (f"| {backbone} | {study} | {n} | {comparison['win']} / {comparison['tie']} / {comparison['loss']} | "
            f"{comparison['score']:.3f}（{comparison['ci_low']:.3f}–{comparison['ci_high']:.3f}） | "
            f"{round(source['N'] * n)} → {round(source['Nr4'] * n)} | {chars['N']:.0f} → {chars['Nr4']:.0f} | "
            f"{seconds[len(seconds) // 2]:.0f} 秒 | {comparison['retried']} | {comparison['fallback']} |")


def load(run: Path) -> tuple[dict, dict]:
    """Comparisons by backbone, and pair rows by (event, backbone), from one run's report."""
    folder = run / "report" / f"{PAIR}-{JUDGE}"
    summary = json.loads((folder / "summary.json").read_text())
    with (folder / "pairs.csv").open(encoding="utf-8") as handle:
        rows = {(row["id"], row["backbone"]): row for row in csv.DictReader(handle)}
    return {c["backbone"]: c for c in summary["comparisons"]}, rows


def records(run: Path, events: list[dict], backbone: str) -> list[dict]:
    store = ev.Store(run)
    found = [store.read(f"cards/{event['id']}-{backbone}-Nr4.json") for event in events]
    return [record for record in found if record]


def build(root: Path, study: str, run: Path, backbones: list[str], also: list[tuple[str, Path]]) -> tuple[dict, str]:
    """The marker bodies for REVISE-TABLE.md and the text of REVISE-TABLE-CARDS.md."""
    events, _ = ev.load_events(root, study)
    comparisons, rows = load(run)
    store = ev.Store(run)
    table = ["| 模型 | 事件集 | 事件數 | Nr4 勝 / 平 / 負 | 分數（95% 區間） | 無來源數字（原生 → Nr4） | "
             "字數中位（原生 → Nr4） | 審稿呼叫耗時中位 | 重試 | 退回草稿 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    table += [summary_row(b, study, comparisons[b], records(run, events, b)) for b in backbones]
    for other, folder in also:
        other_events, _ = ev.load_events(root, other)
        table += [summary_row(b, other, comparison, records(folder, other_events, b))
                  for b, comparison in load(folder)[0].items()]
    per_event = ["| 編號 | 公司 | 公告日 | 類別 | 公告 | " + " | ".join(f"{b}：Nr4 對原生" for b in backbones) + " |",
                 "|---|---|---|---|---|" + "---|" * len(backbones)]
    cards = [f"# 題目、證據與卡片原文：{study} 的 {len(events)} 個事件", "",
             f"結果表見 [REVISE-TABLE.md](REVISE-TABLE.md)。每個事件依序列出題目、模型看到的公告摘錄，"
             f"以及 {'、'.join(backbones)} 各自的原生答案與審稿修補後的卡片。卡片文字未經修改，只把換行併成一行。", ""]
    for event in events:
        context = build_context(ev.make_event(event))
        results = [outcome_label(rows[(event["id"], b)]) for b in backbones]
        per_event.append(f"| [{event['id']}](REVISE-TABLE-CARDS.md#{event['id'].lower()}) | {flat(event['target'])} | "
                         f"{event['date']} | {event.get('group') or ''} | [8-K]({event['url']}) | "
                         + " | ".join(results) + " |")
        cards += [f"## {event['id']}", "",
                  f"**{flat(event['target'])}**，{event['date']} 公告，類別：{event.get('group') or '未分類'}。"
                  f"[公告原文]({event['url']})", "", f"**題目**：{context['event_text']}", "",
                  f"研究期間：{context['as_of'][:10]} 至 {context['horizon']}。", "",
                  "<details><summary>模型看到的公告摘錄</summary>", ""]
        cards += [f"> {flat(item['quote'])}" for item in context["evidence"]] + ["", "</details>", ""]
        for backbone, result in zip(backbones, results):
            cards += [f"**{backbone}**：{result}", ""]
            for arm, title in ARMS.items():
                record = store.read(f"cards/{event['id']}-{backbone}-{arm}.json") or {}
                cards += card_block(f"{backbone} {title}", record.get("card"))
    question = build_context(ev.make_event(events[0]))["event_text"].replace(events[0]["target"], "〔公司名稱〕")
    quote = lambda text: "\n".join(f"> {line}" for line in text.strip().split("\n"))  # noqa: E731
    bodies = {"SUMMARY": "\n".join(table), "EVENTS": "\n".join(per_event), "QUESTION": quote(question),
              "NATIVE_PROMPT": quote(ev.NATIVE_PROMPT), "REVISE_PROMPT": quote(r4.PROMPT),
              "JUDGE_PROMPT": quote(ev.JUDGE_PROMPT)}
    return bodies, "\n".join(cards) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--study", default="dev72")
    parser.add_argument("--run", type=Path, required=True, help="the study's Nr4 run folder")
    parser.add_argument("--backbones", default="Terra,Astra")
    parser.add_argument("--also", action="append", default=[], metavar="STUDY=RUN",
                        help="another study's Nr4 run, for the result table only")
    parser.add_argument("--docs", type=Path, default=DOCS)
    args = parser.parse_args()
    root = Path.cwd()
    also = [(item.split("=", 1)[0], Path(item.split("=", 1)[1])) for item in args.also]
    bodies, cards = build(root, args.study, args.run, args.backbones.split(","), also)
    path = root / args.docs / "REVISE-TABLE.md"
    text = path.read_text(encoding="utf-8")
    for name, body in bodies.items():
        text = fill(text, name, body)
    path.write_text(text, encoding="utf-8")
    (root / args.docs / "REVISE-TABLE-CARDS.md").write_text(cards, encoding="utf-8")
    print(json.dumps({"table_bytes": len(text.encode()), "cards_bytes": len(cards.encode())}))


if __name__ == "__main__":
    main()
