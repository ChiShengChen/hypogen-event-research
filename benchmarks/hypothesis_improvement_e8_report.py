"""Replay E8 selections, export anonymous review, and reconcile analyst ballots."""

import argparse
import json
from math import comb
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from pydantic import ValidationError

from benchmarks import hypothesis_improvement_e8 as e8
from benchmarks.hypothesis_improvement_review import CANDIDATE_CHECKS, plain, read_sheet, write_csv, write_text
from research_app import research, schema
from research_app.adapters import AdapterError


e1, e7, first_draft = e8.e1, e8.e7, e8.first_draft
journal, digest = e8.journal, e8.digest
CHECKS = (*CANDIDATE_CHECKS, "gap_correct")
SHEET = ("case", "code", "reviewer_id", *CHECKS, "seconds", "reason")
FIELDS = {
    "stance": "觀點", "mechanism": "傳導機制", "endpoint": "財務終點", "period": "觀察期間",
    "condition": "必要條件", "baseline": "基準", "observation": "公開觀察",
    "contrary_outcome": "反證", "public_source": "查證來源", "alternative": "替代解釋",
    "scale": "量級或缺口", "citations": "引文識別碼", "missing_information_note": "缺件說明",
}
INSTRUCTIONS = [
    "# E8 匿名覆核表", "",
    "請獨立讀完每案的點時證據及匿名卡，依證據和題目填表。每行必填研究員代號和具體理由。"
    "判定填 1 或 0，可另記覆核秒數。未完成的判定請留空。", "",
    "- fact_grounded　所用事實可定位到可見證據，推測保留必要條件。",
    "- mechanism　財務傳導清楚且能解釋中間營運或合約步驟。",
    "- financial_endpoint　發行人、財務變數、期間與方向正確，未知金額可以留待驗證。",
    "- public_test　寫出有辨別力的公開觀察與反證。未披露本身不構成反證。",
    "- target_path　可支持的機制回答正例題目中的主要路徑，可認可等價表述。若參考裁定有問題請記理由。",
    "- unsupported_attribution　把未經證據支持的因果歸因當成已確立的事實。",
    "- major_error　公司、財務口徑、期間、數額或方向有足以改變結論的錯誤。",
    "- gap_correct　負例精確指出哪些觀察才能解決歸因，並保留待判。正例此欄填 0。",
    "- 缺件說明卡覆核 gap_correct 與兩個錯誤欄，其餘填 0。", "",
    "理由請指出關鍵引文或缺失前提。請只使用點時證據區內的內容。參考裁定可供對照，"
    "公司來源網址只用於定位同一歷史文件。", "",
]


def receipt_states(root, requests):
    states = {}
    for ident, arm, _, binding in e8.jobs(requests):
        path = journal.receipt(root / "generation", ident, arm)
        if not path.is_file():
            states[ident, arm] = {"status": "pending"}
            continue
        row = e1.read(path)
        if row["request_sha256"] != binding["request_sha256"] or (row["case"], row["call"]) != (ident, arm):
            raise ValueError(f"{ident} {arm} 收據與封存請求不一致")
        states[ident, arm] = row
    return states


def inventory(cases, requests, states):
    items, outcomes, rejected = {}, {}, []
    for ident, case in cases.items():
        context = json.loads(requests[ident]["hypogen"]["prompt"].rsplit("\n\n", 1)[-1])
        task = case["context"] | {"claims": context["claims"], "reference": case["reference_for_review"],
                                  "positive": case["positive"]}
        candidates, outcomes[ident] = {}, {}
        for arm in e8.ARMS:
            row = states[ident, arm]
            outcomes[ident][arm] = row["status"]
            if row["status"] != "completed":
                continue
            try:
                if arm == "hypogen":
                    event = schema.Event.model_validate(case["event"])
                    output = research.build_report(event, e1.ReplayV12(row["response"]))
                else:
                    output = e8.e6.LinkedHypotheses.model_validate(row["response"]).model_dump(mode="json")
                for kind, contents in first_draft.displayed(output):
                    e7.review.add_card(candidates, contents, {"method": arm, "kind": kind})
            except (ValidationError, AdapterError) as exc:
                outcomes[ident][arm] = "validation_error"
                rejected.append({"case": ident, "issuer": case["issuer"], "arm": arm, "reason": str(exc)})
        items[ident, digest(task)] = {"task": task, "candidates": candidates, "gaps": {}}
    return items, outcomes, rejected


