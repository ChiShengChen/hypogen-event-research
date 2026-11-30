"""Seal and diagnose business-linkage experiments using local receipts only."""

import argparse
import hashlib
import json
from datetime import date, datetime
from pathlib import Path
import re
import subprocess
from uuid import uuid4

from pydantic import ValidationError

from benchmarks import earnings_execution as journal
from benchmarks import v9_equal as equal
from benchmarks.hypothesis_improvement_cases import load_archives
from benchmarks.hypothesis_improvement_review import export_review, report
from benchmarks.hypothesis_improvement_selection import build_pool, replay_selection, requests_for, select_round_robin
from research_app import adapters, business_linkage, research, scenario_research, schema


REPO = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = REPO / "configs/hypothesis_improvement.json"
OUT = REPO / "output/hypothesis-improvement-v1"
METHODS = ("round_robin", "generic_rank", "target_bridge")
GENERATION_STATES = {"completed", "error", "timeout", "running", "interrupted", "capacity", "rate_limit",
                     "parse_error", "validation_reject", "budget_exhausted"}
ARTIFACTS = ("config", "cases", "archives", "generation-requests", "assignments")


class CaptureV12(scenario_research.ScenarioResearchGeneration, equal.Capture):
    pass


class ReplayV12(scenario_research.ScenarioResearchGeneration, equal.Replay):
    identity = {**equal.Replay.identity, "prompt_version": scenario_research.ScenarioResearchGeneration.prompt_version}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*arguments):
    return subprocess.check_output(["git", *arguments], cwd=REPO, text=True).strip()


def code_hashes():
    files = [
        Path(__file__),
        *(Path(__file__).with_name(f"hypothesis_improvement_{name}.py") for name in ("cases", "review", "selection")),
        *(Path(module.__file__) for module in (journal, equal, adapters, business_linkage, research, scenario_research, schema)),
    ]
    return {str(path.relative_to(REPO)): file_hash(path) for path in files}


def load_config(path):
    config = read(path)
    fixed = {
        "task_track": "business_linkages", "k_selected": 3, "pool_generations": 3, "max_pool_size": 9,
        "search_mode": "off", "production_adapter": "ScenarioCodex", "selectors": list(METHODS),
        "primary_metric": "supported_principal_hit_at_3", "max_attempts_per_call": 1, "hard_provider_token_cap": None,
        "trial_db_mode": "direct_capture_no_cache", "confirm_config_frozen": False,
        "future_evidence_policy": "reject", "preserve_synthetic_labels": True, "failure_score_primary": 0,
        "split_unit": "issuer_and_event_family",
    }
    if any(config.get(key) != expected for key, expected in fixed.items()):
        raise ValueError("設定與此版封存契約不符")
    if not config.get("experiment_id") or not config.get("model") or not config.get("reasoning_effort"):
        raise ValueError("缺少實驗或模型識別資訊")
    if type(config.get("per_call_timeout_seconds")) is not int or config["per_call_timeout_seconds"] <= 0:
        raise ValueError("單次呼叫逾時須為正整數")
    return config


def archive_case_specs(repo, keys):
    events = {}
    for archive in ("linkage-depth", "linkage-rank"):
        for ident, row in read(repo / "docs" / archive / "cases.json").items():
            if row["split"] == "regression":
                continue
            key = f"{archive}/{ident}"
            events[key] = {"case_id": key.replace("/", "-"), "event_family": key, "issuer": row["issuer"],
                           "positive": row["gold"]["positive"], "event": row["event"], "archive_case": key,
                           "evidence_basis": "legacy_archive", "actual_retrieval_recorded": False}
    if len(keys) != len(set(keys)) or any(key not in events for key in keys):
        raise ValueError("開發案例須為不同的封存事件，且存在於原始檔案")
    return [events[key] for key in keys]


