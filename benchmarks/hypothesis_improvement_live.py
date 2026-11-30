"""Execute the sealed E1 development pilot with Codex CLI."""

import argparse
from collections import Counter, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import signal
from threading import Event
from time import monotonic

from benchmarks import hypothesis_improvement as offline
from benchmarks import v9_equal as equal


journal = equal.journal


def execute_stage(root, jobs, config, workers, stop, capacity, pacing, *, cooled_down=False):
    timeout = config["per_call_timeout_seconds"]
    deadline = monotonic() + journal.budget(len(jobs), workers, timeout) + len(jobs) * pacing["spacing"]
    pending, results = [], {}
    for case_id, arm, request, binding in jobs:
        job = equal.queue_job(root, case_id, arm)
        state = journal.restore(root, job)
        pending.append((case_id, arm, request, binding, job, state))
        results[case_id, arm] = state
        if not cooled_down and state.get("reason") in equal.AVAILABILITY_ERRORS:
            capacity.set()

    def invoke(item):
        _, _, request, _, job, _ = item
        body = {name: value for name, value in request.items() if name != "request_sha256"}
        return equal.attempt(
            root, job, None, body, stop, deadline, timeout, model=config["model"],
            transform=lambda _arm, _case, answer: {"response": answer},
        )

    queued = deque(item for item in pending if item[-1]["status"] == "queued")
    with ThreadPoolExecutor(max_workers=workers) as executor:
        running = {}
        while True:
            while queued and len(running) < workers and not stop.is_set() and not capacity.is_set():
                delay = pacing["next_start"] - monotonic()
                if delay > 0:
                    if running:
                        break
                    stop.wait(min(delay, 60))
                    continue
                item = queued.popleft()
                pacing["next_start"] = monotonic() + pacing["spacing"]
                running[executor.submit(invoke, item)] = item
            if not running:
                break
            finished, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in finished:
                case_id, arm, _, _, _, _ = running.pop(future)
                row = results[case_id, arm] = future.result()
                print(f"{case_id} {arm} {row['status']} {row.get('reason') or ''}", flush=True)
                if row.get("reason") in equal.AVAILABILITY_ERRORS:
                    capacity.set()

    exports = root / "exports"
    exports.mkdir(exist_ok=True)
    for case_id, arm, _, binding, _, _ in pending:
        row = results[case_id, arm]
        if row["status"] == "queued":
            continue
        if row["request_sha256"] != binding["request_sha256"]:
            raise ValueError(f"CLI 收據和封存請求不一致 {case_id} {arm}")
        trace = journal.receipt(root, case_id, arm)
        payload = binding | {"execution": "codex_cli", **{
            name: row[name] for name in ("status", "reason", "error", "response", "usage", "elapsed_seconds")
            if name in row
        }}
        journal.atomic(exports / trace.name, payload)
    return results, exports


def availability_gate(trace_roots):
    deadlines = []
    for root in trace_roots:
        for receipt in (root / "calls").glob("*.json"):
            row = offline.read(receipt)
            if row.get("reason") not in equal.AVAILABILITY_ERRORS:
                continue
            stderr = root / "jobs" / receipt.stem / "stderr.log"
            if not stderr.is_file():
                return None
            delays = re.findall(r"retrying sampling request \(.*? in ([0-9.]+)s\)", stderr.read_text(errors="replace"))
            if not delays:
                return None
            deadlines.append(datetime.fromisoformat(row["finished_at"]) + timedelta(seconds=max(map(float, delays)) + 2))
    return max(deadlines, default=datetime.min.replace(tzinfo=timezone.utc))


def dispatch(root, jobs, config, workers, stop, capacity, recover, trace_roots, pacing):
    while True:
        if recover:
            retry_after = availability_gate(trace_roots)
            if retry_after is None:
                capacity.set()
            else:
                remaining = (retry_after - datetime.now(timezone.utc)).total_seconds()
                if remaining > 0:
                    print(f"等待 CLI 冷卻至 {retry_after.isoformat()}", flush=True)
                while remaining > 0 and not stop.wait(min(remaining, 60)):
                    remaining = (retry_after - datetime.now(timezone.utc)).total_seconds()
                if not stop.is_set():
                    capacity.clear()
        result, exports = execute_stage(root, jobs, config, workers, stop, capacity, pacing, cooled_down=recover)
        pending = any(row["status"] == "queued" for row in result.values())
        if not (recover and capacity.is_set() and pending and not stop.is_set() and availability_gate(trace_roots)):
            return result, exports


def rollup(results):
    states = Counter(row["status"] for row in results.values())
    usage = [row["usage"] for row in results.values() if row.get("usage")]
    return {"assigned": len(results), "started": len(results) - states["queued"], "statuses": dict(states),
            "usage_observed": len(usage), "usage": {key: sum(item.get(key, 0) for item in usage) for key in journal.USAGE}}


