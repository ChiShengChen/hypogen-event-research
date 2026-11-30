"""Compare formula-based selectors on a frozen E1 candidate pool."""

import argparse
from itertools import combinations
from math import acos, cos, sqrt
from pathlib import Path
from statistics import mean

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as report
from benchmarks import hypothesis_improvement_e4_grades as grades
from benchmarks import hypothesis_improvement_review as review
from benchmarks.hypothesis_improvement_selection import MAX_SELECTED, select_round_robin
from benchmarks.v9_equal import digest, journal
from research_app.research import company_key


DEFAULT_ROOT = Path("output/hypothesis-improvement-e1-live")
OUT = Path("output/hypothesis-improvement-e4")
PILOT = Path(__file__).resolve().parents[1] / "docs/experiments/hypothesis-improvement/e1-pilot"
LAMBDA = 0.35
METHODS = {
    "s0": "S0 固定順位", "overlap": "集合效用＋引文／條件重疊", "gram": "集合效用＋Gram 成對反應",
    "spectral": "集合效用＋Gram 譜半徑",
}


def ranked_candidates(pool):
    # Keep the same exact-duplicate key and draft order as S0, for all subset selectors.
    baseline = select_round_robin(pool)
    ordered = sorted(pool["candidates"], key=lambda item: (
        item["ordinal"] or item["admitted_position"], item["trial_position"],
    ))
    distinct = {}
    for item in ordered:
        identity = tuple(company_key(item["content"][name]) for name in
                         ("origin_business", "affected_company", "affected_business", "metric"))
        distinct.setdefault(identity, item)
    rows = list(distinct.values())
    if baseline != [item["candidate_id"] for item in rows[:MAX_SELECTED]]:
        raise ValueError("E4 去重與原 S0 順位不一致")
    return rows, baseline


def jaccard(left, right):
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def bigrams(text):
    text = company_key(text)
    return {text[index:index + 2] for index in range(len(text) - 1)}


def features(candidates, evidence):
    ids = sorted({item["id"] for item in evidence if item["kind"] == "disclosure" and not item["synthetic"]})
    visible = set(ids)
    refs = [(set(item["content"]["origin_evidence_ids"]), set(item["content"]["affected_evidence_ids"]))
            for item in candidates]
    if any(not origin or not endpoint or (origin | endpoint) - visible for origin, endpoint in refs):
        raise ValueError("擾動前的兩端引文須為封存內的可見揭露")

    # q_i(D) is the smaller of the two endpoint citation coverage fractions.
    response = [[min(1 - (removed in origin) / len(origin), 1 - (removed in endpoint) / len(endpoint)) - 1
                 for origin, endpoint in refs] for removed in ids]
    indices = range(len(candidates))
    gram = [[sum(row[i] * row[j] for row in response) / len(ids) for j in indices] for i in indices]
    correlation = [[gram[i][j] / sqrt(gram[i][i] * gram[j][j]) if gram[i][i] and gram[j][j] else 0.0
                    for j in indices] for i in indices]
    cited = [origin | endpoint for origin, endpoint in refs]
    conditions = [bigrams(item["content"]["condition"]) for item in candidates]
    overlap = [[max(jaccard(cited[i], cited[j]), jaccard(conditions[i], conditions[j]))
                for j in indices] for i in indices]
    return {"removed_evidence_ids": ids, "response": response, "gram": gram, "correlation": correlation,
            "overlap": overlap}