def prepare_cases(config, cases_file=None):
    specs = read(cases_file) if cases_file else archive_case_specs(REPO, config["archive_dev_cases"])
    if len(specs) != 12 or sum(item["positive"] is True for item in specs) != 8:
        raise ValueError("開發先導須封存 8 個正例與 4 個負例")
    seen_ids, seen_families, seen_issuers = set(), set(), set()
    cases, requests = {}, {}
    for item in specs:
        case_id, family, issuer = (item[key] for key in ("case_id", "event_family", "issuer"))
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", case_id):
            raise ValueError(f"無效案例 ID {case_id}")
        issuer_key = research.company_key(issuer)
        if (type(item["positive"]) is not bool or not family or not issuer_key or case_id in seen_ids
                or family in seen_families or issuer_key in seen_issuers):
            raise ValueError(f"{case_id} 在案例、事件家族、發行人或正負例標籤上不符")
        seen_ids.add(case_id)
        seen_families.add(family)
        seen_issuers.add(issuer_key)
        case, request = capture_case(item, config, external=bool(cases_file))
        cases[case_id], requests[case_id] = case, request
    return cases, requests


def capture_case(item, config, *, external):
    event = schema.Event.model_validate(item["event"])
    if event.search_mode != "off" or not event.research_target or research.company_key(event.research_target) != research.company_key(item["issuer"]):
        raise ValueError(f"{item['case_id']} 的搜尋模式或研究標的不符")
    horizon = date.fromisoformat(event.research_horizon or "")
    if horizon < event.as_of.date():
        raise ValueError(f"{item['case_id']} 的研究期限早於截止日")
    future = [doc.id for doc in event.documents if max(doc.published_at, doc.obtained_at) > event.as_of]
    if future:
        raise ValueError(f"{item['case_id']} 含截止日後資料 {future}")
    if external:
        # For the offline pilot require a fully audited evidence packet instead of inventing retrieval times.
        histories = item.get("source_history", {})
        if not event.documents or set(histories) != {doc.id for doc in event.documents}:
            raise ValueError(f"{item['case_id']} 缺來源的真實取得日期與回放依據")
        for doc in event.documents:
            entry = histories[doc.id]
            retrieved = datetime.fromisoformat(entry["retrieved_at"])
            replay = datetime.fromisoformat(entry["replay_available_at"])
            if (retrieved.utcoffset() is None or replay.utcoffset() is None or retrieved < doc.published_at
                    or replay != doc.obtained_at or not entry["basis"].strip()
                    or entry["content_sha256"] != equal.digest(doc.paragraphs)):
                raise ValueError(f"{item['case_id']} 的來源雜湊或可得時間無法核對 {doc.id}")
        if not item.get("research_question", "").strip():
            raise ValueError(f"{item['case_id']} 缺少明確研究問題")
    goal = item.get("research_question") or (
        f"此事件會透過哪些營運機制改變 {event.research_target} 的營收、成本、現金流或資本曝險？"
        "交易對手的影響列為補充，並寫明哪些條件才能傳導回研究標的。"
    )
    event = event.model_copy(update={"event_text": f"{event.event_text}\n研究目標：{goal}"})
    try:
        research.build_report(event, CaptureV12())
    except equal.Captured as exc:
        response_schema, instruction, model_context = exc.request
    else:
        raise ValueError("V12 模型請求無法擷取")
    if response_schema is not scenario_research.ScenarioHypotheses:
        raise ValueError("生成批次需使用完整 V12 schema")
    captured = equal.make_request(response_schema, instruction, model_context)
    request = captured | {
        "input_sha256": equal.digest(model_context), "schema_sha256": equal.digest(captured["schema"]),
        "prompt_sha256": hashlib.sha256(captured["prompt"].encode("utf-8")).hexdigest(),
        "model": config["model"], "reasoning_effort": config["reasoning_effort"],
        "timeout_seconds": config["per_call_timeout_seconds"], "search_mode": "off",
    }
    context = {key: model_context[key] for key in ("target", "event_text", "as_of", "horizon", "evidence")}
    return item | {"event": event.model_dump(mode="json"), "context": context, "research_question": goal,
                   "split": "dev"}, request | {"request_sha256": equal.digest(request)}


