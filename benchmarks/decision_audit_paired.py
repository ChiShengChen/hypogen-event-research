"""Paired, sealed development replay of Q1 versus bounded decision-audit guidance.

The production default is not changed. Both arms reuse the existing E3 Q1 policy,
schema, evidence simulator and scorer. Run from the repository root.
"""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import signal
from threading import Event
from time import monotonic

from benchmarks import hypothesis_evidence_e3 as env
from benchmarks import hypothesis_evidence_e3_live as baseline
from benchmarks import v9_equal as runner


ARMS = ("before", "after")
TIMEOUT = 200
WORKERS = 2
OUT = Path("output/decision-audit-paired")
FIXTURES = (
    Path("docs/experiments/hypothesis-improvement/e3-fixtures.json"),
    Path("docs/experiments/hypothesis-improvement/e3-archival-cases.json"),
)
AUDIT_DELTA = (
    " Before choosing or revising a recommendation, audit its essential claim against the visible evidence. "
    "Separate what the evidence establishes from what remains assumed; practical feasibility or a compelling "
    "story is not evidence that the claim is true. Consider the strongest ordinary alternative and the "
    "smallest comparable check that could change the recommendation. When choosing a check, briefly state "
    "which contrasting results would retain, narrow or withdraw the claim; do not give a check whose every "
    "outcome preserves the same conclusion. After new evidence arrives, keep the supported part, revise only "
    "the contradicted or overbroad part, and explain the evidence-backed change concisely in the existing "
    "reason fields. Absence of evidence is not contrary evidence. Do not downgrade a supported claim merely "
    "to demonstrate revision, and do not reject all candidates because one detail is unresolved. Do not "
    "repeat an answered check. Preserve the existing output schema and all original hypothesis IDs."
)
INSTRUCTIONS = {"before": baseline.RUBRIC, "after": baseline.RUBRIC + AUDIT_DELTA}


def read(path):
    return runner.hypothesis.read(path)


def code_hashes():
    paths = (Path(__file__), Path(env.__file__), Path(baseline.__file__), Path(runner.__file__),
             Path(runner.journal.__file__))
    return {str(path.resolve().relative_to(Path.cwd())): runner.digest(path.read_text()) for path in paths}


def seal(root, transport="cli"):
    root.mkdir(parents=True, exist_ok=True)
    cases = [env.Case.model_validate(row) for path in FIXTURES for row in read(path)["cases"]]
    if len(cases) != 12 or len({case.id for case in cases}) != 12:
        raise ValueError("Expected all six synthetic and six archival E3 cases")
    groups = {track: sorted([case.model_dump(mode="json") for case in cases if case.track == track],
                            key=lambda case: case["id"]) for track in ("synthetic", "archival")}
    if any(len(rows) != 6 for rows in groups.values()):
        raise ValueError("Expected six cases per track")
    protocol = {
        "design": "exploratory development replay; not an independent holdout",
        "baseline": "existing E3 Q1 RUBRIC, BatchReply, preferred-action policy and simulator",
        "scope": "two-action evidence-access micro-cases; not full-document or academic-topic generation",
        "arms": list(ARMS), "case_ids": {track: [row["id"] for row in rows] for track, rows in groups.items()},
        "selection": "all cases from the two committed E3 files, sorted within each track",
        "transport": transport,
        "model": baseline.MODEL if transport == "cli" else "inherited session default; snapshot not exposed",
        "effort": runner.hypothesis.EFFORT if transport == "cli" else "inherited session default; not controlled",
        "max_actions_per_case": env.MAX_ACTIONS, "turns_per_arm_per_track": 3,
        "batch_size": 6, "max_generation_calls": 12, "max_review_calls": 0,
        "workers": WORKERS, "max_seconds_per_call": TIMEOUT if transport == "cli" else None,
        "search": "off", "tools": "disabled" if transport == "cli" else "only read own request and write own response permitted by task instruction",
        "token_telemetry": transport == "cli",
        "same_actual_token_use": False, "no_automatic_retries_or_repairs": True,
        "probability_estimates": "present in the unchanged baseline schema, never used to dispatch either arm",
        "primary": "all original hypotheses have reference status and required visible evidence after at most two actions",
        "secondary": ["false_exclusions", "unsupported_resolutions", "missed_resolution", "over_abstention",
                      "effective_checks", "actions", "invalid_actions", "tokens", "latency"],
        "exploratory_gate": "12 complete pairs; after exact resolutions > before; no increase in false exclusions, unsupported resolutions or over-abstention; does not authorize a default switch",
        "code_sha256": code_hashes(), "cases_sha256": runner.digest(groups),
        "instructions_sha256": runner.digest(INSTRUCTIONS),
        "schema_sha256": runner.digest(baseline.BatchReply.model_json_schema()),
    }
    old = read(root / "protocol.json")
    if old:
        if {key: value for key, value in old.items() if key != "sealed_at"} != protocol:
            raise ValueError("Sealed code, inputs or protocol changed; use a new output directory")
    else:
        if (root / "calls").exists():
            raise ValueError("Cannot seal over existing calls")
        runner.journal.atomic(root / "cases.json", groups)
        runner.journal.atomic(root / "instructions.json", INSTRUCTIONS)
        runner.journal.atomic(root / "protocol.json", protocol | {"sealed_at": runner.journal.now()})
    if read(root / "cases.json") != groups or read(root / "instructions.json") != INSTRUCTIONS:
        raise ValueError("Sealed artifacts differ")
    return groups


