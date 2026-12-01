"""Run one simulated method-blind E5 review and retain every judgment reason."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from pydantic import ValidationError

from benchmarks import earnings_execution as journal
from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as grading
from benchmarks import hypothesis_improvement_e2_eval as evaluation
from benchmarks import hypothesis_improvement_e2_eval_report as ballots
from benchmarks import hypothesis_improvement_e4_grades as binding
from benchmarks import hypothesis_improvement_e5 as pilot
from benchmarks import hypothesis_improvement_e5_report as report
from benchmarks import hypothesis_improvement_live as runner
from benchmarks import hypothesis_improvement_review as review
from benchmarks import v9_equal as cli


TIMEOUT = 240
BATCH_SIZE = 4
RUBRIC = evaluation.RUBRIC + (
    " Each case includes a presealed reference for principal mechanisms or missing evidence. "
    "Use it as the benchmark scope for target_path and gap_correct and independently check "
    "its claims against the visible evidence. A grounded alternative can score as usable without "
    "being a principal path. In a negative case, properly conditional mechanisms may be usable, "
    "but a disclosed arrangement never proves a particular missing realized financial outcome."
)


def requests_for(cards, references, *, batch_size=BATCH_SIZE):
    if set(cards) != set(references):
        raise ValueError("每張匿名案例卡都須對應封存參考")
    identifiers = sorted(cards)
    requests = {}
    for start in range(0, len(identifiers), batch_size):
        group = identifiers[start:start + batch_size]
        payload = []
        for ident in group:
            item = {"case": ident, "task": cards[ident]["task"], "reference": references[ident]}
            for kind in ("candidates", "gaps"):
                item[kind] = [{"code": code, "content": content} for code, content in cards[ident][kind].items()]
            payload.append(item)
        body = cli.make_request(evaluation.Judgments, RUBRIC, {"cases": payload})
        requests[f"batch-{start // batch_size + 1:02d}"] = {
            "aliases": group, "request": body | {"request_sha256": cli.digest(body)},
        }
    return requests


def initial_review(root, selection, cards, references, stop, *, name="E5", batch_size=BATCH_SIZE):
    requests = requests_for(cards, references, batch_size=batch_size)
    out = root / "model-review"
    attempts = out / "attempts"
    attempts.mkdir(parents=True, exist_ok=True)
    policy = {"review_kind": "single_simulated_model_pass", "selection_sha256": cli.digest(selection),
              "cards_sha256": cli.digest(cards), "references_sha256": cli.digest(references),
              "requests_sha256": cli.digest(requests), "implementation_sha256": e1.file_hash(Path(__file__)),
              "judge": cli.hypothesis.JUDGE, "reasoning_effort": cli.hypothesis.EFFORT,
              "per_call_timeout_seconds": TIMEOUT, "minimum_start_spacing_seconds": pilot.SPACING,
              "batch_size": batch_size, "maximum_calls": len(requests), "search_mode": "off"}
    manifest = out / "manifest.json"
    if manifest.is_file() and e1.read(manifest) != policy:
        raise ValueError("E5 模擬初評已封存，卡片或設定有所變動")
    journal.atomic(manifest, policy)
    journal.atomic(out / "requests.json", requests)
    jobs = [(f"{name}-{batch}", "review", entry["request"], {"request_sha256": entry["request"]["request_sha256"]})
            for batch, entry in requests.items()]
    latest = max((datetime.fromisoformat(row["started_at"])
                  for stage in (attempts, root / "selectors", root / "generation")
                  for path in (stage / "calls").glob("*.json") if (row := e1.read(path)).get("started_at")),
                 default=datetime.min.replace(tzinfo=timezone.utc))
    spacing = {"spacing": pilot.SPACING,
               "next_start": monotonic() + max(0, pilot.SPACING - (datetime.now(timezone.utc) - latest).total_seconds())}
    config = {"model": policy["judge"], "per_call_timeout_seconds": TIMEOUT}
    states, _ = runner.dispatch(attempts, jobs, config, 1, stop, Event(), True, (attempts,), spacing)
    execution = {"manifest_sha256": cli.digest(policy), **runner.rollup(states)}
    journal.atomic(out / "execution.json", execution)
    return out, policy, requests, states


def merge_ballots(cards, requests, states, *, name="E5"):
    merged = {"candidates": [], "gaps": []}
    issues = []
    for batch, request in requests.items():
        result = states[f"{name}-{batch}", "review"]
        if result["status"] != "completed":
            issues.append({"batch": batch, "status": result["status"], "reason": result.get("reason")})
            continue
        try:
            assessed, failures = ballots.validate_ballot(result["response"], {key: cards[key] for key in request["aliases"]})
        except (ValidationError, ValueError) as exc:
            issues.append({"batch": batch, "status": "invalid_ballot", "reason": str(exc)})
            continue
        issues.extend({"batch": batch, **row} for row in failures)
        for kind in merged:
            merged[kind].extend(assessed[kind])
    return merged, issues


def publish(out, policy, pools, selection, mapping, rows, issues):
    journal.atomic(out / "ballot.json", rows)
    ballots.save_ballot(out, "E5", rows)
    candidates, gaps = ballots.single_reviewer(mapping, out, "E5")
    cases = selection["cases"]
    scored = grading.quality(pools, cases, candidates, gaps)
    positive = [scored[ident] for ident, case in cases.items() if case["positive"]]
    negative = [scored[ident] for ident, case in cases.items() if not case["positive"]]
    metrics = {method: {
        "positive": grading.fraction([row["methods"][method]["supported_principal_hit_at_3"] for row in positive]),
        "negative": grading.fraction([row["methods"][method]["negative_task_success"] for row in negative]),
        "negative_attribution": grading.fraction([row["methods"][method]["unsupported_attribution"] for row in negative]),
    } for method in pilot.METHODS}
    comparisons = {baseline: {
        "principal": report.compare(positive, ("overlap", baseline), "supported_principal_hit_at_3"),
        "negative": report.compare(negative, ("overlap", baseline), "negative_task_success"),
    } for baseline in ("round_robin", "generic_rank")}
    journal.atomic(out / "e5-model-results.json", {"model": policy["judge"], "review_kind": policy["review_kind"],
                                                  "selection_sha256": policy["selection_sha256"], "cases": scored,
                                                  "metrics": metrics, "comparisons": comparisons, "issues": issues})
    lines = ["# E5 模型模擬初評", "",
             f"模型 {policy['judge']} 依點時證據和封存參考評判每張匿名卡。人工表單另存。", "",
             "[逐卡理由](review-notes.md) · [逐案分數](e5-model-results.json) · [執行帳本](execution.json)", "",
             "| 方法 | 正例命中 | 負例成功 | 負例錯誤歸因 |", "| --- | ---: | ---: | ---: |"]
    for method, result in metrics.items():
        lines.append(f"| {pilot.LABELS[method]} | {result['positive']} | {result['negative']} | "
                     f"{result['negative_attribution']} |")
    lines.extend(("", f"候選回覆 {len(rows['candidates'])} 張，缺件回覆 {len(rows['gaps'])} 張，"
                      f"需檢查的回覆狀態 {len(issues)} 筆。"))
    review.write_text(out / "e5-model-report.md", lines)
    notes = ["# E5 模型初評逐卡理由", ""]
    for kind, _, _, checks in review.SHEETS:
        for row in sorted(rows[kind], key=lambda item: (item["case"], item["code"])):
            marks = " · ".join(f"{field}={int(row[field]) if row[field] is not None else '待判'}" for field in checks)
            evidence = "、".join(row["evidence_ids"])
            notes.extend((f"## {row['case']}／{row['code']}", "", marks, "",
                          f"引文　{evidence}", "", review.plain(row["reason"]), ""))
    review.write_text(out / "review-notes.md", notes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=pilot.OUT)
    args = parser.parse_args()
    root = args.out.resolve()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(root):
        manifest, data = pilot.load(root)
        execution = e1.read(root / "execution.json")
        if execution["manifest_sha256"] != cli.digest(manifest) or not report.execution_complete(execution):
            raise ValueError("請在 E5 候選與排序執行完成後再開啟模型初評")
        pools = e1.read_pools(root, manifest, data["cases"])
        case_methods, jobs = pilot.selection_jobs(manifest, data, pools)
        selection = pilot.resolve_selection(root, manifest, pools, case_methods, jobs)
        cards = e1.read(root / "blind-review/cards.json")
        mapping = binding.bind_cards(cards, pools)
        by_task = {cli.digest(case["context"]): case for case in data["cases"].values()}
        references = {alias: by_task[cli.digest(card["task"])]["reference_for_review"] for alias, card in cards.items()}
        out, policy, requests, states = initial_review(root, selection, cards, references, stop)
        rows, issues = merge_ballots(cards, requests, states)
        publish(out, policy, pools, selection, mapping, rows, issues)
        print(f"E5 模型模擬初評已更新 {out / 'e5-model-report.md'}")


if __name__ == "__main__":
    main()