def seal(root, config_path, cases_file=None):
    if (root / "manifest.json").exists():
        raise ValueError("此目錄已有封存，重新封存請使用新輸出目錄")
    config = load_config(config_path)
    cases, requests = prepare_cases(config, cases_file)
    archives = load_archives(REPO)
    seal_id = uuid4().hex
    assignments = {}
    for case_id in cases:
        for replicate in range(1, config["pool_generations"] + 1):
            trial_id = f"{case_id}-g{replicate}"
            assignments[trial_id] = {
                "trial_id": trial_id, "case_id": case_id, "replicate": replicate,
                "attempt_id": f"{seal_id}-{trial_id}-1", "request_sha256": requests[case_id]["request_sha256"],
            }
    artifacts = dict(zip(ARTIFACTS, (config, cases, archives, requests, assignments)))
    manifest = {
        "experiment_id": config["experiment_id"], "git_sha": git("rev-parse", "HEAD"),
        "settings": config, "sealed_at": journal.now(), "seal_id": seal_id,
        "changed_paths": git("status", "--porcelain").splitlines(), "code_sha256": code_hashes(),
        "artifacts": {name: equal.digest(value) for name, value in artifacts.items()},
        "planned_calls": {"generation": len(assignments), "selection": 2 * len(cases), "total": 5 * len(cases)},
        "dataset": "external_dev" if cases_file else "archived_dev_demonstration",
    }
    for name, value in artifacts.items():
        journal.atomic(root / f"{name}.json", value)
    journal.atomic(root / "manifest.json", manifest)
    return manifest


def load(root):
    manifest = read(root / "manifest.json")
    data = {name: read(root / f"{name}.json") for name in ARTIFACTS}
    if any(equal.digest(value) != manifest["artifacts"][name] for name, value in data.items()):
        raise ValueError("封存輸入與 manifest 雜湊不符")
    if code_hashes() != manifest["code_sha256"]:
        raise ValueError("執行器或正式生成程式版本已變動，請在對應版本重播或另建封存")
    return manifest, data


def dry_run(root, manifest, data):
    config = data["config"]
    plan = {
        "manifest_sha256": equal.digest(manifest), "execution": "offline_only", "model_calls_started": 0,
        "dataset": manifest["dataset"], "assigned_cases": len(data["cases"]),
        "positive_cases": sum(case["positive"] for case in data["cases"].values()),
        "planned_calls": manifest["planned_calls"],
        "max_serial_timeout_seconds": manifest["planned_calls"]["total"] * config["per_call_timeout_seconds"],
        "hard_provider_token_cap": config["hard_provider_token_cap"], "model": config["model"],
        "generation_requests": {key: {name: value for name, value in request.items() if name.endswith("_sha256")}
                                for key, request in data["generation-requests"].items()},
        "generation_attempts": data["assignments"],
        "selection_attempts": {
            case_id: {method: selector_attempt_id(manifest, case_id, method) for method in METHODS[1:]}
            for case_id in data["cases"]
        },
    }
    journal.atomic(root / "dry-run.json", plan)
    return plan


def saved_receipt(destination, incoming, validate):
    old = read(destination) if destination.is_file() else None
    new = read(incoming) if incoming and incoming.is_file() else None
    if old is not None:
        validate(old)
        if new is not None and equal.digest(new) != equal.digest(old):
            # The original in-flight record and its eventual terminal receipt share one attempt ID.
            if old.get("status") != "running" or new.get("status") == "running":
                raise ValueError(f"收據已封存且內容不同 {destination.name}")
        else:
            return old
    if new is None:
        return old
    validate(new)
    destination.parent.mkdir(parents=True, exist_ok=True)
    journal.atomic(destination, new)
    return new


