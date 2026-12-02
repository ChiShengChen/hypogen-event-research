"""Compare selector value and single-span withdrawal on sealed E8 drafts."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import mean

from pydantic import ValidationError

from . import run as trial

from benchmarks import hypothesis_improvement_e7 as e7
from benchmarks import hypothesis_improvement_e8_report as e8_report
from benchmarks import hypothesis_improvement_e5_report as paired

e1, journal, digest, OUT = trial.e1, trial.journal, trial.digest, trial.OUT
POLICY_NAMES = {
    "fixed": "固定順位", "overlap": "E7 重疊", "quality": "P1 品質", "diverse": "P1 機制去重",
}
P1 = {"quality": "quality_top3", "diverse": "diverse_quality"}
BASELINES = {("hypogen", "fixed"): "expanded_order", ("hypogen", "overlap"): "expanded_overlap",
             ("astra", "fixed"): "astra_order"}
COMPARISONS = (
    ("hypogen/overlap", "hypogen/fixed"), ("hypogen/quality", "hypogen/fixed"),
    ("hypogen/diverse", "hypogen/fixed"), ("hypogen/diverse", "hypogen/quality"),
    ("hypogen/fixed", "astra/fixed"), ("hypogen/overlap", "astra/overlap"),
    ("hypogen/quality", "astra/quality"), ("hypogen/diverse", "astra/diverse"),
)


def collect(batches, cards):
    phases = {phase: {} for phase in trial.PHASES}
    missing, malformed = [], {}
    for key, batch in batches.items():
        path = journal.receipt(OUT / "attempts", key, "review")
        recovered = journal.receipt(OUT / "attempts", key, "repair")
        if not path.is_file():
            missing.append(key)
            continue
        receipt = e1.read(recovered if recovered.is_file() else path)
        if receipt["request_sha256"] != batch["request_sha256"]:
            raise ValueError(f"{key} receipt submitted a different request")
        if receipt["status"] != "completed":
            malformed[key] = {"status": receipt["status"], "reason": receipt.get("reason", ""),
                              "error": receipt.get("error", "")}
            continue
        phase = batch["phase"]
        try:
            phases[phase].update(trial.labels(batch, phase, receipt["response"], cards))
        except (ValueError, ValidationError) as exc:
            malformed[key] = {"status": "invalid_assessment", "error": str(exc)}
    return phases, missing, malformed


def rank(policy, pool, labels=None):
    if policy == "fixed":
        return [row["id"] for row in pool[:e7.MAX_SELECTED]]
    if policy == "overlap":
        return e7.select_overlap(pool)
    selected = trial.p1.select_candidates(pool, {row["id"]: labels[row["id"]] for row in pool},
                                         P1[policy], card_penalty=0.05)
    return selected["selected_ids"]


def select_cases(source, cards, labels):
    methods = tuple(POLICY_NAMES if labels is not None else ("fixed", "overlap"))
    cases = {}
    for ident, row in source["cases"].items():
        alias = row["alias"]
        visible, _ = e7.citation_scope(cards[alias]["task"])
        arms = {}
        for origin, pool in row["eligible"].items():
            legacy = row["methods"][BASELINES[origin, "fixed"]]
            notes = legacy["note_ids"]
            source_labels = {item["id"]: labels[alias, item["id"]] for item in pool} if labels is not None else None
            indexed = {item["id"]: item for item in pool}
            for policy in methods:
                chosen = rank(policy, pool, source_labels)
                if old := BASELINES.get((origin, policy)):
                    assert chosen == row["methods"][old]["selected_ids"], (ident, origin, policy)
                remaining = {source_id: rank(policy, [item for item in pool if source_id not in item["citations"]], source_labels)
                             for source_id in visible}
                losses = e7.withdrawal_losses([indexed[code] for code in chosen], visible)
                arms[f"{origin}/{policy}"] = {"selected_ids": chosen, "note_ids": notes,
                                            "withdrawal": losses, "reranked": remaining}
        cases[ident] = {"alias": alias, "issuer": row["issuer"], "methods": arms, "eligible": row["eligible"]}
    return cases


def jaccard(before, after):
    return len(set(before) & set(after)) / len(set(before) | set(after))


def structural(cases):
    keys = next(iter(cases.values()))["methods"].keys()
    output = {}
    for key in keys:
        per_case = [row["methods"][key] for row in cases.values()]
        affected = [(row["selected_ids"], now) for row in per_case if row["selected_ids"] for now in row["reranked"].values()]
        output[key] = {
            "selected_cards": sum(len(row["selected_ids"]) for row in per_case),
            "nonempty_cases": sum(bool(row["selected_ids"]) for row in per_case),
            "shared_span_cases": sum(row["withdrawal"]["worst_paragraph"] > 1 for row in per_case),
            "withdrawal_trials_among_baseline_nonempty": len(affected),
            "nonempty_after_withdrawal": sum(bool(now) for _, now in affected),
            "exact_set_after_withdrawal": sum(set(before) == set(now) for before, now in affected),
            "mean_jaccard": mean(jaccard(before, now) for before, now in affected) if affected else None,
        }
    return output


def outcomes(cases, cards, assessments):
    marks = e7.score(cases, cards, assessments)
    metrics = {}
    for key in next(iter(cases.values()))["methods"]:
        positive = [(ident, row["methods"][key]) for ident, row in marks.items() if row["positive"]]
        negative = [row["methods"][key] for row in marks.values() if not row["positive"]]
        all_events = [row["methods"][key] for row in marks.values()]
        eligible_oracle = sum(
            row["eligible_principal"][key.split("/")[0]] for row in marks.values() if row["positive"]
        )
        stress_trials, kept, awarded = 0, 0, 0
        for ident, base in positive:
            event = cases[ident]
            alias = event["alias"]
            for ids in event["methods"][key]["reranked"].values():
                win = any(e7.usable(assessments[alias, code]) and assessments[alias, code]["target_path"] for code in ids)
                stress_trials += 1
                kept += bool(win and base["principal"])
                awarded += bool(win)
        metrics[key] = {
            "principal_hits": sum(row["principal"] for _, row in positive), "positive_cases": len(positive),
            "negative_success": sum(row["negative"] for row in negative), "negative_cases": len(negative),
            "negative_unsupported_attribution": sum(row["unsupported_attribution"] for row in negative),
            "major_error_cases": sum(row["major"] for row in all_events),
            "usable_cards": sum(row["usable"] for row in all_events),
            "selected_cards": sum(row["selected_count"] for row in all_events),
            "eligible_oracle_positive": eligible_oracle,
            "withdrawal_positive_hits": awarded, "withdrawal_positive_trials": stress_trials,
            "withdrawal_original_hits_retained": kept,
        }
    comparison = {}
    for left, right in COMPARISONS:
        summary = {}
        for label, positive in (("principal", True), ("negative", False)):
            group = [row for row in marks.values() if row["positive"] == positive]
            stats = paired.compare(group, (left, right), label)
            summary[label] = stats | {"mcnemar_exact_two_sided": e8_report.exact_mcnemar(stats)}
        comparison[f"{left} over {right}"] = summary
    return {"metrics": metrics, "comparisons": comparison, "cases": marks}


def pretty(method):
    arm, policy = method.split("/")
    return ("Hypogen" if arm == "hypogen" else "純 Astra 首稿") + " " + POLICY_NAMES[policy]


def ratio(top, bottom):
    return f"{top}/{bottom}" if bottom else "—"


def span_table(metrics):
    lines = ["| 方法 | 交付條數 | 有交付案 | 單段影響多條案 | 撤段後仍有交付 | 撤段後集合相似 |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for method, row in metrics.items():
        rate = ratio(row["nonempty_after_withdrawal"], row["withdrawal_trials_among_baseline_nonempty"])
        similarity = f"{row['mean_jaccard']:.2f}" if row["mean_jaccard"] is not None else "—"
        lines.append(f"| {pretty(method)} | {row['selected_cards']} | {row['nonempty_cases']}/24 | "
                     f"{row['shared_span_cases']}/24 | {rate} | {similarity} |")
    return lines


def render(structure, grades=None, agreement=None, execution=None):
    lines = ["# E8 交付穩定性及價值比較", "",
             "沿用 E8 的 24 個歷史事件和 48 份原始生成收據。四種規則皆使用各組同一份首稿，最多三條。"
             "測試段落遮蔽、主要財務路徑命中、負例處理與重大錯誤。P1 先由 Astra 產生六軸標籤，"
             "兩輪 Sol 在獨立匿名會話評分交付品質。", "",
             "## 單段遮蔽", "",
             "每案三段各撤一次。撤掉原候選的一項聲明引文時，先移出該候選，再重排；候選文字、缺件說明和"
             "剩餘候選的模型評分固定。仍有交付與 Jaccard 只計原本有選入候選的情境。"
             "每案各段摘自一份原始文件，分母代表模擬段落缺失。", ""]
    lines.extend(span_table(structure))
    if grades is None:
        lines.extend(("", "完整比較包含 P1 品質與機制去重。"))
    else:
        lines.extend(("", "## 兩輪匿名模型覆核", "",
                      "每格依序為 A、B。兩輪沿用同一批已分派案例，各輪分開計分。正例撤段命中含重排補入的候選。", "",
                      "| 方法 | 正例命中 /16 | 負例成功 /8 | 負例錯誤歸因 | 重大錯誤案 | 可用候選 | 撤段後正例命中 /48 |",
                      "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"))
        a, b = (grades[phase]["metrics"] for phase in ("judge-a", "judge-b"))
        for method in a:
            duo = a[method], b[method]
            values = [" · ".join(str(row[field]) for row in duo) for field in
                      ("principal_hits", "negative_success", "negative_unsupported_attribution",
                       "major_error_cases", "usable_cards", "withdrawal_positive_hits")]
            lines.append("| " + " | ".join((pretty(method), *values)) + " |")
        lines.extend(("", f"兩輪在全部 {agreement['cards']} 張匿名卡上，"
                      f"主路徑且可用的判定一致 {agreement['usable_principal']} 張，"
                      f"缺件判定一致 {agreement['gap_correct']} 張。", "",
                      f"本批 P1 選擇評分用 {execution['select']['started']} 筆批次呼叫，同時覆蓋兩組首稿。"
                      "固定順位和 E7 重疊在選擇階段用零次模型呼叫。", "",
                      "來源遮蔽是固定文字的敏感度量測。兩輪均為模型評審，E8 人工盲評尚待回收。", "",
                      "[逐案選擇與重排](selections.json) · [配對結果與理由](results.json) · [CLI 用量](execution.json)"))
    target = OUT / ("report.md" if grades is not None else "mechanical-report.md")
    e7.review.write_text(target, lines)
    return target


def main():
    global OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--e8-dir", type=Path, required=True, help="E8 研究封存及匿名卡目錄")
    parser.add_argument("--out", type=Path, required=True, help="含穩定性實驗收據的目錄")
    parser.add_argument("--mechanical", action="store_true", help="replay methods that require no model assessment")
    args = parser.parse_args()
    trial.DOCS = args.e8_dir.resolve()
    trial.OUT = OUT = args.out.resolve()
    manifest, batches, baseline, cards = trial.sealed()
    if args.mechanical:
        structure = structural(select_cases(baseline, cards, None))
        journal.atomic(OUT / "mechanical.json", structure)
        print(render(structure))
        return
    marks, missing, malformed = collect(batches, cards)
    counts = {phase: len(values) for phase, values in marks.items()}
    journal.atomic(OUT / "review-status.json", {"accepted": counts, "missing": missing, "malformed": malformed})
    if missing or malformed:
        print(f"Accepted {counts}. Pending {missing}; invalid {malformed}.")
        raise SystemExit(1)
    selected = select_cases(baseline, cards, marks["select"])
    structure = structural(selected)
    grades = {phase: outcomes(selected, cards, marks[phase]) for phase in ("judge-a", "judge-b")}
    labels_a, labels_b = marks["judge-a"], marks["judge-b"]
    assert labels_a.keys() == labels_b.keys()
    agreement = {"cards": len(labels_a),
                 "usable_principal": sum((e7.usable(row) and row["target_path"]) ==
                                         (e7.usable(labels_b[key]) and labels_b[key]["target_path"])
                                         for key, row in labels_a.items()),
                 "gap_correct": sum(row["gap_correct"] == labels_b[key]["gap_correct"] for key, row in labels_a.items())}
    journal.atomic(OUT / "selections.json", selected)
    journal.atomic(OUT / "results.json", {
        "manifest_sha256": digest(manifest), "model_only": True,
        "structural": structure, "grades": grades, "agreement": agreement,
        "cards": {phase: list(rows.values()) for phase, rows in marks.items()},
    })
    execution = e1.read(OUT / "execution.json")
    public = {
        "scope": "historical_point_in_time_selector_pilot_model_only",
        "manifest_sha256": digest(manifest), "e8_selection_sha256": manifest["baseline_sha256"],
        "assigned_cases": len(selected), "review_candidate_counts": counts,
        "execution": execution, "structural": structure, "agreement": agreement,
        "judges": {phase: {key: data[key] for key in ("metrics", "comparisons")}
                   for phase, data in grades.items()},
    }
    journal.atomic(OUT / "stability-summary-public.json", public)
    print(render(structure, grades, agreement, execution))


if __name__ == "__main__":
    main()
