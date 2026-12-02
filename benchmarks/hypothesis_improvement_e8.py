"""Run the independent confirmation of E7 on new issuer-event pairs."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
from secrets import token_hex
import signal
from threading import Event
from time import monotonic

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e5 as e5
from benchmarks import hypothesis_improvement_e6 as e6
from benchmarks import hypothesis_improvement_e6_main as first_draft
from benchmarks import hypothesis_improvement_e7 as e7
from benchmarks import hypothesis_improvement_live as runner
from benchmarks.v9_equal import digest, hypothesis, journal
from research_app.research import company_key


DOCS = e5.DOCS / "e8-confirmation"
CASES = DOCS / "case-input.json"
PROTOCOL = DOCS / "protocol.md"
OUT = Path("output/hypothesis-improvement-e8")
ARMS = first_draft.METHODS


def implementation():
    modules = (e5, e6, first_draft, e7, e7.formula, runner)
    paths = (Path(__file__), *(Path(module.__file__) for module in modules))
    return e1.code_hashes() | {str(path.relative_to(e1.REPO)): e1.file_hash(path) for path in paths}


def capture(source):
    specs = e1.read(source)
    ids = [f"E8-{index:02d}" for index in range(1, 25)]
    if [row["case_id"] for row in specs] != ids or any(type(row["positive"]) is not bool for row in specs):
        raise ValueError("E8 需要依派發順序封存 24 個案例")
    old = e1.read(e5.CASES)
    prior_issuers = e5.prior_issuers() | {company_key(row["issuer"]) for row in old}
    families = {row["event_family"] for row in specs}
    if (len({company_key(row["issuer"]) for row in specs} - prior_issuers) != 24
            or len(families - {row["event_family"] for row in old}) != 24
            or sum(row["positive"] for row in specs) != 16):
        raise ValueError("E8 需要 24 個獨立的發行人與事件家族，分成 16 正例及 8 負例")
    config = e1.load_config(e1.DEFAULT_CONFIG)
    if config["reasoning_effort"] != hypothesis.EFFORT:
        raise ValueError("封存推理強度與實際 CLI 啟動參數不符")
    used_sources = e5.prior_sources() | {e5.source_key(doc["source"]) for row in old for doc in row["event"]["documents"]}
    cases, requests = {}, {}
    for row in specs:
        ident = row["case_id"]
        if not row["reference_for_review"].strip() or not row["event_family"].strip():
            raise ValueError(f"{ident} 缺事件家族或參考裁定")
        sources = {e5.source_key(doc["source"]) for doc in row["event"]["documents"]}
        if sources & used_sources:
            raise ValueError(f"{ident} 重用了舊來源或本批其他事件來源")
        used_sources.update(sources)
        case, request = e1.capture_case(row, config, external=True)
        cases[ident] = case | {"split": "independent_confirmation"}
        requests[ident] = {"hypogen": request, "astra": e6.direct_request(request, case["context"])}
        if any(row["reference_for_review"] in body["prompt"] for body in requests[ident].values()):
            raise ValueError(f"{ident} 的參考裁定進入生成請求")
    settings = {key: config[key] for key in ("model", "reasoning_effort", "search_mode", "per_call_timeout_seconds")}
    return cases, requests, settings


def seal(root, source):
    if (root / "manifest.json").exists() or (root / "generation").exists():
        raise ValueError("輸出目錄已有 E8 封存或生成收據")
    cases, requests, settings = capture(source)
    manifest = {"experiment_id": "hypothesis-improvement-e8", "sealed_at": journal.now(),
                "base_commit": e1.git("rev-parse", "HEAD"), "code_sha256": implementation(),
                "source_file_sha256": e1.file_hash(source), "protocol_sha256": e1.file_hash(PROTOCOL),
                "cases_sha256": digest(cases), "requests_sha256": digest(requests), "review_salt": token_hex(32),
                "planned_calls": len(cases) * len(ARMS), "settings": settings,
                "minimum_start_spacing_seconds": e5.SPACING, "workers": 1,
                "methods": list(e7.LABELS), "maximum_selected": e7.MAX_SELECTED,
                "field_order": list(e7.FIELD_ORDER), "overlap_lambda": e7.formula.LAMBDA,
                "review_contract": "two independent human analysts; independent third ballot for disputed cards"}
    journal.atomic(root / "cases.json", cases)
    journal.atomic(root / "requests.json", requests)
    journal.atomic(root / "manifest.json", manifest)
    return manifest


def load(root):
    manifest, cases, requests = (e1.read(root / f"{key}.json") for key in ("manifest", "cases", "requests"))
    if (manifest["experiment_id"] != "hypothesis-improvement-e8"
            or manifest["code_sha256"] != implementation() or manifest["protocol_sha256"] != e1.file_hash(PROTOCOL)
            or manifest["cases_sha256"] != digest(cases) or manifest["requests_sha256"] != digest(requests)):
        raise ValueError("封存的 E8 程式、契約、資料或請求已變動")
    return manifest, cases, requests


def jobs(requests):
    for index, (ident, inputs) in enumerate(requests.items()):
        for arm in ARMS if index % 2 == 0 else reversed(ARMS):
            request = inputs[arm]
            yield ident, arm, request, {"request_sha256": request["request_sha256"]}


def run(root, manifest, requests, stop):
    attempts = root / "generation"
    attempts.mkdir(exist_ok=True)
    latest = max((datetime.fromisoformat(row["started_at"])
                  for path in (attempts / "calls").glob("*.json")
                  if (row := e1.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    spacing = manifest["minimum_start_spacing_seconds"]
    pacing = {"spacing": spacing,
              "next_start": monotonic() + max(0, spacing - (datetime.now(timezone.utc) - latest).total_seconds())}
    capacity = Event()
    states, _ = runner.dispatch(attempts, list(jobs(requests)), manifest["settings"], manifest["workers"],
                                stop, capacity, True, (attempts,), pacing)
    status = {"manifest_sha256": digest(manifest), **runner.rollup(states), "interrupted": stop.is_set(),
              "stopped_on_capacity": capacity.is_set()}
    journal.atomic(root / "execution.json", status)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("seal", "run"), required=True)
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(args.out):
        if args.phase == "seal":
            manifest = seal(args.out, args.cases)
            print(f"E8 已封存 24 案，生成呼叫上限 {manifest['planned_calls']} 次。")
        else:
            manifest, _, requests = load(args.out)
            status = run(args.out.resolve(), manifest, requests, stop)
            print(f"E8 已派發 {status['started']} 次，完成 {status['statuses'].get('completed', 0)} 次。")


if __name__ == "__main__":
    main()