def generation_binding(receipt, assignment):
    for name in ("trial_id", "attempt_id", "request_sha256"):
        if receipt.get(name) != assignment[name]:
            raise ValueError(f"生成收據的 {name} 不符 {assignment['trial_id']}")
    if receipt.get("status") not in GENERATION_STATES:
        raise ValueError(f"生成收據的狀態無效 {assignment['trial_id']}")
    if receipt.get("execution") != "codex_cli":
        raise ValueError(f"生成收據未標示為 Codex CLI 試次 {assignment['trial_id']}")


def candidate_entries(draft, raw, context, trial_id):
    decisions = []
    accepted, gap = business_linkage.validate_linkages(
        draft, context, {item["id"]: item for item in context["evidence"]}, research.company_key, audit=decisions,
    )
    if len(decisions) != len(raw):
        raise ValueError(f"{trial_id} 的原始候選與驗證順序無法對齊")
    entries = [
        {"candidate_id": f"{trial_id}-h{decision['ordinal']}", "content_sha256": equal.digest(content),
         "content": content, **decision}
        for decision, content in zip(decisions, raw)
    ]
    return entries, [entry for entry in entries if entry["admitted"]], accepted, gap


def receipt_trial(root, receipts, assignment, case):
    trial_id = assignment["trial_id"]
    path = root / "receipts" / "generation" / f"{trial_id}.json"
    incoming = receipts / f"{trial_id}.json" if receipts else None
    receipt = saved_receipt(path, incoming, lambda item: generation_binding(item, assignment))
    trial = assignment | {"status": "not_started", "started": False, "raw_candidates": None,
                          "admitted_candidates": None, "selected_candidates": None}
    if receipt is None:
        return trial
    trial.update(status="interrupted" if receipt["status"] == "running" else receipt["status"],
                 started=True, receipt=str(path.relative_to(root)), receipt_sha256=file_hash(path),
                 elapsed_seconds=receipt.get("elapsed_seconds"), usage=receipt.get("usage"),
                 failure_reason=receipt.get("reason") or receipt.get("error"))
    response = receipt.get("response")
    raw = response.get("business_linkages") if isinstance(response, dict) else None
    if isinstance(raw, list):
        trial["raw_candidates"] = [
            {"candidate_id": f"{trial_id}-h{index}", "ordinal": index, "content": content,
             "content_sha256": equal.digest(content), "rejection_reasons": None}
            for index, content in enumerate(raw, 1)
        ]
    if trial["status"] != "completed":
        return trial
    try:
        draft = scenario_research.ScenarioHypotheses.model_validate(response)
    except ValidationError as exc:
        return trial | {"status": "parse_error", "failure_reason": str(exc)}
    raw_entries, admitted, canonical, gap = candidate_entries(draft, raw, case["context"], trial_id)
    trial.update(raw_candidates=raw_entries, admitted_candidates=admitted, gap=gap)
    try:
        replayed = research.build_report(schema.Event.model_validate(case["event"]), ReplayV12(response))
    except (adapters.AdapterError, ValidationError) as exc:
        return trial | {"status": "validation_reject", "failure_reason": str(exc)}
    if replayed["business_linkages"] != canonical or replayed["business_linkage_gap"] != gap:
        raise ValueError(f"{trial_id} 的階段紀錄與正式 V12 驗證結果不符")
    trial["selected_candidates"] = admitted
    return trial