def initial_packets(groups):
    return {track: [baseline.packet(env.Replay(env.Case.model_validate(row)), []) for row in rows]
            for track, rows in groups.items()}


def file_attempt(root, job, request, transform):
    """Consume a separately dispatched isolated agent's answer; never simulate inference."""
    state = read(job / "state.json")
    request_hash = runner.digest(request)
    existing = read(job / "request.json")
    if existing and runner.digest(existing) != request_hash:
        raise ValueError("Agent request changed")
    if state.get("status") == "completed":
        if state.get("request_sha256") != request_hash:
            raise ValueError("Cached agent request changed")
        return state
    runner.journal.atomic(job / "request.json", request)
    answer = job / "answer.json"
    if not answer.exists():
        return state | {"status": "awaiting_external_response", "request_sha256": request_hash}
    meta = read(job / "agent.json")
    if meta.get("request_sha256") != request_hash or not meta.get("agent_id"):
        raise ValueError("Missing isolated-agent dispatch receipt")
    response = read(answer)
    payload = transform(state["call"], {}, response)
    completed = state | payload | {"status": "completed", "request_sha256": request_hash,
                                   "transport": "isolated_agent_files", "usage": None,
                                   "elapsed_seconds": None, "agent_receipt": meta}
    runner.journal.atomic(job / "state.json", completed)
    runner.journal.atomic(root / "calls" / f"{state['case']}-{state['call']}.json", completed)
    return completed


def run_track_arm(root, track, arm, rows, stop, transport="cli"):
    cases = [env.Case.model_validate(row) for row in rows]
    sessions = {case.id: env.Replay(case) for case in cases}
    traces = {case.id: [] for case in cases}
    final = None
    invalid_actions = Counter()
    for turn in range(3):
        inputs = [baseline.packet(sessions[case.id], traces[case.id], final=turn == 2) for case in cases]
        request = runner.make_request(baseline.BatchReply, INSTRUCTIONS[arm], {"cases": inputs})
        label = f"{arm}-r{turn}"
        job = runner.queue_job(root, track, label)

        def transform(_arm, _case, response):
            baseline.interpret(response, inputs)
            return {"response": response}

        call = (file_attempt(root, job, request, transform) if transport == "agent-files" else
                runner.attempt(root, job, {}, request, stop, monotonic() + TIMEOUT + 30, TIMEOUT,
                               transform=transform, model=baseline.MODEL))
        if call.get("request_sha256") and call["request_sha256"] != runner.digest(request):
            raise ValueError("Replayed request hash differs")
        print(f"{track}/{label}: {call['status']} {call.get('reason', '')}", flush=True)
        if call["status"] != "completed":
            if call.get("reason") in {"model_capacity", "rate_limit", "usage_limit"}:
                stop.set()
            runner.journal.atomic(root / f"{track}-{arm}-partial.json", {"traces": traces, "incomplete_call": call})
            return None
        replies = baseline.interpret(call["response"], inputs)
        if turn == 2:
            final = replies
            for case in cases:
                invalid_actions[case.id] += replies[case.id].preferred_action != "stop"
            break
        for view in inputs:
            ident = view["case_id"]
            legal = {row["id"] for row in view["action_options"]} | {"stop"}
            invalid_actions[ident] += replies[ident].preferred_action not in legal
            traces[ident].append(baseline.step_session(sessions[ident], "Q1", view["action_options"], replies[ident]))
        runner.journal.atomic(root / f"{track}-{arm}-partial.json", {"traces": traces})

    results = {}
    for case in cases:
        ident = case.id
        session = sessions[ident]
        reply = final[ident]
        findings = {row.hypothesis_id: row for row in reply.conclusions}
        scored = env.score(case, findings, session.known)
        required = {eid for finding in case.reference.values() for eid in finding.evidence_ids}
        results[ident] = {
            "track": track, "question": case.question, "initial": env.Replay(case).view(),
            "steps": traces[ident], "final": reply.model_dump(mode="json"), "score": scored,
            "actions_used": session.actions_used,
            "effective_checks": sum(bool(required & set(step["receipt"]["new_evidence_ids"])) for step in traces[ident]),
            "invalid_actions": invalid_actions[ident],
            "missed_resolution": sum(finding.status == "unresolved" and case.reference[key].status != "unresolved"
                                      for key, finding in findings.items()),
            "over_abstention": sum(finding.status == "unresolved" and case.reference[key].status != "unresolved"
                                   and set(case.reference[key].evidence_ids) <= set(session.known)
                                   for key, finding in findings.items()),
        }
    runner.journal.atomic(root / f"{track}-{arm}-results.json", results)
    return results