def lines_for_review(cards):
    lines = ["# E8 匿名卡片", ""]
    for alias, entry in cards.items():
        task = entry["task"]
        lines.extend((f"## {alias}", "", plain(task["event_text"]), "",
                      f"研究標的　{plain(task['target'])}", "",
                      f"點時截止　{plain(task['as_of'])}　研究期限　{plain(task['horizon'])}", "",
                      f"參考裁定　{plain(task['reference'])}", "", "### 可見證據", ""))
        for span in task["evidence"]:
            lines.extend((f"- **{plain(span['id'])}**　{plain(span['quote'])}",
                          f"  - {plain(span['text_format'])} · {plain(span['published_at'])} · {plain(span['source'])}"))
        lines.extend(("", "### 主張索引", ""))
        for claim in task["claims"]:
            source = claim.get("evidence_id") or "無引文"
            lines.append(f"- **{plain(claim['id'])}**　{plain(claim['kind'])} · {plain(source)} · {plain(claim['text'])}")
        lines.append("")
        for code, content in entry["candidates"].items():
            lines.extend((f"### {code}", ""))
            lines.extend(f"- {label}　{plain(content[field])}" for field, label in FIELDS.items() if field in content)
            lines.append("")
    return lines


def vocabulary(cards):
    return {(alias, code): content for alias, entry in cards.items() for code, content in entry["candidates"].items()}


def export_ballots(root, cards):
    folder = root / "blind-review"
    folder.mkdir(exist_ok=True)
    # Only method-neutral material travels with each ballot.
    public = {alias: value | {"task": {key: field for key, field in value["task"].items() if key != "positive"}}
              for alias, value in cards.items()}
    journal.atomic(folder / "cards.json", public)
    write_text(folder / "cards.md", lines_for_review(public))
    write_text(folder / "README.md", INSTRUCTIONS)
    for copy in ("a", "b"):
        name = f"ballot-{copy}.csv"
        path = folder / name
        if not path.exists():
            write_csv(path, SHEET, ({"case": alias, "code": code} for alias, code in vocabulary(cards)))
        with ZipFile(root / f"e8-reviewer-{copy}.zip", "w", ZIP_DEFLATED) as archive:
            # Keep completed local ballots out of regenerated distribution packages.
            blank = folder / "blank.csv"
            write_csv(blank, SHEET, ({"case": alias, "code": code} for alias, code in vocabulary(cards)))
            archive.write(blank, name)
            blank.unlink()
            for shared in ("cards.json", "cards.md", "README.md"):
                archive.write(folder / shared, shared)


def read_ballot(path, expected, cards):
    rows = read_sheet(path, expected, SHEET, CHECKS)
    for (alias, code), row in rows.items():
        if "missing_information_note" in expected[alias, code] and any(row[k] == "1" for k in (*e7.review.ASSESSMENT, "target_path")):
            raise ValueError(f"{path.name} 的缺件說明卡 {code} 有不適用判定")
        if cards[alias]["task"]["positive"] and row["gap_correct"] == "1":
            raise ValueError(f"{path.name} 的正例卡 {code} 不適用 gap_correct")
    ids = {row["reviewer_id"] for row in rows.values()}
    if len(ids) > 1:
        raise ValueError(f"{path.name} 需要同一位研究員代號")
    return rows, ids


