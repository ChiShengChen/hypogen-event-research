"""Summarize a saved E1 execution and export its method-blind review packet."""

import argparse
import csv
from collections import Counter
from io import StringIO
from itertools import combinations
from math import ceil
from pathlib import Path
from statistics import mean, median
from zipfile import ZIP_DEFLATED, ZipFile

from benchmarks import hypothesis_improvement as experiment
from benchmarks import hypothesis_improvement_review as review
from benchmarks.v9_equal import digest, journal


METHOD_NAMES = {
    "round_robin": "S0 固定順位", "generic_rank": "S1 一般排序", "target_bridge": "S2 財務終點與前提",
}


def review_inventory(pools):
    cases = {}
    for case_id, row in pools["cases"].items():
        task = review.add_case(cases, case_id, row["context"])
        for trial in row["trials"]:
            admitted = {item["candidate_id"] for item in trial["admitted_candidates"] or []}
            for item in trial["raw_candidates"] or []:
                if isinstance(item["content"], dict):
                    review.add_candidate(task["candidates"], item, {
                        "trial_id": trial["trial_id"], "admitted": item["candidate_id"] in admitted,
                    })
            if trial["status"] == "completed":
                gap = trial.get("gap")
                review.add_card(task["gaps"], gap, {"trial_id": trial["trial_id"]})
    return cases


def latency(rows):
    seconds = sorted(row["elapsed_seconds"] for row in rows if row.get("elapsed_seconds") is not None)
    return (f"{median(seconds):.1f} 秒／{seconds[ceil(.95 * len(seconds)) - 1]:.1f} 秒"
            if seconds else "無觀測值")


def display_hash(content):
    return digest({name: content[name] for name in review.CANDIDATE_FIELDS if name in content})


def selected_content(case, pool, method):
    by_id = {item["candidate_id"]: item["content"] for item in (pool or {}).get("candidates", [])}
    return [by_id[ident] for ident in case["methods"][method]["selected_ids"]]


def compute(manifest, data, pools, selection, execution):
    by_case = {}
    for case_id, case in data["cases"].items():
        row = pools["cases"][case_id]
        trial_statuses = Counter(trial["status"] for trial in row["trials"])
        raw = sum(len(trial["raw_candidates"] or []) for trial in row["trials"])
        admitted = sum(len(trial["admitted_candidates"] or []) for trial in row["trials"])
        by_case[case_id] = {
            "issuer": case["issuer"], "positive": case["positive"], "as_of": case["context"]["as_of"],
            "source": case["context"]["evidence"][0]["source"], "raw": raw, "admitted": admitted,
            "eligible_pool": row["pool"] is not None, "trial_statuses": dict(trial_statuses),
            "mechanical_rejections": [
                {"candidate_id": item["candidate_id"], "rejection_reasons": item["rejection_reasons"]}
                for trial in row["trials"] for item in (trial["raw_candidates"] or []) if item["rejection_reasons"]
            ],
            "methods": {
                method: {**selection["cases"][case_id]["methods"][method], "display_sha256": [
                    display_hash(content) for content in selected_content(selection["cases"][case_id], row["pool"], method)
                ]}
                for method in experiment.METHODS
            },
        }
    selection_comparisons = {}
    for first, second in combinations(experiment.METHODS, 2):
        paired = [case for case in by_case.values()
                  if all(case["methods"][method]["status"] == "completed" for method in (first, second))]
        selection_comparisons[f"{first}/{second}"] = {
            "paired": len(paired),
            "same_content_set": sum(set(case["methods"][first]["display_sha256"]) ==
                                    set(case["methods"][second]["display_sha256"]) for case in paired),
        }
    return {"run": manifest["experiment_id"], "seal_id": manifest["seal_id"], "model": execution["model"],
            "cases": by_case, "comparisons": selection_comparisons}


