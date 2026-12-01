"""Compare the frozen V12 pipeline against a direct Astra prompt under a matched call budget."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from pydantic import ValidationError

from benchmarks import earnings_execution as journal
from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as grading
from benchmarks import hypothesis_improvement_e5 as e5
from benchmarks import hypothesis_improvement_e5_model_review as model_review
from benchmarks import hypothesis_improvement_e5_report as analyst
from benchmarks import hypothesis_improvement_live as runner
from benchmarks import hypothesis_improvement_review as review
from benchmarks import linkage_depth
from benchmarks.hypothesis_improvement_selection import build_pool, select_round_robin
from benchmarks.v9_equal import digest, make_request
from research_app.business_linkage import LinkedHypotheses


OUT = Path("output/hypothesis-improvement-e6")
DIRECT = linkage_depth.DIRECT + (
    " 依照輸入中的研究目標，交付最值得研究的至多三條財務傳導及具體可公開查證的觀察。"
    " 事實以點時證據為準，保留推論所需的條件。證據不足時可以交付零項並說明缺件。"
)
LABELS = {"hypogen": "Hypogen V12＋驗證＋重疊", "astra": "純 Astra 三次＋固定順位",
          "astra_once": "純 Astra 單次"}
REPLICATES = 3
JUDGE_BATCH_SIZE = 2


def direct_request(original, visible):
    context = json.loads(original["prompt"].rsplit("\n\n", 1)[-1])
    if any(context[key] != value for key, value in visible.items()):
        raise ValueError("純 Astra 的資料需與 V12 點時輸入相同")
    request = make_request(LinkedHypotheses, DIRECT, context)
    return request | {"request_sha256": digest(request)}


def rules(e5_root):
    prior, data = e5.load(e5_root)
    requests = {ident: direct_request(data["generation-requests"][ident], case["context"])
                for ident, case in data["cases"].items()}
    execution = data["config"]
    config = {"model": execution["model"], "reasoning_effort": execution["reasoning_effort"],
              "per_call_timeout_seconds": execution["per_call_timeout_seconds"]}
    manifest = {
        "comparison": "V12 admitted overlap versus direct Astra round robin",
        "e5_manifest_sha256": digest(prior), "code_sha256": e1.file_hash(Path(__file__)),
        "direct_requests_sha256": digest(requests), "settings": config,
        "primary_method": "hypogen/astra", "primary_metric": "supported_principal_hit_at_3",
        "primary_lead_in_cases": 2, "minimum_negative_success_delta": 0, "maximum_major_error_delta": 0,
        "cases": len(requests), "maximum_selected": 3, "generation_calls_per_arm_per_case": REPLICATES,
        "astra_calls_planned": len(requests) * REPLICATES,
        "judge_calls_planned_maximum": (len(requests) + JUDGE_BATCH_SIZE - 1) // JUDGE_BATCH_SIZE,
        "secondary": "direct first-draft operating point, no extra inference",
        "hard_provider_token_cap": None, "search": "off", "minimum_start_spacing_seconds": e5.SPACING,
    }
    return manifest, data, requests


def seal(root, e5_root):
    expected, _, requests = rules(e5_root)
    path = root / "manifest.json"
    if path.is_file():
        raise ValueError("輸出目錄已有 E6 封存")
    journal.atomic(root / "requests.json", requests)
    manifest = expected | {"sealed_at": journal.now()}
    journal.atomic(path, manifest)
    return manifest


def load(root, e5_root):
    expected, data, requests = rules(e5_root)
    manifest = e1.read(root / "manifest.json")
    if manifest != expected | {"sealed_at": manifest["sealed_at"]} or e1.read(root / "requests.json") != requests:
        raise ValueError("E6 封存的點時輸入、比較契約或程式版本已變動")
    return manifest, data, requests


def direct_trial(case_id, replicate, row):
    trial_id = f"{case_id}-astra-g{replicate}"
    observed = {"status": row["status"], "trial_id": trial_id, "replicate": replicate,
                "raw_candidates": None, "admitted_candidates": None}
    if row["status"] != "completed":
        return observed
    try:
        response = LinkedHypotheses.model_validate(row["response"]).model_dump(mode="json")
    except ValidationError as exc:
        return observed | {"status": "parse_error", "reason": str(exc)}
    entries = [
        {"candidate_id": f"{trial_id}-h{ordinal}", "content": candidate, "ordinal": ordinal,
         "content_sha256": digest(candidate), "rejection_reasons": []}
        for ordinal, candidate in enumerate(response["business_linkages"], 1)
    ]
    return observed | {"raw_candidates": entries, "admitted_candidates": entries, "gap": response["business_linkage_gap"]}


def direct_outputs(data, states):
    pools, selection = {"cases": {}}, {}
    for ident, case in data["cases"].items():
        trials = [direct_trial(ident, n, states[ident, f"astra-g{n}"]) for n in range(1, REPLICATES + 1)]
        complete = all(row["status"] == "completed" for row in trials)
        pool = build_pool(ident, trials) if complete else None
        pools["cases"][ident] = {"context": case["context"], "trials": trials, "pool": pool}
        first = trials[0]
        ids = [row["candidate_id"] for row in first["raw_candidates"] or []]
        selection[ident] = {"positive": case["positive"], "methods": {
            "astra": {"status": "completed" if complete else "incomplete_pool",
                      "selected_ids": select_round_robin(pool) if complete else []},
            "astra_once": {"status": first["status"], "selected_ids": ids},
        }}
    return pools, selection


def hypogen_outputs(source, data):
    manifest, _ = e5.load(source)
    status = e1.read(source / "execution.json")
    if status["manifest_sha256"] != digest(manifest) or not analyst.execution_complete(status):
        raise ValueError("Hypogen 生成與排序須有完整的狀態帳本")
    pools = e1.read_pools(source, manifest, data["cases"])
    cases, _ = e5.selection_jobs(manifest, data, pools)
    selection = {ident: {"positive": case["positive"], "methods": {"hypogen": case["methods"]["overlap"]}}
                 for ident, case in cases.items()}
    return pools, selection, status["generation"]


def run_direct(root, e5_root, manifest, requests, stop):
    attempts = root / "generation"
    attempts.mkdir(exist_ok=True)
    stages = (attempts, e5_root / "generation", e5_root / "selectors", e5_root / "model-review/attempts")
    latest = max((datetime.fromisoformat(row["started_at"])
                  for stage in stages for path in (stage / "calls").glob("*.json")
                  if (row := e1.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    pacing = {"spacing": e5.SPACING,
              "next_start": monotonic() + max(0, e5.SPACING - (datetime.now(timezone.utc) - latest).total_seconds())}
    jobs = [(ident, f"astra-g{n}", request, {"request_sha256": request["request_sha256"]})
            for ident, request in requests.items() for n in range(1, REPLICATES + 1)]
    states, _ = runner.dispatch(attempts, jobs, manifest["settings"], 1, stop, Event(), True, (attempts,), pacing)
    journal.atomic(root / "execution.json", {"manifest_sha256": digest(manifest), **runner.rollup(states)})
    return states


def read_direct(root, manifest, requests):
    execution = e1.read(root / "execution.json")
    if execution["manifest_sha256"] != digest(manifest) or execution["statuses"].get("queued", 0):
        raise ValueError("純 Astra 仍有未派發試次")
    states = {}
    for ident, request in requests.items():
        for n in range(1, REPLICATES + 1):
            arm = f"astra-g{n}"
            receipt = e1.read(journal.receipt(root / "generation", ident, arm))
            if receipt["request_sha256"] != request["request_sha256"]:
                raise ValueError(f"{ident} 的 Astra 收據與封存不符")
            states[ident, arm] = receipt
    return states, execution


def joint_packet(root, data, hypogen, direct):
    combined = {"cases": {
        ident: {"context": row["context"], "trials": [*row["trials"], *direct["cases"][ident]["trials"]]}
        for ident, row in hypogen["cases"].items()
    }}
    folder, mapping = analyst.export_ballots(root, grading.review_inventory(combined), data["cases"], name="E6")
    cards = e1.read(folder / "cards.json")
    references = {alias: data["cases"][row["event_id"]]["reference_for_review"] for alias, row in mapping.items()}
    return folder, cards, mapping, references


def evaluate(hypogen, astra, hypogen_selection, astra_selection, candidates, gaps):
    left = grading.quality(hypogen, hypogen_selection, candidates, gaps)
    right = grading.quality(astra, astra_selection, candidates, gaps)
    return {ident: {"positive": case["positive"], "methods": left[ident]["methods"] | right[ident]["methods"],
                    "hypogen_raw_oracle": left[ident]["raw_oracle_hit"],
                    "hypogen_admitted_oracle": left[ident]["admitted_oracle_hit"],
                    "astra_raw_oracle": right[ident]["raw_oracle_hit"]}
            for ident, case in hypogen_selection.items()}


def score(manifest, rows, review_kind):
    positives = [row for row in rows.values() if row["positive"]]
    negatives = [row for row in rows.values() if not row["positive"]]
    primary = analyst.compare(positives, ("hypogen", "astra"), "supported_principal_hit_at_3")
    negative = analyst.compare(negatives, ("hypogen", "astra"), "negative_task_success")
    # Require known major-error verdicts in both arms before judging the pilot threshold.
    known_major = {method: [row["methods"][method]["major_error"] for row in rows.values()] for method in LABELS}
    major_delta = None if any(None in known_major[key] for key in ("hypogen", "astra")) else (
        sum(known_major["hypogen"]) - sum(known_major["astra"]))
    passes = None
    if primary["paired_rate_delta"] is not None and negative["paired_rate_delta"] is not None and major_delta is not None:
        passes = (primary["wins"] - primary["losses"] >= manifest["primary_lead_in_cases"]
                  and negative["wins"] - negative["losses"] >= manifest["minimum_negative_success_delta"]
                  and major_delta <= manifest["maximum_major_error_delta"])
    return {
        "review_kind": review_kind, "positive_comparison": primary, "negative_comparison": negative,
        "major_error_delta": major_delta, "pilot_threshold_met": passes, "cases": rows,
        "methods": {method: {
            "positive": grading.fraction([row["methods"][method]["supported_principal_hit_at_3"] for row in positives]),
            "negative": grading.fraction([row["methods"][method]["negative_task_success"] for row in negatives]),
            "major": grading.fraction(known_major[method]),
        } for method in LABELS},
    }


def render(root, results):
    lines = ["# E6 Hypogen 與純 Astra 端到端比較", "",
             "兩組以相同研究題目、點時資料、Astra 設定及三次生成上限交付最多三條。"
             "純 Astra 單次組使用同批第一份原稿，作為用量的次要參照。", ""]
    for method, execution in results["generation_usage"].items():
        usage = execution["usage"]
        lines.append(f"- {LABELS[method]} 已啟動 {execution['started']} 次，完成 "
                     f"{execution['statuses'].get('completed', 0)} 次，輸入及輸出詞元為 "
                     f"{usage['input_tokens']:,}／{usage['output_tokens']:,}。")
    lines.append("")
    for label, data in results["reviews"].items():
        lines.extend((f"## {label}", "", "| 方法 | 正例命中 | 負例成功 | 重大錯誤 |", "| --- | ---: | ---: | ---: |"))
        for method, row in data["methods"].items():
            lines.append(f"| {LABELS[method]} | {row['positive']} | {row['negative']} | {row['major']} |")
        delta = data["positive_comparison"]
        interval = delta["case_bootstrap_95_percent"]
        if interval is None:
            summary = "完整差值及門檻判定待評。"
        else:
            summary = (f"主要路徑命中差 {delta['paired_rate_delta']:+.1%}，"
                       f"95% 事件抽樣區間 {interval[0]:+.1%} 至 {interval[1]:+.1%}。")
        threshold = {None: "門檻判定待評。", True: "達到本批預設門檻。", False: "本批門檻未達。"}
        lines.extend(("", f"正例配對已判 {delta['paired']}/{delta['assigned']} 案，"
                      f"Hypogen 單獨命中 {delta['wins']} 案，純 Astra 單獨命中 {delta['losses']} 案。{summary}",
                      threshold[data["pilot_threshold_met"]], ""))
    lines.extend(("[逐案與預算](e6-results.json) · [人工覆核 A](e6-reviewer-a.zip) · [人工覆核 B](e6-reviewer-b.zip)", ""))
    if "模型模擬初評" in results["reviews"]:
        lines.extend(("[逐卡模型判分與理由](model-review/ballot.json) · [模型初評呼叫帳本](model-review/execution.json)", ""))
    review.write_text(root / "e6-report.md", lines)


def report_results(root, e5_root, manifest, data, requests, stop, *, simulate):
    hypogen, hypogen_selection, hypogen_cost = hypogen_outputs(e5_root, data)
    states, execution = read_direct(root, manifest, requests)
    astra, astra_selection = direct_outputs(data, states)
    selection = {"hypogen": hypogen_selection, "astra": astra_selection}
    journal.atomic(root / "selection.json", selection)
    folder, cards, mapping, references = joint_packet(root, data, hypogen, astra)
    candidates, gaps, panel = analyst.accepted_ballots(root, folder, mapping)
    quality = evaluate(hypogen, astra, hypogen_selection, astra_selection, candidates, gaps)
    reviews = {"人工盲評": score(manifest, quality, "human")}
    results = {"manifest_sha256": digest(manifest), "selection_sha256": digest(selection),
               "generation_usage": {"hypogen": hypogen_cost, "astra": execution},
               "human_panel_coverage": panel, "reviews": reviews}
    if simulate:
        out, _, judge_requests, judge_states = model_review.initial_review(
            root, selection, cards, references, stop, name="E6", batch_size=JUDGE_BATCH_SIZE)
        rows, issues = model_review.merge_ballots(cards, judge_requests, judge_states, name="E6")
        journal.atomic(out / "ballot.json", rows)
        model_review.ballots.save_ballot(out, "E6", rows)
        candidates, gaps = model_review.ballots.single_reviewer(mapping, out, "E6")
        quality = evaluate(hypogen, astra, hypogen_selection, astra_selection, candidates, gaps)
        reviews["模型模擬初評"] = score(manifest, quality, "single_simulated_model_pass") | {"issues": issues}
    elif (root / "e6-results.json").is_file():
        previous = e1.read(root / "e6-results.json")
        if previous["selection_sha256"] == digest(selection) and "模型模擬初評" in previous["reviews"]:
            reviews["模型模擬初評"] = previous["reviews"]["模型模擬初評"]
    journal.atomic(root / "e6-results.json", results)
    render(root, results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("seal", "run", "report", "model-review"))
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--e5-root", type=Path, default=e5.OUT)
    args = parser.parse_args()
    root, source = args.out.resolve(), args.e5_root.resolve()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(root):
        if args.phase == "seal":
            manifest = seal(root, source)
            print(f"E6 已封存，新增純 Astra 上限 {manifest['astra_calls_planned']} 次。")
            return
        manifest, data, requests = load(root, source)
        if args.phase == "run":
            hypogen_outputs(source, data)
            states = run_direct(root, source, manifest, requests, stop)
            count = runner.rollup(states)
            print(f"E6 純 Astra 已啟動 {count['started']} 次，完成 {count['statuses'].get('completed', 0)} 次。")
        else:
            report_results(root, source, manifest, data, requests, stop, simulate=args.phase == "model-review")
            print(f"E6 報告已更新 {root / 'e6-report.md'}")


if __name__ == "__main__":
    main()
