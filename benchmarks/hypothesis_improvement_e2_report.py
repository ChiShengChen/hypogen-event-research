"""Replay E2b drafts through the same v12 gates and export blinded evaluation cards."""

import argparse
from collections import Counter
from pathlib import Path
from statistics import mean

from pydantic import ValidationError

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as review_report
from benchmarks import hypothesis_improvement_e2 as e2
from benchmarks import hypothesis_improvement_e2_live as live
from benchmarks import hypothesis_improvement_review as review
from benchmarks.v9_equal import digest, journal
from research_app import adapters, research
from research_app.scenario_research import ScenarioHypotheses
from research_app.schema import Event


def project_response(arm, response):
    if arm == "G1":
        draft = e2.StructuredHypotheses.model_validate(response)
        response = draft.model_dump(mode="json", exclude={"business_linkages": {"__all__": {"financial_bridge"}}})
    return ScenarioHypotheses.model_validate(response), response


def bridge_findings(candidate, context):
    bridge = candidate["content"]["financial_bridge"]
    known = {row["id"] for row in context["evidence"] if row["kind"] == "disclosure" and not row["synthetic"]}
    cited = {ident for row in bridge["disclosed_premises"] for ident in row["evidence_ids"]}
    target = research.company_key(context["target"])
    matches = research.company_key(bridge["financial_endpoint"]["entity"]) == target
    primary = bridge["relation_to_goal"] == "primary_target"
    return {
        "candidate_id": candidate["candidate_id"], "self_reported_primary": primary,
        "wrong_research_target": research.company_key(bridge["research_target"]) != target,
        "financial_entity_relation_inconsistent": primary != matches,
        "ineligible_or_missing_premise_evidence": sorted(cited - known),
    }


def inspect(case, arm, trial, receipt):
    trial_id = f"{trial['case']}-{arm}"
    result = {key: trial.get(key) for key in ("status", "reason", "elapsed_seconds", "usage")}
    result.update(trial_id=trial_id, raw_candidates=None, admitted_candidates=None, gap=None, bridges=[])
    if trial["status"] != "completed":
        return result
    response = receipt["response"]
    raw = response.get("business_linkages") if isinstance(response, dict) else None
    if isinstance(raw, list):
        result["raw_candidates"] = [{
            "candidate_id": f"{trial_id}-h{index}", "ordinal": index, "content": content,
            "content_sha256": digest(content), "admitted": False, "rejection_reasons": None,
        } for index, content in enumerate(raw, 1)]
    try:
        draft, baseline_response = project_response(arm, response)
    except ValidationError as exc:
        return result | {"status": "parse_error", "reason": str(exc)}
    context = case["context"]
    raw_entries, admitted, canonical, gap = e1.candidate_entries(draft, raw, context, trial_id)
    result.update(raw_candidates=raw_entries, admitted_candidates=admitted, gap=gap)
    if arm == "G1":
        result["bridges"] = [bridge_findings(entry, context) for entry in raw_entries]
    try:
        replayed = research.build_report(Event.model_validate(case["event"]), e1.ReplayV12(baseline_response))
    except (adapters.AdapterError, ValidationError) as exc:
        return result | {"status": "validation_reject", "reason": str(exc)}
    if replayed["business_linkages"] != canonical or replayed["business_linkage_gap"] != gap:
        raise ValueError(f"{trial_id} 的放行結果與正式報告驗證不符")
    return result


def quality(trial, consensus, gaps):
    complete = trial["status"] == "completed"
    raw = [row["candidate_id"] for row in trial["raw_candidates"] or []]
    kept = [row["candidate_id"] for row in trial["admitted_candidates"] or []]
    metrics = {"principal_hit_at_3": False, "wrong_attribution": None, "major_error": None, "negative_success": False,
               "valid_distinct_at_3": None, "valid_precision_at_3": None}
    if complete:
        metrics.update(principal_hit_at_3=review_report.known_presence(kept, consensus, "principal"),
                       wrong_attribution=review_report.known_presence(kept, consensus, "unsupported_attribution"),
                       major_error=review_report.known_presence(kept, consensus, "major_error"))
        checks = (gaps.get(trial["trial_id"]), *[None if metrics[key] is None else not metrics[key]
                                               for key in ("wrong_attribution", "major_error")])
        metrics["negative_success"] = False if False in checks else (None if None in checks else True)
        if all(ident in consensus for ident in kept):
            usable = [consensus[ident] for ident in kept if consensus[ident]["valid"]]
            families = {item["family"] for item in usable}
            metrics["valid_distinct_at_3"] = None if None in families else len(families)
            metrics["valid_precision_at_3"] = len(usable) / len(kept) if kept else None
    metrics["raw_oracle_hit"] = review_report.known_presence(raw, consensus, "principal",
                                                            missing=trial["raw_candidates"] is None)
    return metrics


