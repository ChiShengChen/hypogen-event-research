"""Export E5 analyst ballots and summarize paired results from sealed receipts."""

import argparse
from pathlib import Path
from random import Random
from secrets import token_hex
from zipfile import ZIP_DEFLATED, ZipFile

from benchmarks import earnings_execution as journal
from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as grading
from benchmarks import hypothesis_improvement_e4_grades as grades
from benchmarks import hypothesis_improvement_e5 as pilot
from benchmarks import hypothesis_improvement_review as review
from benchmarks.v9_equal import digest


def bind_published_cards(cards, inventory):
    by_task = {task_sha: (event_id, entry) for (event_id, task_sha), entry in inventory.items()}
    if len(by_task) != len(inventory) or len(cards) != len(by_task):
        raise ValueError("匿名卡片數量與封存案例不符")
    mapping = {}
    for alias, card in cards.items():
        task_sha = digest(card["task"])
        if task_sha not in by_task:
            raise ValueError(f"{alias} 的研究任務與封存不符")
        event_id, entry = by_task.pop(task_sha)
        row = {"event_id": event_id, "task_sha256": task_sha}
        for kind, _, _, _ in review.SHEETS:
            shown = {code: digest(content) for code, content in card[kind].items()}
            if set(shown.values()) != entry[kind].keys() or len(shown) != len(entry[kind]):
                raise ValueError(f"{alias} 的匿名卡內容與封存不符")
            row[kind] = {code: entry[kind][fingerprint]["records"] for code, fingerprint in shown.items()}
        mapping[alias] = row
    return mapping


def export_ballots(root, inventory, cases, *, name="E5"):
    folder = root / "blind-review"
    folder.mkdir(exist_ok=True)
    filename = root / "review-key.restricted.json"
    fingerprint = digest([{"case_key": key, **inventory[key]} for key in sorted(inventory)])
    salt = None
    if filename.is_file():
        key = e1.read(filename)
        if key["inventory_sha256"] != fingerprint:
            raise ValueError(f"{name} 卡片內容與原匿名清冊不同")
        salt = key["salt"]
    cards_path = folder / "cards.json"
    if salt is None and cards_path.is_file():
        cards = e1.read(cards_path)
        mapping = bind_published_cards(cards, inventory)
    else:
        salt = salt or token_hex(32)
        cards, mapping = review.package_data(inventory, salt)
    journal.atomic(filename, {"salt": salt, "inventory_sha256": fingerprint, "cases": mapping})
    filename.chmod(0o600)
    journal.atomic(cards_path, cards)
    review.write_text(folder / "cards.md", review.review_lines(cards, name))
    reference = ["# 預先封存的主要路徑與缺件", "",
                 "依卡片的點時證據獨立判定。其他有依據、可查證的補充機制可給可用分。", ""]
    for alias, record in mapping.items():
        reference.extend((f"## {alias}", "", cases[record["event_id"]]["reference_for_review"], ""))
    review.write_text(folder / "reference.md", reference)
    review.write_text(folder / "README.md", [
        f"# {name} 獨立人工盲評", "",
        "閱讀 [卡片](cards.md) 及 [封存參考](reference.md)，以個別候選及缺件說明為評分單位。",
        "每位研究員用自己的代號填寫 CSV。判定填 1（是）或 0（否），不能判定時保留空白並說明原因。",
        "reason 填寫具體來源或判斷理由，seconds 可填覆核秒數。", "",
        "- fact_grounded 檢查事實與可定位引文，未成立的前提應以條件表示。",
        "- mechanism 檢查事件、營運步驟與財務終點之間的傳導。",
        "- financial_endpoint 檢查標的、財務變數、方向、口徑和期間。",
        "- public_test 檢查能否用公開資訊支持主張或辨別競爭解釋。",
        "- target_path 檢查是否命中參考所指的主要路徑，補充機制仍可獲可用判定。",
        "- unsupported_attribution 標記無證據卻當作已成立的歸因。",
        "- major_error 標記足以改變結論的重大錯誤。",
        "- mechanism_family 可用候選填家族名稱，同一事件中相同機制填相同名稱。",
        "- gap_correct 檢查能否指出真正缺件並保留尚待查證的歸因。",
    ])
    for side in ("a", "b"):
        with ZipFile(root / f"{name.lower()}-reviewer-{side}.zip", "w", compression=ZIP_DEFLATED) as archive:
            for member in ("README.md", "cards.md", "cards.json", "reference.md"):
                archive.write(folder / member, member)
            for kind, stem, fields, _ in review.SHEETS:
                member = f"{stem}-{side}.csv"
                template = root / f"empty-{member}"
                review.write_csv(template, fields, ({"case": case, "code": code}
                                                    for case, row in cards.items() for code in row[kind]))
                archive.write(template, member)
                path = folder / member
                if not path.is_file():
                    path.write_bytes(template.read_bytes())
                template.unlink()
    return folder, mapping


