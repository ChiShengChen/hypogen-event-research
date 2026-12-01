"""Run the E5 paired selection pilot on 24 pre-specified financial events."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import signal
from threading import Event
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

from benchmarks import earnings_execution as journal
from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e1_report as grading
from benchmarks import hypothesis_improvement_e4 as formula
from benchmarks import hypothesis_improvement_live as runner
from benchmarks import hypothesis_improvement_review as review
from benchmarks import hypothesis_improvement_selection as selector
from benchmarks.v9_equal import digest
from research_app.research import company_key


DOCS = e1.REPO / "docs/experiments/hypothesis-improvement"
CASES = DOCS / "e5-confirmation/case-input.json"
OUT = Path("output/hypothesis-improvement-e5")
METHODS = ("round_robin", "generic_rank", "overlap")
LABELS = {"round_robin": "S0 固定順位", "generic_rank": "S1 模型排序", "overlap": "集合效用與重疊"}
SPACING = 152


def prior_issuers():
    prior = e1.read(DOCS / "e1-pilot/case-input.json")
    legacy = [row for name in ("linkage-depth", "linkage-rank")
              for row in e1.read(DOCS.parent.parent / name / "cases.json").values()]
    return {company_key(row["issuer"]) for row in (*prior, *legacy)}


def source_key(url):
    parts = urlsplit(url)
    return parts.netloc.lower().removeprefix("www."), parts.path.rstrip("/")


def prior_sources():
    docs = DOCS.parent.parent
    archives = [e1.read(docs / name / "cases.json") for name in ("v9-equal", "linkage-depth", "linkage-rank")]
    rows = [row for archive in archives for row in archive.values()]
    rows.append(e1.read(docs / "v9-equal-probe/probe.json")["case"])
    rows.extend(e1.read(DOCS / "e1-pilot/case-input.json"))
    return {source_key(doc["source"]) for row in rows for doc in row["event"]["documents"]}


def implementation():
    files = (Path(__file__), Path(formula.__file__), Path(runner.__file__), Path(grading.__file__))
    return {str(path.relative_to(e1.REPO)): e1.file_hash(path) for path in files}


def seal(root, source):
    if (root / "manifest.json").exists():
        raise ValueError("輸出目錄已有 E5 封存")
    specs = e1.read(source)
    expected_ids = [f"E5-{index:02d}" for index in range(1, 25)]
    if [row["case_id"] for row in specs] != expected_ids or any(type(row["positive"]) is not bool for row in specs):
        raise ValueError("E5 需要依分派順序封存 24 個案例")
    issuers = {company_key(row["issuer"]) for row in specs}
    if (len(issuers) != 24 or issuers & prior_issuers()
            or len({row["event_family"] for row in specs}) != 24
            or sum(row["positive"] for row in specs) != 16):
        raise ValueError("E5 需要 24 個獨立發行人和事件，分成 16 正例及 8 負例")
    config = e1.load_config(e1.DEFAULT_CONFIG) | {
        "experiment_id": "hypothesis-improvement-e5", "selectors": list(METHODS),
        "confirmation_pilot": True, "confirm_config_frozen": True, "lambda": formula.LAMBDA,
        "start_spacing_seconds": SPACING, "workers": 1,
        "review_contract": "two independent analyst ballots; independent adjudication of disagreements",
        "primary_comparison": "overlap versus round_robin with generic_rank as model comparator",
        "primary_metric": "supported_principal_hit_at_3",
    }
    cases, requests = {}, {}
    used_sources = prior_sources()
    for row in specs:
        ident = row["case_id"]
        if not row["reference_for_review"].strip() or not row["topic"].strip():
            raise ValueError(f"{ident} 尚缺預先裁定依據或類型")
        sources = {source_key(doc["source"]) for doc in row["event"]["documents"]}
        if sources & used_sources:
            raise ValueError(f"{ident} 重複使用舊評測或本批其他事件的來源")
        used_sources.update(sources)
        case, request = e1.capture_case(row, config, external=True)
        if row["reference_for_review"] in request["prompt"]:
            raise ValueError(f"{ident} 的參考判定進入模型輸入")
        cases[ident], requests[ident] = case | {"split": "confirmation_pilot"}, request
    seal_id = uuid4().hex
    assignments = {}
    for case_id in cases:
        for replicate in range(1, config["pool_generations"] + 1):
            trial_id = f"{case_id}-g{replicate}"
            assignments[trial_id] = {"trial_id": trial_id, "case_id": case_id, "replicate": replicate,
                                     "attempt_id": f"{seal_id}-{trial_id}-1",
                                     "request_sha256": requests[case_id]["request_sha256"]}
    artifacts = dict(zip(e1.ARTIFACTS, (config, cases, [], requests, assignments)))
    manifest = {
        "experiment_id": config["experiment_id"], "seal_id": seal_id, "sealed_at": journal.now(),
        "git_sha": e1.git("rev-parse", "HEAD"), "code_sha256": e1.code_hashes(), "e5_code_sha256": implementation(),
        "dataset": "confirmation_pilot", "source_file_sha256": e1.file_hash(source),
        "settings": config, "artifacts": {key: digest(value) for key, value in artifacts.items()},
        "planned_calls": {"generation": len(assignments), "selection": len(cases), "total": len(assignments) + len(cases)},
    }
    for key, value in artifacts.items():
        journal.atomic(root / f"{key}.json", value)
    journal.atomic(root / "manifest.json", manifest)
    return manifest


def load(root):
    manifest, data = e1.load(root)
    if manifest["dataset"] != "confirmation_pilot" or manifest["e5_code_sha256"] != implementation():
        raise ValueError("E5 執行器需符合封存版本")
    return manifest, data


def generation_jobs(data):
    return [
        (trial["case_id"], f"g{trial['replicate']}", data["generation-requests"][trial["case_id"]],
         {key: trial[key] for key in ("trial_id", "attempt_id", "request_sha256")})
        for trial in data["assignments"].values()
    ]


def selection_jobs(manifest, data, pools):
    config = data["config"]
    cases, jobs = {}, []
    for index, (case_id, case) in enumerate(data["cases"].items()):
        frozen = pools["cases"][case_id]
        pool = frozen["pool"]
        methods = {key: {"status": "incomplete_pool", "selected_ids": []} for key in METHODS}
        cases[case_id] = {"issuer": case["issuer"], "positive": case["positive"],
                          "pool_sha256": pool["pool_sha256"] if pool is not None else None, "methods": methods}
        if pool is None:
            continue
        ranked = formula.rank_pool(pool, frozen["context"]["evidence"])["methods"]
        methods.update(round_robin=ranked["s0"], overlap=ranked["overlap"],
                       generic_rank={"status": "awaiting_receipt", "selected_ids": []})
        request = selector.requests_for(pool, frozen["context"], balance_index=index, model=config["model"],
                                        reasoning_effort=config["reasoning_effort"],
                                        timeout_seconds=config["per_call_timeout_seconds"])["generic_rank"]
        binding = {key: request[key] for key in ("request_sha256", "pool_sha256")}
        jobs.append((case_id, "generic_rank", request,
                     binding | {"attempt_id": e1.selector_attempt_id(manifest, case_id, "generic_rank")}))
    return cases, jobs


def resolve_selection(root, manifest, pools, cases, jobs, incoming=None):
    for case_id, method, request, binding in jobs:
        name = f"{case_id}-{method}.json"
        path = root / "receipts" / "selection" / name
        pool = pools["cases"][case_id]["pool"]
        attempt_id = binding["attempt_id"]
        receipt = e1.saved_receipt(path, incoming / name if incoming else None,
                                   lambda row: e1.selector_result(pool, request, row, attempt_id))
        if receipt:
            cases[case_id]["methods"][method] = e1.selector_result(pool, request, receipt, attempt_id)
    value = {"manifest_sha256": digest(manifest), "pools_sha256": digest(pools), "cases": cases}
    journal.atomic(root / "selection.json", value)
    return value


def run(root, manifest, data, stop):
    generation_root, selector_root = root / "generation", root / "selectors"
    traces = (generation_root, selector_root)
    for stage in traces:
        stage.mkdir(exist_ok=True)
    last = max((datetime.fromisoformat(row["started_at"])
                for stage in traces for path in (stage / "calls").glob("*.json")
                if (row := e1.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    delay = max(0, SPACING - (datetime.now(timezone.utc) - last).total_seconds())
    pacing = {"spacing": SPACING, "next_start": monotonic() + delay}
    capacity = Event()
    config = data["config"]
    generated, exports = runner.dispatch(generation_root, generation_jobs(data), config, 1, stop, capacity,
                                         True, traces, pacing)
    pools = e1.build_pools(root, manifest, data, exports)
    cases, models = selection_jobs(manifest, data, pools)
    journal.atomic(root / "selector-requests.json", {ident: request for ident, _, request, _ in models})
    selected, exports = runner.dispatch(selector_root, models, config, 1, stop, capacity, True, traces, pacing)
    resolve_selection(root, manifest, pools, cases, models, exports)
    status = {"manifest_sha256": digest(manifest), "model": config["model"],
              "generation": runner.rollup(generated), "selection": runner.rollup(selected),
              "planned_calls": manifest["planned_calls"], "stopped_on_capacity": capacity.is_set(),
              "interrupted": stop.is_set()}
    journal.atomic(root / "execution.json", status)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=("seal", "run", "replay"))
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(args.out):
        if args.phase == "seal":
            manifest = seal(args.out, args.cases)
            print(f"已封存 24 案與 {manifest['planned_calls']['total']} 次模型呼叫上限。")
            return
        manifest, data = load(args.out)
        if args.phase == "run":
            status = run(args.out.resolve(), manifest, data, stop)
            print(f"模型生成 {status['generation']['started']} 次，模型排序 {status['selection']['started']} 次。")
        else:
            pools = e1.build_pools(args.out, manifest, data)
            cases, jobs = selection_jobs(manifest, data, pools)
            resolve_selection(args.out, manifest, pools, cases, jobs)
            print("E5 離線重播完成。新增模型呼叫 0 次。")


if __name__ == "__main__":
    main()
