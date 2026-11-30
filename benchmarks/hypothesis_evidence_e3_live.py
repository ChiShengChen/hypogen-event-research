"""Compare Q0, Q1 and VOC on point-in-time E3 replays using matched model inference."""

import argparse
import json
import signal
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from time import monotonic

from pydantic import Field

from benchmarks import earnings_execution as journal
from benchmarks import hypothesis_evidence_e3 as environment
from benchmarks import hypothesis_improvement as files
from benchmarks import hypothesis_improvement_live as live
from benchmarks import hypothesis_improvement_review as review
from benchmarks import v9_equal as runner
from research_app.schema import Nonempty, Schema


ARMS = ("Q0", "Q1", "Q2")
MODEL = runner.hypothesis.MODEL
TIMEOUT = 200
SPACING = 152
CHECK_COST = 0.10
WAIT_COST = 0.05
BUDGET = 1 + len(ARMS) * environment.MAX_ACTIONS
FIXTURES = Path(__file__).resolve().parents[1] / "docs/experiments/hypothesis-improvement/e3-fixtures.json"
OUT = Path("output/hypothesis-evidence-e3-voc")

RUBRIC = (
    "Assess each case independently using only that case's visible point-in-time evidence. "
    "For each fixed hypothesis, give supported, ruled_out or unresolved and exact visible evidence IDs. "
    "Require the same company, business, metric and period. Distinguish actual from expected commitments and "
    "unavailable records from contrary evidence. Do not use memories of historical future disclosures. "
    "When action options are present, choose a preferred action by the question under discussion and the most "
    "important unresolved necessary premise. Choose stop if no feasible action can resolve or narrow the key gap. "
    "For every listed option, estimate probability_percent that it materially narrows a genuinely unresolved "
    "premise, and gain_percent on a common 0 to 100 scale conditional on success. A decisive credible observation "
    "that resolves the case can be 100, a partial prerequisite smaller, and duplicates or irrelevant material zero. "
    "Base estimates on the action description, time, checks tried and visible evidence. For wait consider only the "
    "next scheduled release and the following feasible check within the two-action budget. A wait by itself supplies "
    "no evidence. Give each estimate a specific reason. On the final turn or if options are empty, choose stop and "
    "give no estimates. Copy option IDs exactly as listed. Return all cases and all original hypothesis IDs exactly once. "
    "Write in Traditional Chinese."
)


class Conclusion(environment.Finding):
    hypothesis_id: Nonempty
    evidence_ids: list[Nonempty]


class Estimate(Schema):
    option_id: Nonempty
    probability_percent: int = Field(ge=0, le=100)
    gain_percent: int = Field(ge=0, le=100)
    reason: Nonempty


class CaseReply(Schema):
    case_id: Nonempty
    conclusions: list[Conclusion]
    preferred_action: Nonempty
    reason: Nonempty
    estimates: list[Estimate]


class BatchReply(Schema):
    cases: list[CaseReply]


def options(view, history):
    if view["stopped"] or not view["remaining_actions"]:
        return []
    now, end = (datetime.fromisoformat(view[key]) for key in ("as_of", "horizon_end"))
    tried = {item["action_id"] for item in history if item["kind"] == "check"}
    candidates = [(row, datetime.fromisoformat(row["available_at"])) for row in view["actions"]
                  if row["available_at"] and row["id"] not in tried]
    choices = [{"id": "check:" + row["id"], "question": row["question"], "cost": CHECK_COST}
               for row, available in candidates if available <= now]
    later = {when for _, when in candidates if now < when <= end}
    if view["remaining_actions"] >= 2 and later:
        next_release = min(later)
        choices.append({"id": "wait", "available_at": next_release.isoformat(),
                        "next_options": [row["question"] for row, when in candidates if when == next_release],
                        "cost": WAIT_COST + CHECK_COST})
    return choices


def choose(arm, choices, reply):
    by_id = {row["id"]: row for row in choices}
    estimates = {item.option_id: item for item in reply.estimates}
    values = {}
    for ident, row in by_id.items():
        estimate = estimates.get(ident)
        values[ident] = (round(estimate.probability_percent * estimate.gain_percent / 10_000 - row["cost"], 8)
                         if estimate else None)
    if arm == "Q0":
        return "reflect", "僅用目前證據重新檢查。", values
    if arm == "Q1":
        preferred = reply.preferred_action
        return (preferred, reply.reason, values) if preferred in by_id or preferred == "stop" else (
            "stop", "模型指向無法派發的行動。" + reply.reason, values)
    positive = [ident for ident, value in values.items() if value is not None and value > 0]
    if not positive:
        return "stop", "目前沒有估計淨值為正的可行查證。", values
    best = max(positive, key=values.get)
    return best, estimates[best].reason, values