def generate(root, source):
    sealed, jobs = live.load_requests(root)
    source_manifest, data = e1.load(source)
    execution = e1.read(root / "execution.json")
    policy = e1.read(root / "execution-policy.json")
    if (sealed["source_manifest_sha256"] != digest(source_manifest) or execution["manifest_sha256"] != digest(sealed)
            or execution["policy_sha256"] != digest(policy)):
        raise ValueError("E2b 帳本與原始封存不符")
    trials = {(row["case"], row["call"]): row for row in execution["trials"]}
    if set(trials) != {(case, arm) for case, arm, _, _ in jobs} or len(trials) != len(execution["trials"]):
        raise ValueError("E2b 執行帳本缺少分派紀錄")
    cases = {}
    for case_id, arm, _, binding in jobs:
        case = data["cases"][case_id]
        row = cases.setdefault(case_id, {"issuer": case["issuer"], "positive": case["positive"],
                                        "context": case["context"], "trials": {}, "quality": {}})
        trial = trials[case_id, arm]
        receipt = None
        if trial["status"] != "queued":
            receipt = e1.read(root / "generation" / "exports" / f"{case_id}-{arm}.json")
            if any(receipt[key] != value for key, value in binding.items()) or receipt["status"] != trial["status"]:
                raise ValueError(f"{case_id} {arm} 的生成收據與分派不符")
        row["trials"][arm] = inspect(case, arm, trial, receipt)

    cover, packet = None, None
    consensus, gaps = {}, {}
    if all(row["status"] != "queued" for row in trials.values()):
        inventory = review_report.review_inventory({"cases": {
            ident: {"context": row["context"], "trials": list(row["trials"].values())} for ident, row in cases.items()
        }})
        packet_root = root / "review-package"
        packet_root.mkdir(exist_ok=True)
        packet = review.export_packet(packet_root, "E2b", inventory)
        folder = Path(packet["packet"])
        cover, _ = review.human_review(folder)
        consensus, gaps = review_report.consensus_by_trial(packet_root, folder)
        review_report.export_blind_zip(root / "e2b-blind-review.zip", folder)
    for case in cases.values():
        case["quality"] = {arm: quality(trial, consensus, gaps) for arm, trial in case["trials"].items()}
    manifest = {"source_manifest_sha256": digest(source_manifest), "e2b_manifest_sha256": digest(sealed),
                "execution_sha256": digest(execution), "human_review": cover, "cases": cases}
    journal.atomic(root / "e2b-results.json", manifest)
    write_report(root, sealed, cases, cover, packet)
    return manifest


def write_report(root, sealed, cases, cover, packet):
    matched = sum(all(trial["status"] == "completed" for trial in case["trials"].values()) for case in cases.values())
    lines = [
        "# E2b 財務終點生成契約開發先導", "",
        f"{len(cases)} 個開發案，模型 `{sealed['model']}`，兩組各一次生成。共 {matched} 案有兩份可用原稿。"
        "G0 使用 v12。G1 新增財務終點與前提的結構欄位。候選放行沿用同一套 v12 規則。", "",
        "[執行帳本](execution.json) · [逐輪候選與檢查](e2b-results.json)", "",
        "盲評卡使用兩組共通的候選欄位。G1 自報的財務終點和主要路徑標記保存在逐輪紀錄，供診斷。", "",
    ]
    if packet:
        lines.extend((f"候選 A／B 已判 {cover['candidates']['reviewer_a']}／{cover['candidates']['reviewer_b']} 張。"
                      f"盲評包包含 {packet['candidates']} 張候選與 {packet['gaps']} 張缺件卡。"
                      "方法品質須依覆核判定。", "", "[盲評包 ZIP](e2b-blind-review.zip)", ""))
    lines.extend(("| 案例 | G0 驗證 | G0 原始／放行 | G1 驗證 | G1 原始／放行 | G1 自報主要路徑 |",
                  "| --- | --- | ---: | --- | ---: | ---: |"))
    for case in cases.values():
        values = [case["issuer"]]
        for arm in live.ARMS:
            trial = case["trials"][arm]
            values.extend((trial["status"], "／".join(str(len(trial[key])) if trial[key] is not None else "—"
                                                     for key in ("raw_candidates", "admitted_candidates"))))
        values.append(str(sum(item["self_reported_primary"] for item in case["trials"]["G1"]["bridges"])))
        lines.append("| " + " | ".join(values) + " |")
    lines.extend(("", "| 方法 | 正例命中 | 負例任務成功 | 輸入詞元 | 輸出詞元 | 實測 P50／P95 |",
                  "| --- | ---: | ---: | ---: | ---: | ---: |"))
    for arm in live.ARMS:
        trials = [case["trials"][arm] for case in cases.values()]
        usage = Counter()
        for trial in trials:
            usage.update(trial["usage"] or {})
        hits = [case["quality"][arm]["principal_hit_at_3"] for case in cases.values() if case["positive"]]
        negative = [case["quality"][arm]["negative_success"] for case in cases.values() if not case["positive"]]
        lines.append(f"| {arm} | {review_report.fraction(hits)} | {review_report.fraction(negative)} | "
                     f"{usage['input_tokens']:,} | {usage['output_tokens']:,} | {review_report.latency(trials)} |")
    lines.extend(("", "| 方法 | 錯誤歸因／完成負例 | 重大錯誤／完成案 | 不同有效機制均數 | 有效候選精確率 |",
                  "| --- | ---: | ---: | ---: | ---: |"))
    for arm in live.ARMS:
        completed = [case for case in cases.values() if case["trials"][arm]["status"] == "completed"]
        fields = [review_report.fraction([case["quality"][arm]["wrong_attribution"] for case in completed
                                          if not case["positive"]]),
                  review_report.fraction([case["quality"][arm]["major_error"] for case in completed])]
        for name in ("valid_distinct_at_3", "valid_precision_at_3"):
            values = [value for case in completed if (value := case["quality"][arm][name]) is not None]
            fields.append(f"{mean(values):.2f}（{len(values)} 案）" if values else "—")
        lines.append(f"| {arm} | {' | '.join(fields)} |")
    review.write_text(root / "e2b-report.md", lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=e2.OUT)
    parser.add_argument("--e1-root", type=Path, default=e2.DEFAULT_SOURCE)
    args = parser.parse_args()
    with journal.exclusive(args.out):
        generate(args.out, args.e1_root)


if __name__ == "__main__":
    main()
