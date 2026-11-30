"""Reconstruct candidate provenance from the completed V10 and V11 archives."""

import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from pydantic import ValidationError

from benchmarks import linkage_depth, linkage_rank, v9_equal
from research_app.business_linkage import LinkedBusinessHypothesis, RankedBusinessHypothesis, validate_linkages
from research_app.research import company_key


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def optional(path):
    return read(path) if path.is_file() else None


def archive_inputs(directory):
    protocol = read(directory / "protocol.json")
    cases, requests = (read(directory / f"{name}.json") for name in ("cases", "requests"))
    for name, value in (("cases", cases), ("requests", requests)):
        if v9_equal.digest(value) != protocol[f"{name}_sha256"]:
            raise ValueError(f"{directory.name} 封存的 {name} 無法核對")
    return cases, requests, protocol


def saved_candidates(payload):
    paths = (payload or {}).get("business_linkages")
    if isinstance(paths, list) and all(isinstance(path, dict) for path in paths):
        return paths
    return None


def lineage_ordinals(raw, selected):
    """Find an order-preserving subsequence by occurrence, not by content hash."""
    if raw is None or selected is None:
        return None
    ordinals, index = [], 0
    for value in selected:
        while index < len(raw) and raw[index] != value:
            index += 1
        if index == len(raw):
            return None
        ordinals.append(index + 1)
        index += 1
    return ordinals


def candidate(prefix, label, ordinal, content, reasons=None):
    return {
        "candidate_id": f"{prefix}/{label}", "ordinal": ordinal,
        "content": content, "content_sha256": v9_equal.digest(content), "rejection_reasons": reasons,
    }


def replay_rules(raw, gap, selected, ordinals, context, method):
    if raw is None or ordinals is None or method == "astra":
        return None
    model = RankedBusinessHypothesis if method == "ranked" else LinkedBusinessHypothesis
    try:
        generated = SimpleNamespace(
            business_linkages=[model.model_validate(path) for path in raw], business_linkage_gap=gap,
        )
    except ValidationError:
        return None
    audit = []
    evidence = {row["id"]: row for row in context["evidence"]}
    admitted, _ = validate_linkages(generated, context, evidence, company_key, audit=audit)
    if admitted != selected or [row["ordinal"] for row in audit if row["admitted"]] != ordinals:
        return None
    return {row["ordinal"]: row["rejection_reasons"] for row in audit}


def model_lineage(prefix, path, answer_path, context, method):
    receipt = optional(path) or {}
    try:
        answer = optional(answer_path)
    except (UnicodeDecodeError, json.JSONDecodeError):
        answer = None
    original = saved_candidates(answer)
    normalized = saved_candidates(receipt.get("raw_findings"))
    raw = original if original is not None else normalized
    selected = saved_candidates(receipt.get("findings"))
    raw_payload = answer if original is not None else (receipt.get("raw_findings") or {})
    raw_gap = raw_payload.get("business_linkage_gap")
    selected_gap = (receipt.get("findings") or {}).get("business_linkage_gap")
    # The typed archive's normalized draft is the better join when the response changed during validation.
    matching_raw = raw
    if normalized is not None and (original is None or len(normalized) == len(original)):
        matching_raw = normalized
    ordinals = lineage_ordinals(matching_raw, selected)
    rules = replay_rules(raw, raw_gap, selected, ordinals, context, method)
    reasons = {ordinal: [] for ordinal in ordinals or ()} if method != "astra" else {}
    if rules is not None:
        reasons.update(rules)
    raw_candidates = None if raw is None else [
        candidate(prefix, index, index, content, reasons.get(index))
        for index, content in enumerate(raw, 1)
    ]
    selected_candidates = None if selected is None else [
        candidate(prefix, ordinal if ordinal is not None else f"selected-{index}", ordinal, content,
                  [] if method != "astra" else None)
        for index, (content, ordinal) in enumerate(zip(selected, ordinals if ordinals is not None
                                                      else [None] * len(selected)), 1)
    ]
    return {
        "status": receipt.get("status", "missing"),
        "admission_policy": "bypass" if method == "astra" else "product",
        "admission_replay_matches_archive": rules is not None if method != "astra" and ordinals is not None else None,
        "raw_candidates": raw_candidates,
        # Historical Harness had no separate selector after admission.
        "admitted_candidates": selected_candidates if method != "astra" else None,
        "selected_candidates": selected_candidates,
        "raw_gap": raw_gap, "selected_gap": selected_gap,
        "elapsed_seconds": receipt.get("elapsed_seconds"), "usage": receipt.get("usage"),
        "failure_reason": receipt.get("reason"), "started_at": receipt.get("started_at"),
    }, receipt


def legacy_lineage(grade, selected):
    if grade is None or selected is None:
        return {"legacy_reviews": [], "legacy_exact": None, "legacy_gap_ok": None,
                "legacy_major_error": None, "legacy_failure_dimensions": None, "legacy_note": None}
    verdict = grade["verdict"]
    reviews = sorted(verdict["candidates"], key=lambda entry: entry["index"])
    if [entry["index"] for entry in reviews] != list(range(1, len(selected) + 1)):
        raise ValueError("封存的候選評分位置無法連回已發布候選")
    return {
        "legacy_reviews": [
            entry | {"candidate_id": row["candidate_id"], "rule_checks": check,
                     "qualified": entry["index"] in grade["qualifying"]}
            for row, entry, check in zip(selected, reviews, grade["rules"], strict=True)
        ],
        "legacy_exact": grade["exact"], "legacy_major_error": grade["major"],
        "legacy_gap_ok": verdict["gap_ok"], "legacy_note": verdict["note"],
        "legacy_failure_dimensions": grade["failure_dimensions"],
    }