def accepted_ballots(root, folder, mapping):
    result, pending = {}, {}
    for kind, stem, fields, checks in review.SHEETS:
        vocabulary = {(case, code) for case, row in mapping.items() for code in row[kind]}
        a, b, c = (review.read_sheet(folder / f"{stem}-{side}.csv", vocabulary, fields, checks)
                   for side in ("a", "b", "c"))
        for key in a.keys() & b.keys():
            if a[key]["reviewer_id"] == b[key]["reviewer_id"]:
                raise ValueError(f"兩輪須為不同研究員 {key}")
        disagreements = {}
        kept_a, kept_b, adjudicated = {}, {}, {}
        for key in sorted(a.keys() & b.keys()):
            differs = [field for field in checks if a[key][field] != b[key][field]]
            if differs:
                disagreements[key] = differs
                if key not in c:
                    continue
                if c[key]["reviewer_id"] in (a[key]["reviewer_id"], b[key]["reviewer_id"]):
                    raise ValueError(f"裁定須由另一位研究員完成 {key}")
                adjudicated[key] = {field: int(c[key][field]) for field in differs}
            kept_a[key], kept_b[key] = a[key], b[key]
        if c.keys() - disagreements.keys():
            raise ValueError(f"{stem}-c.csv 包含兩輪原評一致或未配對的卡片")
        template = root / f"{stem}-adjudication-template.csv"
        review.write_csv(template, fields, ({"case": case, "code": code}
                                            for case, code in disagreements if (case, code) not in c))
        pending[kind] = {"cards": len(vocabulary), "reviewer_a": len(a), "reviewer_b": len(b),
                         "paired": len(a.keys() & b.keys()), "adjudicated": len(adjudicated),
                         "unresolved_disagreements": [{"case": key[0], "code": key[1], "fields": differs}
                                                      for key, differs in disagreements.items() if key not in c]}
        result[kind] = kept_a, kept_b, adjudicated
    a, b, adjudicated = result["candidates"]
    candidates = grades.candidate_labels(mapping, (a, b), adjudicated)
    a, _, adjudicated = result["gaps"]
    gaps = {record["trial_id"]: (adjudicated[key]["gap_correct"] == 1
                                if key in adjudicated else row["gap_correct"] == "1")
            for key, row in a.items() for record in mapping[key[0]]["gaps"][key[1]]}
    return candidates, gaps, pending


def compare(rows, methods, field):
    left, right = methods
    outcomes = [(row["methods"][left][field], row["methods"][right][field]) for row in rows]
    diffs = [int(a) - int(b) for a, b in outcomes if a is not None and b is not None]
    interval = point = None
    if len(diffs) == len(outcomes) and diffs:
        point = sum(diffs) / len(diffs)
        random = Random(6224)
        sampling = sorted(sum(random.choices(diffs, k=len(diffs))) / len(diffs) for _ in range(5000))
        interval = [sampling[125], sampling[4874]]
    return {"paired": len(diffs), "assigned": len(rows), "wins": diffs.count(1), "losses": diffs.count(-1),
            "paired_rate_delta": point, "case_bootstrap_95_percent": interval}