def archive_trials(case_id, case, rows):
    if not case.get("archive_case"):
        return []
    archive, legacy_id = case["archive_case"].split("/")
    trials = []
    for row in rows:
        if row["archive"] != archive or row["case_id"] != legacy_id:
            continue
        trial_id = f"{case_id}-{row['method']}"
        job = {"trial_id": trial_id, "status": row["status"], "source": row["method"], "started": False,
               "raw_candidates": None, "admitted_candidates": None, "selected_candidates": row["selected_candidates"],
               "legacy_receipt": row.get("provenance")}
        if row["status"] == "completed" and row["raw_candidates"] is not None:
            raw = [entry["content"] for entry in row["raw_candidates"]]
            schema_type = business_linkage.RankedBusinessHypothesis if row["method"] == "ranked" else (
                business_linkage.LinkedBusinessHypothesis)
            draft = business_linkage.LinkageFindings.model_construct(
                business_linkages=[schema_type.model_validate(content) for content in raw], business_linkage_gap=None)
            raw_entries, admitted, _, gap = candidate_entries(draft, raw, case["context"], trial_id)
            job.update(raw_candidates=raw_entries, admitted_candidates=admitted, gap=gap)
        trials.append(job)
    return trials


def build_pools(root, manifest, data, receipts=None):
    output = root / "pools.json"
    old = read(output) if output.is_file() else None
    archive_replay = receipts is None and (old is None or old["source"] == "archive") and manifest["dataset"] == "archived_dev_demonstration"
    cases = {}
    for case_id, case in data["cases"].items():
        if archive_replay:
            trials = archive_trials(case_id, case, data["archives"])
        else:
            trials = [receipt_trial(root, receipts, trial, case) for trial in data["assignments"].values()
                      if trial["case_id"] == case_id]
        usable = [trial for trial in trials if trial["status"] == "completed" and trial["admitted_candidates"] is not None]
        complete = bool(usable) and (archive_replay or len(usable) == len(trials) == 3)
        pool = build_pool(case_id, usable) if complete else None
        cases[case_id] = {"context": case["context"], "trials": trials, "pool": pool}
    values = {
        "manifest_sha256": equal.digest(manifest), "source": "archive" if archive_replay else "receipts",
        "cases": cases, "model_calls_started": 0,
    }
    journal.atomic(output, values)
    return values


def read_pools(root, manifest, cases):
    values = read(root / "pools.json")
    if values["manifest_sha256"] != equal.digest(manifest) or set(values["cases"]) != set(cases):
        raise ValueError("候選池與封存案例不一致")
    for case_id, row in values["cases"].items():
        if row["context"] != cases[case_id]["context"]:
            raise ValueError(f"{case_id} 的候選池證據已變動")
        if row["pool"] is not None:
            trials = [trial for trial in row["trials"] if trial["status"] == "completed" and trial["admitted_candidates"] is not None]
            if build_pool(case_id, trials) != row["pool"]:
                raise ValueError(f"{case_id} 的候選池與驗證紀錄不符")
    return values


def selector_attempt_id(manifest, case_id, method):
    return f"{manifest['seal_id']}-{case_id}-{method}-1"


def selector_result(pool, request, receipt, attempt_id):
    if "status" not in receipt:
        return {"status": "completed", "selected_ids": replay_selection(pool, request, receipt)}
    if (receipt.get("attempt_id") != attempt_id or receipt.get("execution") != "codex_cli"
            or any(receipt.get(key) != request[key] for key in ("pool_sha256", "request_sha256"))):
        raise ValueError("選擇器執行收據與封存試次不符")
    status = receipt["status"]
    if status not in GENERATION_STATES:
        raise ValueError("選擇器收據的狀態無效")
    selected_ids = []
    if status == "completed":
        binding = {key: receipt[key] for key in ("pool_sha256", "request_sha256", "response")}
        selected_ids = replay_selection(pool, request, binding)
    return {
        "status": "interrupted" if status == "running" else status, "selected_ids": selected_ids,
        "elapsed_seconds": receipt.get("elapsed_seconds"), "usage": receipt.get("usage"),
        "failure_reason": receipt.get("reason") or receipt.get("error"),
    }