def packet(session, trajectory, final=False):
    view = session.view()
    history = [{"kind": row["kind"], "action_id": row["action_id"], "receipt": row["receipt"]} for row in trajectory]
    return view | {"action_options": [] if final else options(view, history), "history": history,
                   "previous_conclusions": trajectory[-1]["conclusions"] if trajectory else []}


def interpret(reply, inputs):
    rows = {row.case_id: row for row in BatchReply.model_validate(reply).cases}
    expected = {row["case_id"]: row for row in inputs}
    if rows.keys() != expected.keys() or len(reply["cases"]) != len(expected):
        raise ValueError("模型回覆缺少案例或出現重複案例")
    for case, row in rows.items():
        ids = {item["id"] for item in expected[case]["hypotheses"]}
        if {item.hypothesis_id for item in row.conclusions} != ids or len(row.conclusions) != len(ids):
            raise ValueError(f"{case} 的結論缺少固定假說")
        supplied = {item["id"] for item in expected[case]["action_options"]}
        estimated = {item.option_id for item in row.estimates}
        if not estimated <= supplied or len(estimated) != len(row.estimates):
            raise ValueError(f"{case} 的查證估值引用未知或重複行動")
    return rows


def get_reply(root, label, inputs, stop, spacing):
    body = runner.make_request(BatchReply, RUBRIC, {"cases": inputs})
    request = body | {"request_sha256": runner.digest(body)}
    jobs = [("E3", label, request, {"request_sha256": request["request_sha256"]})]
    config = {"per_call_timeout_seconds": TIMEOUT, "model": MODEL}
    states, _ = live.dispatch(root, jobs, config, 1, stop, Event(), True, (root,), spacing)
    call = states["E3", label]
    if call["status"] != "completed":
        raise RuntimeError(f"{label} {call['status']} {call.get('reason', '')}")
    return interpret(call["response"], inputs)


def step_session(session, arm, choices, reply):
    if session.stopped:
        ident, reason, values = "stop", "沿用上一輪停止判定。", {}
        receipt = {"status": "already_stopped", "new_evidence_ids": []}
    else:
        ident, reason, values = choose(arm, choices, reply)
        receipt = {"status": "reflect", "new_evidence_ids": []}
    kind, _, action_id = ident.partition(":")
    if kind != "reflect" and not session.stopped:
        receipt = session.apply(environment.Step(action=kind, action_id=action_id or None, rationale=reason))
    return {"kind": kind, "action_id": action_id or None, "reason": reason, "receipt": receipt,
            "estimates": [row.model_dump() for row in reply.estimates], "voc": values,
            "conclusions": [row.model_dump() for row in reply.conclusions], "after": session.view()}


def run(root, case_file, stop):
    raw = files.read(case_file)
    cases = [environment.Case.model_validate(x) for x in raw["cases"]]
    if not cases or len({case.id for case in cases}) != len(cases) or len({case.track for case in cases}) != 1:
        raise ValueError("單批只接受同類型且不重複的封存案例")
    attempts = root / "attempts"
    sealed = {"dataset_sha256": runner.digest(raw["cases"]), "code_sha256": files.file_hash(Path(__file__)),
              "replay_sha256": files.file_hash(Path(environment.__file__)), "track": cases[0].track,
              "arms": list(ARMS), "model": MODEL, "maximum_calls": BUDGET, "maximum_actions": environment.MAX_ACTIONS,
              "check_cost": CHECK_COST, "wait_cost": WAIT_COST, "per_call_timeout_seconds": TIMEOUT,
              "minimum_start_spacing_seconds": SPACING, "gate": "Q2 > Q1 exact resolutions, no extra false exclusions"}
    policy = root / "manifest.json"
    if policy.is_file() and files.read(policy) != sealed:
        raise ValueError("E3 已封存，請用對應版本及案例重播")
    journal.atomic(policy, sealed)
    latest = max((datetime.fromisoformat(row["started_at"]) for path in (attempts / "calls").glob("*.json")
                  if (row := files.read(path)).get("started_at")), default=datetime.min.replace(tzinfo=timezone.utc))
    remaining = max(0, SPACING - (datetime.now(timezone.utc) - latest).total_seconds())
    pacing = {"spacing": SPACING, "next_start": monotonic() + remaining}
    environment_by_arm = {arm: {case.id: environment.Replay(case) for case in cases} for arm in ARMS}
    traces = {arm: {case.id: [] for case in cases} for arm in ARMS}
    initial = [packet(environment.Replay(case), []) for case in cases]
    try:
        first = get_reply(attempts, "shared-r0", initial, stop, pacing)
        for arm in ARMS:
            for view in initial:
                ident = view["case_id"]
                traces[arm][ident].append(step_session(environment_by_arm[arm][ident], arm, view["action_options"], first[ident]))
        completed = {}
        for turn, order in ((1, ARMS), (2, ARMS[::-1])):
            for arm in order:
                sessions = environment_by_arm[arm]
                views = [packet(session, traces[arm][ident], final=turn == 2) for ident, session in sessions.items()]
                reply = get_reply(attempts, f"{arm}-r{turn}", views, stop, pacing)
                if turn == 1:
                    for view in views:
                        ident = view["case_id"]
                        traces[arm][ident].append(step_session(sessions[ident], arm, view["action_options"], reply[ident]))
                else:
                    completed[arm] = reply
    finally:
        journal.atomic(root / "trajectories.json", traces)
    results = score_all(cases, environment_by_arm, traces, completed)
    calls = [files.read(path) for path in (attempts / "calls").glob("*.json")]
    summary = summarize(sealed, calls, results)
    journal.atomic(root / "trajectories.json", results)
    journal.atomic(root / "summary.json", summary)
    render(root, summary, results)
    return summary


