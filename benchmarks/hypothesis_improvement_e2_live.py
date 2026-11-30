"""Run only the previously sealed E2b single-call pairs through Codex CLI."""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from benchmarks import hypothesis_improvement as e1
from benchmarks import hypothesis_improvement_e2 as e2
from benchmarks import hypothesis_improvement_live as live
from benchmarks import v9_equal as runner


ARMS = ("G0", "G1")


def load_requests(root):
    manifest = e1.read(root / "manifest.json")
    requests = e1.read(root / "requests.json")
    if (manifest["runner_sha256"] != e1.file_hash(Path(e2.__file__))
            or runner.digest(requests) != manifest["requests_sha256"]
            or list(requests) != manifest["case_ids"]
            or manifest["maximum_planned_model_calls"] != len(requests) * len(ARMS)
            or manifest["search_mode"] != "off" or manifest["calls_per_arm_per_case"] != 1
            or manifest["reasoning_effort"] != runner.hypothesis.EFFORT):
        raise ValueError("E2b 封存的請求或執行設定不符")
    jobs = []
    for index, (case, arms) in enumerate(requests.items()):
        if set(arms) != set(ARMS):
            raise ValueError(f"{case} 缺 E2b 配對請求")
        for arm in (ARMS if index % 2 == 0 else reversed(ARMS)):
            request = arms[arm]
            binding = {"case_id": case, "arm": arm, "request_sha256": request["request_sha256"]}
            if any(request[key] != value for key, value in binding.items()) or request["request_sha256"] != runner.digest(
                {key: value for key, value in request.items() if key != "request_sha256"}
            ) or any(request[key] != manifest[key] for key in ("model", "reasoning_effort", "search_mode",
                                                            "per_call_timeout_seconds")):
                raise ValueError(f"{case} {arm} 的請求雜湊或執行設定不符")
            jobs.append((case, arm, request, binding))
    return manifest, jobs


def run(root, stop, spacing):
    manifest, jobs = load_requests(root)
    generation = root / "generation"
    policy = {"manifest_sha256": runner.digest(manifest), "live_runner_sha256": e1.file_hash(Path(__file__)),
              "dispatch_sha256": e1.file_hash(Path(live.__file__)), "workers": 1, "maximum_attempts_per_job": 1,
              "minimum_start_spacing_seconds": spacing, "resume_only_unstarted_calls": True,
              "cooldown_source": "Codex CLI", "dispatch_order": [[case, arm] for case, arm, _, _ in jobs]}
    saved = root / "execution-policy.json"
    if saved.is_file() and e1.read(saved) != policy:
        raise ValueError("E2b 執行政策已封存")
    runner.journal.atomic(saved, policy)
    last_start = max((datetime.fromisoformat(row["started_at"]) for path in (generation / "calls").glob("*.json")
                      if (row := e1.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    remaining = max(0, spacing - (datetime.now(timezone.utc) - last_start).total_seconds())
    pacing = {"spacing": spacing, "next_start": monotonic() + remaining}
    capacity = Event()
    results, _ = live.dispatch(generation, jobs, manifest, 1, stop, capacity, True, (generation,), pacing)
    summary = {
        "manifest_sha256": runner.digest(manifest), "policy_sha256": runner.digest(policy), "model": manifest["model"],
        "generation": live.rollup(results), "stopped_on_capacity": capacity.is_set(), "interrupted": stop.is_set(),
        "trials": [{key: value for key, value in row.items() if key != "response"} for row in results.values()],
    }
    runner.journal.atomic(root / "execution.json", summary)
    print(f"E2b 收據已保存，已啟動 {summary['generation']['started']}/{len(jobs)} 次。", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=e2.OUT)
    parser.add_argument("--minimum-start-spacing", type=int, default=152)
    args = parser.parse_args()
    if args.minimum_start_spacing < 0:
        parser.error("派發間隔須為非負整數")
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with runner.journal.exclusive(args.out):
        run(args.out.resolve(), stop, args.minimum_start_spacing)


if __name__ == "__main__":
    main()