def select(root, manifest, data, receipts=None, *, save=True):
    pools = read_pools(root, manifest, data["cases"])
    config = data["config"]
    cases, requests = {}, {}
    for index, case_id in enumerate(data["cases"]):
        row = pools["cases"][case_id]
        pool = row["pool"]
        methods = {}
        cases[case_id] = {"pool_sha256": pool["pool_sha256"] if pool else None, "methods": methods}
        if not pool:
            for method in METHODS:
                methods[method] = {"status": "incomplete_pool", "selected_ids": [], "started": False}
            continue
        methods["round_robin"] = {"status": "completed", "selected_ids": select_round_robin(pool), "started": False}
        requests[case_id] = requests_for(
            pool, row["context"], balance_index=index, model=config["model"],
            reasoning_effort=config["reasoning_effort"], timeout_seconds=config["per_call_timeout_seconds"],
        )
        for method, request in requests[case_id].items():
            filename = f"{case_id}-{method}.json"
            path = root / "receipts" / "selection" / filename
            incoming = receipts / filename if receipts else None
            attempt_id = selector_attempt_id(manifest, case_id, method)
            receipt = saved_receipt(path, incoming, lambda item: selector_result(pool, request, item, attempt_id))
            result = selector_result(pool, request, receipt, attempt_id) if receipt else {
                "status": "awaiting_receipt", "selected_ids": [],
            }
            methods[method] = result | {
                "attempt_id": attempt_id,
                "started": bool(receipt and "status" in receipt),
                "replayed": bool(receipt),
                "request_sha256": request["request_sha256"],
                "receipt": str(path.relative_to(root)) if receipt else None,
            }
    ledger = [
        {"case_id": case_id, "method": method, **result}
        for case_id, row in cases.items() for method, result in row["methods"].items()
    ]
    values = {"manifest_sha256": equal.digest(manifest), "pools_sha256": equal.digest(pools), "source": pools["source"],
              "cases": cases, "ledger": ledger, "model_calls_started": 0}
    if save:
        journal.atomic(root / "selector-requests.json", requests)
        journal.atomic(root / "selection.json", values)
    return values


def load_selection(root, manifest, data):
    path = root / "selection.json"
    if not path.is_file():
        return None
    value = read(path)
    if value != select(root, manifest, data, save=False):
        raise ValueError("選擇紀錄與封存候選池或回執不符，請重新執行選擇重播")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("seal", "dry-run", "pool", "select", "review-export", "report"))
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="JSON 封存設定")
    parser.add_argument("--cases", type=Path, help="以已核對的新開發案例取代示範案例")
    parser.add_argument("--split", choices=("dev",), default="dev")
    parser.add_argument("--receipts", type=Path, help="匯入本機收據的目錄（pool 或 select）")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    if args.receipts is not None and (args.phase not in {"pool", "select"} or not args.receipts.is_dir()):
        parser.error("--receipts 須指向 pool 或 select 的本機收據目錄")
    with journal.exclusive(args.out):
        if args.phase == "seal":
            manifest = seal(args.out, args.config, args.cases)
            print(f"已封存 {manifest['experiment_id']}，規劃 {manifest['planned_calls']['total']} 次未執行呼叫。")
            return
        manifest, data = load(args.out)
        if args.phase == "dry-run":
            dry_run(args.out, manifest, data)
        elif args.phase == "pool":
            build_pools(args.out, manifest, data, args.receipts)
        elif args.phase == "select":
            select(args.out, manifest, data, args.receipts)
        elif args.phase == "review-export":
            pools = read_pools(args.out, manifest, data["cases"])["cases"] if (args.out / "pools.json").is_file() else None
            export_review(args.out, data["archives"], pools=pools)
        else:
            report(args.out, data["archives"], manifest, selection=load_selection(args.out, manifest, data))
        print(f"{args.phase} 完成，輸出位於 {args.out}。本次新增模型呼叫 0。")


if __name__ == "__main__":
    main()