def score_all(cases, sessions, traces, completed):
    results = {}
    for arm in ARMS:
        results[arm] = {}
        for case in cases:
            session, reply = sessions[arm][case.id], completed[arm][case.id]
            final = {item.hypothesis_id: item for item in reply.conclusions}
            required = {ident for item in case.reference.values() for ident in item.evidence_ids}
            steps = traces[arm][case.id]
            results[arm][case.id] = {"question": case.question, "initial": environment.Replay(case).view(), "steps": steps,
                                     "conclusions": reply.model_dump()["conclusions"],
                                     "score": environment.score(case, final, session.known),
                                     "actions_used": session.actions_used,
                                     "effective_checks": sum(bool(required.intersection(row["receipt"]["new_evidence_ids"]))
                                                             for row in steps),
                                     "cost": sum({"check": CHECK_COST, "wait": WAIT_COST}.get(row["kind"], 0) for row in steps)}
    return results


def summarize(sealed, calls, results):
    metrics = {}
    for arm, rows in results.items():
        observations = list(rows.values())
        metrics[arm] = {"cases": len(rows), "correct": sum(row["score"]["correct_resolution_at_2"] for row in observations),
                        "false_exclusions": sum(row["score"]["false_exclusions"] for row in observations),
                        "actions": sum(row["actions_used"] for row in observations),
                        "effective_checks": sum(row["effective_checks"] for row in observations),
                        "duplicate": sum(step["receipt"]["status"] == "duplicate" for row in observations for step in row["steps"]),
                        "cost": sum(row["cost"] for row in observations)}
    usage = Counter()
    for row in calls:
        usage.update(row.get("usage") or {})
    return {"manifest": sealed, "calls_started": len(calls), "usage": dict(usage), "methods": metrics,
            "go_to_archival": metrics["Q2"]["correct"] > metrics["Q1"]["correct"]
            and metrics["Q2"]["false_exclusions"] <= metrics["Q1"]["false_exclusions"]}


def render(root, summary, results):
    lines = ["# E3 兩步查證與 VOC 對照", "",
             f"使用 `{summary['manifest']['model']}`。Q0 為自查，Q1 以必要前提選查證，Q2 以 VOC 選查證。"
             f"三組共享第一輪判斷，其後各自取得兩輪推論。實際模型呼叫 {summary['calls_started']} 次。"
             "VOC 的估值及每一輪可見資料保存在軌跡。", "",
             "[逐輪軌跡](trajectories.json) · [數據與用量](summary.json)", "",
             "| 組別 | CorrectResolution@2 | 錯誤排除 | 行動 | 有效查證 | 重複 | 行動成本 |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for arm in ARMS:
        row = summary["methods"][arm]
        lines.append(f"| {arm} | {row['correct']}/{row['cases']} | {row['false_exclusions']} | {row['actions']} | "
                     f"{row['effective_checks']} | {row['duplicate']} | {row['cost']:.2f} |")
    lines.extend(("", "## 逐案與逐步判斷", ""))
    for ident, case in results["Q0"].items():
        lines.extend((f"### {ident}", "", case["question"], ""))
        for arm in ARMS:
            item = results[arm][ident]
            lines.append(f"- **{arm}** · {'符合' if item['score']['correct_resolution_at_2'] else '未達成'}參考裁定")
            for index, step in enumerate(item["steps"], 1):
                evidence = "、".join(step["receipt"]["new_evidence_ids"]) or "無新增"
                label = step["kind"] + ((" " + step["action_id"]) if step["action_id"] else "")
                lines.append(f"  - 第 {index} 步 {label} · {step['reason']} · 新證據 {evidence}")
            for finding in item["conclusions"]:
                lines.append(f"  - {finding['hypothesis_id']} {finding['status']} · {finding['reason']}")
        lines.append("")
    review.write_text(root / "e3-voc-report.md", lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=FIXTURES)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    with journal.exclusive(args.out):
        summary = run(args.out.resolve(), args.cases, stop)
    print(json.dumps(summary["methods"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