def psd_radius(matrix):
    """Largest eigenvalue of a positive semidefinite matrix with at most three rows."""
    size = len(matrix)
    if size < 2:
        return matrix[0][0] if size else 0.0
    if size == 2:
        (a, b), (_, d) = matrix
        return (a + d + sqrt((a - d) ** 2 + 4 * b * b)) / 2
    if size != 3:
        raise ValueError("譜半徑僅用於至多三條候選的子矩陣")
    center = sum(matrix[i][i] for i in range(3)) / 3
    shifted = [[value - center if i == j else value for j, value in enumerate(row)] for i, row in enumerate(matrix)]
    scale = sqrt(sum(value * value for row in shifted for value in row) / 6)
    if not scale:
        return center
    (a, b, c), (_, d, e), (_, _, f) = [[value / scale for value in row] for row in shifted]
    determinant = a * d * f + 2 * b * c * e - a * e * e - d * c * c - f * b * b
    angle = acos(max(-1.0, min(1.0, determinant / 2))) / 3
    return center + 2 * scale * cos(angle)


def rank_pool(pool, evidence):
    rows, baseline = ranked_candidates(pool)
    ids = [item["candidate_id"] for item in rows]
    signals = features(rows, evidence)
    correlation, overlap = signals["correlation"], signals["overlap"]
    optima = {}
    for size in range(min(MAX_SELECTED, len(ids)) + 1):
        for subset in combinations(range(len(ids)), size):
            gain = sum(1 / (index + 1) for index in subset)
            pairs = list(combinations(subset, 2))
            cheap = sum(overlap[i][j] for i, j in pairs)
            gram = sum(max(0.0, correlation[i][j]) for i, j in pairs)
            radius = psd_radius([[correlation[i][j] for j in subset] for i in subset])
            spectral = size / 2 * max(0.0, radius - 1)
            for method, redundancy in (("overlap", cheap), ("gram", (cheap + gram) / 2),
                                       ("spectral", (cheap + spectral) / 2)):
                utility = gain - LAMBDA * redundancy
                ordering = (round(utility, 12), size, tuple(-index for index in subset))
                if method not in optima or ordering > optima[method][0]:
                    optima[method] = ordering, {"selected_ids": [ids[index] for index in subset],
                                                "gain": gain, "redundancy": redundancy, "utility": utility,
                                                "response_radius": radius}
    methods = {"s0": {"selected_ids": baseline}} | {method: result for method, (_, result) in optima.items()}
    return {"candidate_order": ids, **signals,
            "methods": {key: value | {"status": "completed"} for key, value in methods.items()}}


def replay(source, out, cards_zip, review_zip):
    if source.resolve() == out.resolve():
        raise ValueError("E4 請使用新的輸出目錄")
    manifest, data = e1.load(source)
    if manifest["dataset"] != "external_dev":
        raise ValueError("E4 使用 E1 外部開發集的封存模型原稿")
    pools = e1.read_pools(source, manifest, data["cases"])
    config = {"scope": "frozen_e1_development", "source_manifest_sha256": digest(manifest),
              "pools_sha256": digest(pools), "lambda": LAMBDA, "utility_prior": "inverse S0 rank",
              "perturbations": "one visible evidence span removed at a time", "max_selected": MAX_SELECTED,
              "implementation_sha256": e1.file_hash(Path(__file__)), "model_calls_started": 0}
    chosen = {}
    for ident, case in data["cases"].items():
        frozen = pools["cases"][ident]
        row = {"issuer": case["issuer"], "positive": case["positive"]}
        if frozen["pool"] is None:
            chosen[ident] = row | {"methods": {key: {"status": "incomplete_pool", "selected_ids": []} for key in METHODS}}
        else:
            chosen[ident] = row | rank_pool(frozen["pool"], frozen["context"]["evidence"])
    # Only the evaluator opens labels. Freeze the selector's inputs and output before grading.
    journal.atomic(out / "selection.json", config | {"cases": chosen})
    consensus, gaps, review_info = grades.load(manifest, pools, cards_zip, review_zip)
    metrics = report.quality(pools, chosen, consensus, gaps)
    summary = summarize(chosen, metrics)
    journal.atomic(out / "e4-results.json", config | {"review": review_info, "summary": summary, "quality": metrics})
    render(out, chosen, summary)
    return summary