def reconcile(root, folder, cards):
    expected = vocabulary(cards)
    a, a_ids = read_ballot(folder / "ballot-a.csv", expected, cards)
    b, b_ids = read_ballot(folder / "ballot-b.csv", expected, cards)
    if a_ids & b_ids:
        raise ValueError("A 和 B 覆核須由不同研究員填寫")
    disputed = {key: [field for field in CHECKS if a[key][field] != b[key][field]]
                for key in sorted(a.keys() & b.keys()) if any(a[key][field] != b[key][field] for field in CHECKS)}
    coverage = {"cards": len(expected), "reviewer_a": len(a), "reviewer_b": len(b),
                "disputed": len(disputed), "adjudicated": 0}
    if a.keys() != expected.keys() or b.keys() != expected.keys():
        return coverage, None
    if disputed:
        third = root / "adjudication"
        third.mkdir(exist_ok=True)
        cases = {}
        for alias, code in disputed:
            entry = cases.setdefault(alias, {"task": cards[alias]["task"], "candidates": {}})
            entry["candidates"][code] = expected[alias, code]
        write_text(third / "cards.md", lines_for_review(cases))
        write_text(third / "README.md", INSTRUCTIONS)
        write_csv(third / "ballot-c.csv", SHEET, ({"case": alias, "code": code} for alias, code in disputed))
    c, c_ids = read_ballot(folder / "ballot-c.csv", {key: expected[key] for key in disputed}, cards)
    if c_ids & (a_ids | b_ids):
        raise ValueError("第三票須由獨立研究員填寫")
    coverage["adjudicated"] = len(c)
    if c.keys() != disputed.keys():
        return coverage, None
    votes = {key: {field: bool(int(c[key][field] if field in disputed.get(key, ()) else a[key][field]))
                   for field in CHECKS} for key in expected}
    detail = [{"case": alias, "code": code, "votes": [ratings[alias, code] for ratings in (a, b, c)
                                                        if (alias, code) in ratings],
               "adjudication": votes[alias, code], "disagreement_fields": disputed.get((alias, code), [])}
              for alias, code in expected]
    return coverage, (votes, detail)


def exact_mcnemar(comparison):
    wins, losses = comparison["wins"], comparison["losses"]
    count = wins + losses
    return min(1.0, 2 * sum(comb(count, i) for i in range(min(wins, losses) + 1)) / 2**count)


def metric_summary(selection, cases):
    summary = e7.summarize(selection, cases)
    for comparison in summary["comparisons"].values():
        for metric in comparison.values():
            metric["mcnemar_exact_two_sided"] = exact_mcnemar(metric) if metric["paired"] else None
    return summary


def brief(root, value, summary=None):
    lines = ["# E8 新事件跨欄獨立確認", "",
             "24 案，16 正例及 8 負例。固定點時證據，每案兩種首稿，各用一次 Astra。", "",
             f"生成收據完成 {value['generation_completed']}／{value['generation_assigned']}，"
             f"待收據 {value['generation_pending']}。", ""]
    if value["review_status"] == "awaiting_generation":
        lines.append("兩組生成收據齊備後匯出匿名票。")
    else:
        coverage = value.get("review_coverage", {"reviewer_a": 0, "reviewer_b": 0, "disputed": 0, "adjudicated": 0})
        lines.extend((f"匿名卡片 {value['cards']} 張。A 已評 {coverage['reviewer_a']} 張，B 已評 {coverage['reviewer_b']} 張。"
                      f"已裁定 {coverage['adjudicated']}／{coverage['disputed']} 張分歧卡。", "",
                      f"兩組原稿均透過各自發布或格式檢查的案例 {value['paired_generation_cases']}／24。", "",
                      "[研究員 A](e8-reviewer-a.zip) · [研究員 B](e8-reviewer-b.zip) · [逐案選擇](selection.json)", "",
                      "| 方法 | 選入候選 | 有多張卡共用單段引文的案例 |",
                      "| --- | ---: | ---: |"))
        for method, arm in value["selection_summary"].items():
            lines.append(f"| {e7.LABELS[method]} | {arm['selected']} | {arm['shared_span_cases']} |")
        if value["validation_failures"]:
            lines.extend(("", "## 原稿驗證失敗", "",
                          "這些原稿有生成收據，發布或格式驗證失敗。計分時留在全數分派分母。", ""))
            for row in value["validation_failures"]:
                arm = "Hypogen" if row["arm"] == "hypogen" else "純 Astra"
                lines.append(f"- {row['case']} {plain(row['issuer'])} · {arm}。{plain(row['reason'])}。")
    if summary is not None:
        lines.extend(("", "## 人工盲評結果", "", "[逐案評分、配對統計與評審理由](e8-results.json)", "",
                      "| 方法 | 正例命中 | 負例成功 | 負例錯誤歸因 | 重大錯誤案 | 選入／可用候選 |",
                      "| --- | ---: | ---: | ---: | ---: | ---: |"))
        for method, row in summary["methods"].items():
            lines.append(f"| {e7.LABELS[method]} | {row['principal_hits']}/{summary['positive_cases']} | "
                         f"{row['negative_successes']}/{summary['negative_cases']} | {row['negative_attribution_cases']} | "
                         f"{row['major_error_cases']} | {row['selected']}/{row['usable']} |")
    write_text(root / "e8-report.md", lines)