def report(root):
    protocol = read(root / "protocol.json")
    by_arm = {arm: {key: row for track in ("synthetic", "archival")
                    for key, row in read(root / f"{track}-{arm}-results.json").items()} for arm in ARMS}
    paired = sorted(set(by_arm["before"]) & set(by_arm["after"]))
    calls = [read(path) for path in sorted((root / "calls").glob("*.json"))]
    metrics = {}
    for arm, all_rows in by_arm.items():
        rows = [all_rows[key] for key in paired]
        own_calls = [call for call in calls if call["call"].startswith(arm + "-")]
        usage = Counter()
        for call in own_calls:
            usage.update(call.get("usage") or {})
        metrics[arm] = {
            "complete_pairs": len(rows), "exact_resolutions": sum(row["score"]["correct_resolution_at_2"] for row in rows),
            "by_track": {track: {"complete": sum(row["track"] == track for row in rows),
                                  "exact": sum(row["score"]["correct_resolution_at_2"] for row in rows if row["track"] == track)}
                         for track in ("synthetic", "archival")},
            "false_exclusions": sum(row["score"]["false_exclusions"] for row in rows),
            "unsupported_resolutions": sum(h["unsupported_resolution"] for row in rows for h in row["score"]["hypotheses"].values()),
            "missed_resolution": sum(row["missed_resolution"] for row in rows),
            "over_abstention": sum(row["over_abstention"] for row in rows),
            "actions": sum(row["actions_used"] for row in rows),
            "effective_checks": sum(row["effective_checks"] for row in rows),
            "invalid_actions": sum(row["invalid_actions"] for row in rows),
            "calls_recorded": len(own_calls), "calls_completed": sum(call["status"] == "completed" for call in own_calls),
            "usage": dict(usage) if any(call.get("usage") is not None for call in own_calls) else None,
            "summed_observed_call_seconds": round(sum(call["elapsed_seconds"] for call in own_calls
                                                       if isinstance(call.get("elapsed_seconds"), (int, float))), 3)
                                             if any(isinstance(call.get("elapsed_seconds"), (int, float)) for call in own_calls) else None,
            "missing_latency_count": sum(not isinstance(call.get("elapsed_seconds"), (int, float)) for call in own_calls),
        }
    wins = [key for key in paired if by_arm["after"][key]["score"]["correct_resolution_at_2"]
            and not by_arm["before"][key]["score"]["correct_resolution_at_2"]]
    losses = [key for key in paired if by_arm["before"][key]["score"]["correct_resolution_at_2"]
              and not by_arm["after"][key]["score"]["correct_resolution_at_2"]]
    before, after = metrics["before"], metrics["after"]
    gate = (len(paired) == 12 and after["exact_resolutions"] > before["exact_resolutions"]
            and all(after[key] <= before[key] for key in ("false_exclusions", "unsupported_resolutions", "missed_resolution", "over_abstention", "invalid_actions"))
            and all(after["by_track"][track]["exact"] >= before["by_track"][track]["exact"] for track in ("synthetic", "archival")))
    summary = {"protocol": protocol, "metrics": metrics, "paired": {"wins": wins, "losses": losses,
               "ties": [key for key in paired if key not in wins + losses]}, "exploratory_gate_met": gate,
               "default_changed": False, "calls": [{key: call.get(key) for key in
                   ("case", "call", "status", "reason", "started_at", "elapsed_seconds", "usage", "request_sha256")}
                   for call in calls]}
    runner.journal.atomic(root / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--phase", choices=("seal", "run", "report"), required=True)
    parser.add_argument("--transport", choices=("cli", "agent-files"), default="cli")
    args = parser.parse_args()
    root = args.out.resolve()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with runner.journal.exclusive(root):
        groups = seal(root, args.transport)
        if args.phase == "seal":
            runner.journal.atomic(root / "initial-inputs.json", initial_packets(groups))
            print("Sealed 12 micro-cases, 2 arms, 12 maximum model calls; no inference yet.")
            return
        if args.phase == "run":
            with ThreadPoolExecutor(max_workers=WORKERS) as pool:
                jobs = [pool.submit(run_track_arm, root, track, arm, rows, stop, args.transport)
                        for track, rows in groups.items() for arm in ARMS]
                for job in as_completed(jobs):
                    job.result()
        summary = report(root)
        import json
        print(json.dumps({"metrics": summary["metrics"], "paired": summary["paired"],
                          "exploratory_gate_met": summary["exploratory_gate_met"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