def summarize(cases, metrics):
    positive = [key for key, case in cases.items() if case["positive"]]
    negative = [key for key, case in cases.items() if not case["positive"]]
    results = {}
    for method in METHODS:
        completed = [key for key, case in cases.items() if case["methods"][method]["status"] == "completed"]
        rated = [metrics[key]["methods"][method] for key in completed]
        hit = [metrics[key]["methods"][method]["supported_principal_hit_at_3"] for key in positive]
        success = [metrics[key]["methods"][method]["negative_task_success"] for key in negative]
        values = {}
        for field in ("valid_distinct_at_3", "valid_precision_at_3"):
            observed = [row[field] for row in rated if row[field] is not None]
            values[field] = {"mean": mean(observed) if observed else None, "cases": len(observed)}
        results[method] = {
            "completed": len(completed), "selected": sum(len(cases[key]["methods"][method]["selected_ids"]) for key in completed),
            "changed_from_s0": [key for key in completed if cases[key]["methods"][method]["selected_ids"]
                                != cases[key]["methods"]["s0"]["selected_ids"]],
            "different_from_overlap": [key for key in completed if cases[key]["methods"][method]["selected_ids"]
                                       != cases[key]["methods"]["overlap"]["selected_ids"]],
            "positive_hit": {"yes": hit.count(True), "pending": hit.count(None), "total": len(positive)},
            "negative_success": {"yes": success.count(True), "pending": success.count(None), "total": len(negative)},
            **values,
        }
    return results


def render(out, cases, summary):
    def proportion(row):
        pending = f"（{row['pending']} 待判）" if row["pending"] else ""
        return f"{row['yes']}/{row['total']}{pending}"

    def average(row):
        return f"{row['mean']:.2f}（{row['cases']} 案）" if row["cases"] else "—"

    lines = ["# E4 圍棋公式排序重播", "",
             f"沿用 {len(cases)} 個 E1 開發事件及封存候選。先執行集合選擇，再讀取既有子代理盲評和分歧裁定。"
             "新增模型呼叫為零。權重使用原稿順位，標註僅進入評分。", "",
             "[候選、反應矩陣與選擇紀錄](selection.json) · [逐案評測](e4-results.json)", "",
             "| 方法 | 完成 | 選入條數 | 不同於 S0 | 不同於重疊基線 | 正例命中 | 負例成功 | 不同有效機制均數 | 精確率均數 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for method, label in METHODS.items():
        row = summary[method]
        fields = [label, str(row["completed"]), str(row["selected"]), str(len(row["changed_from_s0"])),
                  str(len(row["different_from_overlap"])), proportion(row["positive_hit"]),
                  proportion(row["negative_success"]), average(row["valid_distinct_at_3"]), average(row["valid_precision_at_3"])]
        lines.append("| " + " | ".join(fields) + " |")
    lines.extend(("", "## 逐案選擇", "", "| 案例 | S0 | 重疊 | Gram | 譜半徑 |", "| --- | --- | --- | --- | --- |"))
    for case in cases.values():
        picks = ["、".join(case["methods"][key]["selected_ids"]) or "0 條"
                 if case["methods"][key]["status"] == "completed" else "候選池不完整" for key in METHODS]
        lines.append("| " + " | ".join([case["issuer"], *picks]) + " |")
    lines.extend(("", "平均值只列有可評分的案例。零條候選的精確率為 NA。"
                  "這批用同一批開發資料檢查候選組合。擾動量測的是引文覆蓋反應。"))
    review.write_text(out / "e4-report.md", lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--e1-root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--cards", type=Path, default=PILOT / "e1-blind-review.zip")
    parser.add_argument("--review", type=Path, default=PILOT / "e1-model-adjudication.zip")
    args = parser.parse_args()
    with journal.exclusive(args.out):
        replay(args.e1_root, args.out, args.cards, args.review)
    print(f"E4 已完成封存候選排序，新增模型呼叫 0 次。輸出 {args.out / 'e4-report.md'}")


if __name__ == "__main__":
    main()