def prepare(root, ballots=None):
    manifest, cases, requests = e8.load(root)
    states = receipt_states(root, requests)
    progress = {"manifest_sha256": digest(manifest), "generation_assigned": len(states),
                "generation_completed": sum(row["status"] == "completed" for row in states.values()),
                "generation_pending": sum(row["status"] == "pending" for row in states.values())}
    if progress["generation_pending"]:
        if ballots is not None:
            raise ValueError("E8 尚有未完成的派發，人工評分等待正式匿名票")
        progress["review_status"] = "awaiting_generation"
        journal.atomic(root / "e8-status.json", progress)
        brief(root, progress)
        return progress
    inputs, execution, rejected = inventory(cases, requests, states)
    cards, mapping = e7.review.package_data(inputs, manifest["review_salt"])
    selection = e7.select_cases(inputs, cards, mapping)
    binding = {"manifest_sha256": digest(manifest), "cards_sha256": digest(cards)}
    journal.atomic(root / "selection.json", binding | {"execution": execution, "cases": selection})
    key_path = root / "review-key.restricted.json"
    journal.atomic(key_path, binding | {"cases": mapping})
    key_path.chmod(0o600)
    export_ballots(root, cards)
    progress |= {"review_status": "awaiting_human_ballots", "cards": len(vocabulary(cards)),
                 "validation_failures": rejected,
                 "paired_generation_cases": sum(all(row[arm] == "completed" for arm in e8.ARMS) for row in execution.values()),
                 "selection_summary": {method: {
                     "selected": sum(len(row["methods"][method]["selected_ids"]) for row in selection.values()),
                     "shared_span_cases": sum(row["methods"][method]["citation_withdrawal"]["worst_paragraph"] > 1
                                              for row in selection.values())}
                     for method in e7.LABELS}}
    summary = None
    if ballots is not None:
        coverage, result = reconcile(root, ballots, cards)
        progress["review_coverage"] = coverage
        if result is not None:
            votes, detail = result
            marked = e7.score(selection, cards, votes)
            paired = {ident: outcome for ident, outcome in marked.items()
                      if all(execution[ident][arm] == "completed" for arm in e8.ARMS)}
            summary = metric_summary(selection, marked)
            journal.atomic(root / "e8-results.json", binding | {
                "review_kind": "two_human_analysts_with_independent_adjudication",
                "review_coverage": coverage, "all_assigned": summary,
                "paired_generation": metric_summary({ident: selection[ident] for ident in paired}, paired),
                "cases": marked, "ballots": detail})
            progress["review_status"] = "complete"
        elif coverage["reviewer_a"] == coverage["reviewer_b"] == coverage["cards"]:
            progress["review_status"] = "awaiting_independent_adjudication"
    if summary is None and (root / "e8-results.json").is_file():
        existing = e1.read(root / "e8-results.json")
        if any(existing[key] != value for key, value in binding.items()):
            raise ValueError("已有正式裁定與本次生成卡片不符")
        summary = existing["all_assigned"]
        progress.update(review_status="complete", review_coverage=existing["review_coverage"])
    journal.atomic(root / "e8-status.json", progress)
    brief(root, progress, summary)
    return progress


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=e8.OUT)
    parser.add_argument("--ballots", type=Path)
    args = parser.parse_args()
    with journal.exclusive(args.out):
        state = prepare(args.out, args.ballots)
    print(f"E8 生成 {state['generation_completed']}/{state['generation_assigned']}，"
          f"匿名覆核卡 {state.get('cards', 0)}。{args.out / 'e8-report.md'}")


if __name__ == "__main__":
    main()