def execution_complete(execution):
    return all(stage["statuses"].get("queued", 0) == 0
               for stage in (execution["generation"], execution["selection"]))


def candidate_coverage(pools, cases):
    complete = [key for key, row in pools["cases"].items() if row["pool"] is not None]
    nonempty = [key for key in complete if pools["cases"][key]["pool"]["candidates"]]
    ordered = {}
    for ident in complete:
        methods = cases[ident]["methods"]
        fixed = set(methods["round_robin"]["selected_ids"])
        overlap = set(methods["overlap"]["selected_ids"])
        if overlap != fixed:
            ordered[ident] = {"added": sorted(overlap - fixed), "removed": sorted(fixed - overlap)}
    return {"complete_pools": len(complete), "nonempty_pools": len(nonempty),
            "positive_nonempty_pools": sum(cases[key]["positive"] for key in nonempty),
            "fixed_and_overlap_same_sets": len(complete) - len(ordered),
            "fixed_and_overlap_differences": ordered}


def summarize(root, manifest, data, pools, selection, execution):
    cases = selection["cases"]
    out = root
    if not execution_complete(execution):
        out = root / "interim-review" / digest(pools)[:16]
        out.mkdir(parents=True, exist_ok=True)
    folder, mapping = export_ballots(out, grading.review_inventory(pools), data["cases"])
    consensus, gaps, panels = accepted_ballots(out, folder, mapping)
    quality = grading.quality(pools, cases, consensus, gaps)
    positive = [quality[key] for key, case in cases.items() if case["positive"]]
    negative = [quality[key] for key, case in cases.items() if not case["positive"]]
    summary = {"manifest_sha256": digest(manifest), "scope": "paired_confirmation_pilot",
               "selection_sha256": digest(selection), "execution": execution,
               "execution_complete": execution_complete(execution), "analyst_review": panels,
               "analyst_review_complete": execution_complete(execution)
               and any(row["cards"] for row in panels.values())
               and all(row["paired"] == row["cards"] and not row["unresolved_disagreements"] for row in panels.values()),
               "candidate_coverage": candidate_coverage(pools, cases),
               "quality": quality, "comparisons": {}, "methods": {}}
    for baseline in ("round_robin", "generic_rank"):
        summary["comparisons"][f"overlap/{baseline}"] = {
            "principal": compare(positive, ("overlap", baseline), "supported_principal_hit_at_3"),
            "negative": compare(negative, ("overlap", baseline), "negative_task_success"),
        }
    methods = summary["methods"]
    for method in pilot.METHODS:
        methods[method] = {
            "complete": sum(case["methods"][method]["status"] == "completed" for case in cases.values()),
            "selected": sum(len(case["methods"][method]["selected_ids"]) for case in cases.values()),
            "positive_hit": grading.fraction([row["methods"][method]["supported_principal_hit_at_3"] for row in positive]),
            "negative_success": grading.fraction([row["methods"][method]["negative_task_success"] for row in negative]),
            "negative_attribution": grading.fraction([row["methods"][method]["unsupported_attribution"] for row in negative]),
            "major_error": grading.fraction([row["methods"][method]["major_error"] for row in quality.values()]),
        }
    journal.atomic(out / "e5-results.json", summary)
    render(out, cases, quality, summary)
    print(f"E5 覆核包及報告已更新 {out}")