def agreed_reviews(mapping, folder, kind, filename, fields, checks):
    vocabulary = {(case, code) for case, record in mapping.items() for code in record[kind]}
    left, right = (review.read_sheet(folder / f"{filename}-{reviewer}.csv", vocabulary, fields, checks)
                   for reviewer in ("a", "b"))
    for key in sorted(left.keys() & right.keys()):
        a, b = left[key], right[key]
        if a["reviewer_id"] != b["reviewer_id"] and all(a[field] == b[field] for field in checks):
            yield mapping[key[0]][kind][key[1]], a, b


def consensus_by_trial(packet_root, folder):
    mapping = experiment.read(packet_root / "e1-review-key.restricted.json")["cases"]
    consensus = {}
    for records, a, b in agreed_reviews(mapping, folder, *review.SHEETS[0]):
        valid = (all(a[field] == "1" for field in review.ASSESSMENT)
                 and a["unsupported_attribution"] == a["major_error"] == "0")
        family = " ".join(a["mechanism_family"].casefold().split())
        family = family if family == " ".join(b["mechanism_family"].casefold().split()) else None
        for record in records:
            consensus[record["candidate_id"]] = {
                "valid": valid, "principal": valid and a["target_path"] == "1",
                "unsupported_attribution": a["unsupported_attribution"] == "1",
                "major_error": a["major_error"] == "1", "family": family,
            }
    gaps = {record["trial_id"]: a["gap_correct"] == "1"
            for records, a, _ in agreed_reviews(mapping, folder, *review.SHEETS[1]) for record in records}
    return consensus, gaps


def known_presence(ids, consensus, field, *, missing=False):
    labels = [consensus.get(ident, {}).get(field) for ident in ids]
    if True in labels:
        return True
    return None if missing or None in labels else False


def quality(pools, cases, consensus, gaps):
    by_case = {}
    for case_id, row in pools["cases"].items():
        trials = row["trials"]
        stages = {}
        for name in ("raw", "admitted"):
            stage = [trial[f"{name}_candidates"] for trial in trials]
            ids = [item["candidate_id"] for candidates in stage for item in (candidates or [])]
            stages[f"{name}_oracle_hit"] = known_presence(ids, consensus, "principal", missing=None in stage)
        # All selectors inherit the same explanation from the preassigned first replicate.
        gap_trial = next(trial for trial in trials if trial["replicate"] == 1)
        gap_correct = gaps.get(gap_trial["trial_id"])
        methods = {}
        for method, result in cases[case_id]["methods"].items():
            ids = result["selected_ids"]
            complete = result["status"] == "completed"
            ratings = [consensus[ident] for ident in ids if ident in consensus]
            families = {item["family"] for item in ratings if item["valid"]}
            principal = known_presence(ids, consensus, "principal") if complete else False
            attribution = known_presence(ids, consensus, "unsupported_attribution") if complete else None
            major = known_presence(ids, consensus, "major_error") if complete else None
            negative_success = None
            if not cases[case_id]["positive"]:
                if not complete or gap_correct is False or attribution is True or major is True:
                    negative_success = False
                elif gap_correct is True and attribution is False and major is False:
                    negative_success = True
            methods[method] = {
                "supported_principal_hit_at_3": principal,
                "oracle_selection_loss": (None if principal is None else not principal)
                if complete and stages["admitted_oracle_hit"] is True else None,
                "unsupported_attribution": attribution,
                "major_error": major,
                "negative_task_success": negative_success,
                "valid_distinct_at_3": len(families) if complete and len(ratings) == len(ids) and None not in families else None,
                "valid_precision_at_3": sum(item["valid"] for item in ratings) / len(ids)
                if complete and ids and len(ratings) == len(ids) else None,
            }
        by_case[case_id] = stages | {"gap_replicate_1_correct": gap_correct, "methods": methods}
    return by_case


def fraction(values):
    if not values:
        return "—"
    pending = values.count(None)
    if pending == len(values):
        return f"{pending} 案待覆核"
    confirmed = f"{values.count(True)}/{len(values)}"
    return f"{confirmed}（{pending} 待覆核）" if pending else confirmed