def verify_summary(directory, rows):
    """Check published legacy counts without interpreting them as new human scores."""
    summary = read(directory / "summary.json")
    for split in {row["legacy_split"] for row in rows}:
        for method, published in summary[split]["metrics"].items():
            selected = [row for row in rows if row["legacy_split"] == split and row["method"] == method]
            if len(selected) != summary[split]["planned"]:
                raise ValueError(f"{directory.name}/{split}/{method} 未匯入全部分派案例")
            if any(row["legacy_exact"] is None for row in selected):
                continue
            exact = [row for row in selected if row["legacy_exact"]]
            recalculated = {
                "exact": len(exact), "positive": sum(row["gold"]["positive"] for row in exact),
                "negative": sum(not row["gold"]["positive"] for row in exact),
                "major": sum(row["legacy_major_error"] for row in selected),
            }
            if any(published[key] != value for key, value in recalculated.items()):
                raise ValueError(f"{directory.name}/{split}/{method} 無法重現封存分數")


def load_archives(repo: Path):
    """Load archived case-method rows, with reused output linked to its original receipt."""
    repo = Path(repo)
    depth_dir, rank_dir = (repo / "docs" / name for name in ("linkage-depth", "linkage-rank"))
    depth_cases, depth_requests, depth_protocol = archive_inputs(depth_dir)
    rank_cases, rank_requests, rank_protocol = archive_inputs(rank_dir)
    depth_grades, _ = linkage_depth.summary(depth_dir / "raw", depth_cases)
    rank_grade_path = rank_dir / "candidate-grades.json"
    rank_grades = read(rank_grade_path)
    rows = []
    for directory, cases, requests, protocol, grades, bench in (
        (depth_dir, depth_cases, depth_requests, depth_protocol, depth_grades, linkage_depth),
        (rank_dir, rank_cases, rank_requests, rank_protocol, rank_grades, linkage_rank),
    ):
        archived = []
        for case_id, case in cases.items():
            previous = case.get("previous_case")
            if previous and any(case[name] != depth_cases[previous][name] for name in ("input", "issuer", "gold")):
                raise ValueError(f"{directory.name}/{case_id} 無法核對沿用事件")
            event_id = f"{depth_dir.name}/{previous}" if previous else f"{directory.name}/{case_id}"
            judge_path = directory / "raw" / "calls" / f"{case_id}-judge.json"
            judge = optional(judge_path) or {}
            for method in bench.ARMS:
                reused = previous is not None and method in {"current", "astra"}
                source_dir, source_id = (depth_dir, previous) if reused else (directory, case_id)
                arm = "harness" if reused and method == "current" else method
                job = f"{source_id}-{arm}"
                receipt_path = source_dir / "raw" / "calls" / f"{job}.json"
                answer_path = source_dir / "raw" / "jobs" / job / "answer.json"
                prefix = f"{source_dir.name}/{source_id}/{arm}"
                data, receipt = model_lineage(prefix, receipt_path, answer_path, case["input"], method)
                request_sha256 = v9_equal.digest(requests[case_id][method])
                if receipt.get("request_sha256", request_sha256) != request_sha256:
                    raise ValueError(f"{directory.name}/{case_id}/{method} 的保存請求無法核對")
                grade = (grades.get(case_id) or {}).get(method)
                if grade:
                    label = next(label for label, arm_name in bench.labels(case_id).items() if arm_name == method)
                    if judge.get("verdicts", {}).get(label) != grade["verdict"]:
                        raise ValueError(f"{directory.name}/{case_id}/{method} 的保存評語無法核對")
                archived.append({
                    "archive": directory.name, "case_id": case_id, "event_id": event_id, "split": "development",
                    "issuer": case["issuer"], "legacy_split": case["split"], "context": case["input"],
                    "gold": case["gold"], "anchors": case.get("anchors", {}), "method": method,
                    **data, **legacy_lineage(grade, data["selected_candidates"]),
                    "reviewed_candidates": [],
                    "provenance": {
                        "reused": reused, "request_sha256": request_sha256,
                        "receipt": receipt_path.relative_to(repo).as_posix() if receipt else None,
                        "receipt_sha256": sha256(receipt_path.read_bytes()).hexdigest() if receipt else None,
                        "model_response": answer_path.relative_to(repo).as_posix() if answer_path.is_file() else None,
                        "model_response_sha256": sha256(answer_path.read_bytes()).hexdigest() if answer_path.is_file() else None,
                        "judge_receipt": judge_path.relative_to(repo).as_posix() if judge else None,
                        "candidate_grades": rank_grade_path.relative_to(repo).as_posix() if bench is linkage_rank else None,
                        "generation_model": protocol["generation_model"], "grading_model": protocol["grading_model"],
                        "effort": protocol["effort"],
                    },
                })
        verify_summary(directory, archived)
        rows.extend(archived)
    return rows