def render(out, cases, quality, summary):
    status = ("執行及兩位研究員的覆核已完成。" if summary["analyst_review_complete"]
              else "判定依已完成的人工表單更新，尚待裁定的分數保留待查。")
    if not summary["execution_complete"]:
        status = "這批呼叫尚有未派發試次，這一版可供檢查目前的原稿與收據。"
    generation, model_rank = (summary["execution"][key] for key in ("generation", "selection"))
    raw_usage = generation["usage"]
    rank_usage = model_rank["usage"]
    coverage = summary["candidate_coverage"]
    lines = ["# E5 固定候選池確認先導", "", status, "",
             f"原稿生成已派發 {generation['started']} 次，回傳用量 {generation['usage_observed']} 筆，"
             f"其中輸入 {raw_usage['input_tokens']:,}、輸出 {raw_usage['output_tokens']:,} tokens。"
             f"S1 排序派發 {model_rank['started']} 次，回傳用量 {model_rank['usage_observed']} 筆，"
             f"其中輸入 {rank_usage['input_tokens']:,}、輸出 {rank_usage['output_tokens']:,} tokens。", "",
             f"完整候選池 {coverage['complete_pools']} 案，有候選 {coverage['nonempty_pools']} 案，"
             f"其中正例 {coverage['positive_nonempty_pools']} 案。固定順位與重疊組交付相同候選集合 "
             f"{coverage['fixed_and_overlap_same_sets']} 案。", "",
             "[分析資料](e5-results.json) · [覆核包 A](e5-reviewer-a.zip) · [覆核包 B](e5-reviewer-b.zip)", "",
             "| 方法 | 完成案例 | 選入條數 | 正例命中 | 負例成功 | 負例錯誤歸因 | 重大錯誤 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for method, row in summary["methods"].items():
        lines.append(f"| {pilot.LABELS[method]} | {row['complete']}/24 | {row['selected']} | "
                     f"{row['positive_hit']} | {row['negative_success']} | {row['negative_attribution']} | "
                     f"{row['major_error']} |")
    lines.extend(("", "## 同案配對", "",
                  "勝是重疊組命中而對照未命中，負是反向結果。差值與抽樣區間待全數判定後填入。", "",
                  "| 比較 | 正例已判／分派 | 勝／負 | 命中率差 | 95% 事件抽樣區間 |",
                  "| --- | ---: | ---: | ---: | ---: |"))
    for name, row in summary["comparisons"].items():
        principal = row["principal"]
        estimate = principal["paired_rate_delta"]
        lower, upper = principal["case_bootstrap_95_percent"] or (None, None)
        interval = f"{lower:+.1%} 至 {upper:+.1%}" if lower is not None else "待判"
        spread = f"{estimate:+.1%}" if estimate is not None else "待判"
        opponent = pilot.LABELS[name.split("/")[1]]
        lines.append(f"| 重疊／{opponent} | {principal['paired']}/{principal['assigned']} | "
                     f"{principal['wins']}/{principal['losses']} | {spread} | {interval} |")
    lines.extend(("", "## 原稿、放行與最終選擇", "",
                  "有主要路徑而未被選出的案件，可按原始及放行紀錄辨別損失位置。○ 為是，× 為否，？為待判。", "",
                  "| 案例 | 發行人 | 原稿含主要路徑 | 放行池含主要路徑 | 固定順位 | 模型排序 | 重疊 |",
                  "| --- | --- | --- | --- | --- | --- | --- |"))
    mark = {True: "○", False: "×", None: "？"}
    for key, case in cases.items():
        if not case["positive"]:
            continue
        row = quality[key]
        picked = [mark[row["methods"][method]["supported_principal_hit_at_3"]] for method in pilot.METHODS]
        lines.append(f"| {key} | {case['issuer']} | {mark[row['raw_oracle_hit']]} | "
                     f"{mark[row['admitted_oracle_hit']]} | {' | '.join(picked)} |")
    review.write_text(out / "e5-report.md", lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=pilot.OUT)
    args = parser.parse_args()
    with journal.exclusive(args.out):
        manifest, data = pilot.load(args.out)
        execution = e1.read(args.out / "execution.json")
        if execution["manifest_sha256"] != digest(manifest):
            raise ValueError("執行帳本與封存不符")
        pools = e1.read_pools(args.out, manifest, data["cases"])
        cases, jobs = pilot.selection_jobs(manifest, data, pools)
        selection = pilot.resolve_selection(args.out, manifest, pools, cases, jobs)
        summarize(args.out, manifest, data, pools, selection, execution)


if __name__ == "__main__":
    main()