def export_blind_zip(path, folder):
    cards = experiment.read(folder / "cards.json")
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name in ("README.md", "cards.md", "cards.json"):
            archive.write(folder / name, name)
        for kind, template, fields, _ in review.SHEETS:
            buffer = StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=fields)
            writer.writeheader()
            writer.writerows({"case": case, "code": code} for case, card in cards.items() for code in card[kind])
            for copy in ("a", "b"):
                archive.writestr(f"{template}-{copy}.csv", buffer.getvalue())


def report(root):
    manifest, data = experiment.load(root)
    pools = experiment.read_pools(root, manifest, data["cases"])
    selection = experiment.load_selection(root, manifest, data)
    execution = experiment.read(root / "e1-execution.json")
    summary = compute(manifest, data, pools, selection, execution)
    packet_root = root / "e1-full-review"
    inventory = review_inventory(pools)
    packet_root.mkdir(exist_ok=True)
    packet = review.export_packet(packet_root, "E1", inventory)
    folder = packet_root / "e1-blind-review"
    human, _ = review.human_review(folder)
    summary["human_review"] = human
    consensus, gaps = consensus_by_trial(packet_root, folder)
    summary["blind_quality"] = quality(pools, summary["cases"], consensus, gaps)
    journal.atomic(root / "e1-results.json", summary)
    export_blind_zip(root / "e1-blind-review.zip", folder)

    generation = execution["generation"]
    selected = execution["selection"]
    cases = summary["cases"]
    failure_reasons = Counter(row.get("failure_reason") for field in ("generation_ledger", "selection_ledger")
                              for row in execution[field])
    paired_three = sum(all(method["status"] == "completed" for method in case["methods"].values())
                       for case in cases.values())
    lines = [
        "# E1 固定候選池開發先導", "",
        f"這批有 {len(cases)} 個開發事件，{sum(case['positive'] for case in cases.values())} 正例、"
        f"{sum(not case['positive'] for case in cases.values())} 負例。模型為 `{execution['model']}`。"
        "資料截至各案指定的公告日末代理時點。來源以發行人公開揭露或官方申報材料為準，段落保留原文摘錄與摘要標示。", "",
        f"生成啟動 {generation['started']}/36 次，S1／S2 選擇啟動 {selected['started']}/24 次。"
        f"各案需有三份通過完整報告結構驗證的生成結果，建成共用池 {sum(case['eligible_pool'] for case in cases.values())}/{len(cases)}。", "",
        f"三組皆有結果的配對事件共 {paired_three} 案。CLI 限流 {failure_reasons['rate_limit']} 次，"
        f"模型容量不足 {failure_reasons['model_capacity']} 次。已啟動的試次照帳本計入。", "",
        f"全批記錄 {sum(case['raw'] for case in cases.values())} 條原始候選，"
        f"{sum(case['admitted'] for case in cases.values())} 條通過機械規則。"
        f"個別可追溯的規則拒絕共 {sum(len(case['mechanical_rejections']) for case in cases.values())} 條。", "",
        "S0、S1、S2 使用相同候選池。下面的差異統計比較選出的候選原文，品質指標待盲評校準。"
        f"人工候選 A／B 已完成 {human['candidates']['reviewer_a']}／{human['candidates']['reviewer_b']} 張。"
        f"完整盲評包含 {packet['candidates']} 張不同候選與 {packet['gaps']} 張缺件卡。"
        "零條選擇會記錄為已完成的選擇結果，負例的判讀仍需檢查內容和缺件。", "",
        "[盲評包 ZIP](e1-blind-review.zip) · [執行帳本](e1-execution.json) · [逐案結果](e1-results.json)", "",
        "## 呼叫與延遲", "",
        "| 階段 | 分派 | 啟動 | CLI 成功 | 實測 P50／P95 | 輸入詞元 | 快取輸入詞元 | 輸出詞元 |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |",
        f"| v12 生成 | 36 | {generation['started']} | {generation['statuses'].get('completed', 0)} | "
        f"{latency(execution['generation_ledger'])} | {generation['usage']['input_tokens']:,} | "
        f"{generation['usage']['cached_input_tokens']:,} | {generation['usage']['output_tokens']:,} |",
        f"| S1／S2 | 24 | {selected['started']} | {selected['statuses'].get('completed', 0)} | "
        f"{latency(execution['selection_ledger'])} | {selected['usage']['input_tokens']:,} | "
        f"{selected['usage']['cached_input_tokens']:,} | {selected['usage']['output_tokens']:,} |", "",
        "CLI 成功指取得可解析的回執。逐案紀錄另列逾時、未派發及資料內涵驗證結果。詞元為 CLI 提供的實際觀測。", "",
        "## 選入結果", "",
        "| 事件 | 試例 | 生成可用 | 原始／放行 | S0 | S1 | S2 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for case in cases.values():
        values = [str(len(result["selected_ids"])) if result["status"] == "completed" else "未完成"
                  for result in case["methods"].values()]
        lines.append(f"| [{case['issuer']}]({case['source']}) | {'正例' if case['positive'] else '負例'} | "
                     f"{case['trial_statuses'].get('completed', 0)}/3 | {case['raw']}／{case['admitted']} | "
                     f"{' | '.join(values)} |")
    lines.extend(("", "## 配對比較", ""))
    for name, row in summary["comparisons"].items():
        first, second = (METHOD_NAMES[key] for key in name.split("/"))
        lines.append(f"- {first} 與 {second} 在 {row['paired']} 個已完成配對事件中，有 {row['same_content_set']} 個事件選中相同內容集合。")
    positives = [key for key, row in cases.items() if row["positive"]]
    negatives = [key for key, row in cases.items() if not row["positive"]]
    labels = summary["blind_quality"]
    lines.extend(("", "## 盲評判定", "",
                  "兩位評審的判定一致時才計分，仍待覆核者另列。技術失敗留在整體正例與負例分母。"
                  "負例成功須有完整選擇結果、第一個生成試次的缺件說明正確，且選入原文無錯誤歸因或重大錯誤。"
                  "三種選擇方法共用該缺件說明。", "",
                  f"正例原稿含主要路徑 {fraction([labels[key]['raw_oracle_hit'] for key in positives])}。"
                  f"機械放行後含主要路徑 {fraction([labels[key]['admitted_oracle_hit'] for key in positives])}。", "",
                  "| 方法 | 命中主要路徑／正例 | 選擇遺漏／已確認可用正例 | 錯誤歸因／完成負例 | 任務成功／負例 | 重大錯誤／完成案 |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"))
    for method in experiment.METHODS:
        hits = [labels[key]["methods"][method]["supported_principal_hit_at_3"] for key in positives]
        losses = [labels[key]["methods"][method]["oracle_selection_loss"] for key in positives
                  if labels[key]["admitted_oracle_hit"] is True and cases[key]["methods"][method]["status"] == "completed"]
        risk = [labels[key]["methods"][method]["unsupported_attribution"] for key in negatives
                if cases[key]["methods"][method]["status"] == "completed"]
        negative_success = [labels[key]["methods"][method]["negative_task_success"] for key in negatives]
        errors = [labels[key]["methods"][method]["major_error"] for key in cases
                  if cases[key]["methods"][method]["status"] == "completed"]
        values = [fraction(result) for result in (hits, losses, risk, negative_success, errors)]
        lines.append(f"| {METHOD_NAMES[method]} | {' | '.join(values)} |")
    lines.extend(("", "| 方法 | 有效且不同的機制均數 | 選入候選的平均精確率 |",
                  "| --- | ---: | ---: |"))
    for method in experiment.METHODS:
        values = []
        for metric in ("valid_distinct_at_3", "valid_precision_at_3"):
            observed = [score for row in labels.values() if (score := row["methods"][method][metric]) is not None]
            values.append(f"{mean(observed):.2f}（{len(observed)} 案）" if observed else "—")
        lines.append(f"| {METHOD_NAMES[method]} | {' | '.join(values)} |")
    review.write_text(root / "e1-report.md", lines)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    root = parser.parse_args().out.resolve()
    with journal.exclusive(root):
        report(root)


if __name__ == "__main__":
    main()