def run(root, workers, stop, recover, spacing):
    manifest, data = offline.load(root)
    config = data["config"]
    if manifest["dataset"] != "external_dev" or config["reasoning_effort"] != equal.hypothesis.EFFORT:
        raise ValueError("執行器需要新開發集及封存指定的 CLI 推理模式")
    policy_file = root / "execution-policy.json"
    policy = {"runner_sha256": offline.file_hash(Path(__file__)), "manifest_sha256": equal.digest(manifest),
              "workers": workers, "max_attempts_per_call": 1, "stop_on_availability_error": True,
              "planned_calls": manifest["planned_calls"]}
    if policy_file.exists():
        original = offline.read(policy_file)
        if original != policy and (not recover or workers > original["workers"] or any(
            original.get(key) != value for key, value in policy.items() if key not in {"runner_sha256", "workers"}
        )):
            raise ValueError("執行設定與原帳本不符")
        if recover:
            recovery = {"original_policy_sha256": equal.digest(original), "runner_sha256": policy["runner_sha256"],
                        "recovery": "use CLI-reported cooldown; resume unstarted attempts only",
                        "workers": workers, "minimum_start_spacing_seconds": spacing}
            path = root / (f"recovery-paced-{spacing}-policy.json" if spacing else "recovery-policy.json")
            if path.exists() and offline.read(path) != recovery:
                raise ValueError("恢復執行設定與原帳本不符")
            journal.atomic(path, recovery)
    else:
        journal.atomic(policy_file, policy)
    capacity = Event()
    generation_root, selection_root = root / "generation", root / "selectors"
    trace_roots = (generation_root, selection_root)
    last_start = max(
        (datetime.fromisoformat(row["started_at"]) for stage in trace_roots for path in (stage / "calls").glob("*.json")
         if (row := offline.read(path)).get("started_at")),
        default=datetime.min.replace(tzinfo=timezone.utc),
    )
    pacing = {"spacing": spacing,
              "next_start": monotonic() + max(0, spacing - (datetime.now(timezone.utc) - last_start).total_seconds())}
    drafts = [
        (row["case_id"], f"g{row['replicate']}", data["generation-requests"][row["case_id"]],
         {key: row[key] for key in ("trial_id", "attempt_id", "request_sha256")})
        for row in data["assignments"].values()
    ]
    # Interleave the 12 issuers before moving to the next replicate.
    drafts.sort(key=lambda item: item[1])
    generated, generation_exports = dispatch(
        generation_root, drafts, config, workers, stop, capacity, recover, trace_roots, pacing,
    )
    pools = offline.build_pools(root, manifest, data, generation_exports)
    offline.select(root, manifest, data)

    ranked = []
    for index, (case_id, requests) in enumerate(offline.read(root / "selector-requests.json").items()):
        for arm in (offline.METHODS[1:] if index % 2 == 0 else reversed(offline.METHODS[1:])):
            request = requests[arm]
            ranked.append((case_id, arm, request, {
                "attempt_id": offline.selector_attempt_id(manifest, case_id, arm),
                "pool_sha256": request["pool_sha256"], "request_sha256": request["request_sha256"],
            }))
    selection_root.mkdir(exist_ok=True)
    chosen, selection_exports = dispatch(
        selection_root, ranked, config, workers, stop, capacity, recover, trace_roots, pacing,
    )
    selection = offline.select(root, manifest, data, selection_exports)
    queued = any(row["status"] == "queued" for row in (*generated.values(), *chosen.values()))
    offline.export_review(root, data["archives"], pools=None if queued else pools["cases"])
    offline.report(root, data["archives"], manifest, selection=selection)

    results = {
        "generation": rollup(generated), "selection": rollup(chosen),
        "planned_selection_trials": manifest["planned_calls"]["selection"],
        "stopped_on_capacity": capacity.is_set(), "interrupted": stop.is_set(),
        "observed_at": journal.now(), "model": config["model"],
        "generation_ledger": [trial for case in pools["cases"].values() for trial in case["trials"]],
        "selection_ledger": selection["ledger"],
    }
    journal.atomic(root / "e1-execution.json", results)
    print(f"E1 收據已保存。生成 {results['generation']['started']} 次，選擇 {results['selection']['started']} 次。", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=4, choices=range(1, 5))
    parser.add_argument("--resume-after-cooldown", action="store_true")
    parser.add_argument("--minimum-start-spacing", type=int, default=0, metavar="SECONDS")
    args = parser.parse_args()
    if args.minimum_start_spacing < 0 or (args.minimum_start_spacing and not args.resume_after_cooldown):
        parser.error("派發間隔須為非負整數，並使用 --resume-after-cooldown")
    root = args.out.resolve()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(root):
        run(root, args.workers, stop, args.resume_after_cooldown, args.minimum_start_spacing)


if __name__ == "__main__":
    main()
