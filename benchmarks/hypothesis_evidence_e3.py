"""Replay E3 evidence actions and score conclusions from a fixed hypothesis set."""

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from benchmarks import earnings_execution as journal
from benchmarks.v9_equal import digest
from research_app.schema import Nonempty, Schema


MAX_ACTIONS = 2
OUT = Path("output/hypothesis-evidence-e3")
Status = Literal["supported", "ruled_out", "unresolved"]


class Hypothesis(Schema):
    id: Nonempty
    claim: Nonempty


class Evidence(Schema):
    id: Nonempty
    source: Nonempty
    quote: Nonempty
    synthetic: bool
    available_at: AwareDatetime


class Action(Schema):
    id: Nonempty
    question: Nonempty
    available_at: AwareDatetime | None = None
    evidence_id: Nonempty | None = None


class Finding(Schema):
    status: Status
    evidence_ids: list[Nonempty] = Field(default_factory=list)
    reason: Nonempty


class Case(Schema):
    id: Nonempty
    track: Literal["synthetic", "archival"]
    question: Nonempty
    cutoff: AwareDatetime
    horizon_end: AwareDatetime
    hypotheses: list[Hypothesis] = Field(min_length=1)
    evidence: list[Evidence]
    initial_evidence_ids: list[Nonempty]
    actions: list[Action]
    reference: dict[str, Finding]

    @model_validator(mode="after")
    def validate_packet(self):
        evidence_times = {item.id: item.available_at for item in self.evidence}
        hypothesis_ids = {item.id for item in self.hypotheses}
        if (self.horizon_end < self.cutoff or len(evidence_times) != len(self.evidence)
                or len(hypothesis_ids) != len(self.hypotheses)
                or len({item.id for item in self.actions}) != len(self.actions)):
            raise ValueError("封存證據、行動和假說須有各自的唯一編號及有效時間區間")
        if any(item.synthetic != (self.track == "synthetic") for item in self.evidence):
            raise ValueError("封存證據的合成標記須與案例類型相符")
        if any(ident not in evidence_times or evidence_times[ident] > self.cutoff for ident in self.initial_evidence_ids):
            raise ValueError("初始包只可放入截止時點可見的證據")
        visible_by_horizon = set(self.initial_evidence_ids)
        for action in self.actions:
            if (action.evidence_id is None) != (action.available_at is None):
                raise ValueError("查證行動須同時記錄證據與可得時間，或標為無資料")
            if action.evidence_id is not None:
                if action.evidence_id not in evidence_times or action.available_at < evidence_times[action.evidence_id]:
                    raise ValueError("查證行動指向未知或尚未可得的證據")
                if action.available_at <= self.horizon_end:
                    visible_by_horizon.add(action.evidence_id)
        if self.reference.keys() != hypothesis_ids:
            raise ValueError("參考裁定須對應固定假說")
        for finding in self.reference.values():
            if not set(finding.evidence_ids) <= visible_by_horizon or (
                finding.status != "unresolved" and not finding.evidence_ids
            ):
                raise ValueError("可裁定的結論應指出研究期間內可查的支持或反證")
        return self


class Step(Schema):
    action: Literal["check", "wait", "stop"]
    action_id: Nonempty | None = None
    rationale: Nonempty

    @model_validator(mode="after")
    def validate_id(self):
        if (self.action == "check") != (self.action_id is not None):
            raise ValueError("查證必須指定 action_id")
        return self


class Replay:
    def __init__(self, case):
        self.case = case
        self.cutoff = case.cutoff
        self.version = 1
        self.actions_used = 0
        self.stopped = False
        self.evidence = {item.id: item for item in case.evidence}
        self.known = dict.fromkeys(case.initial_evidence_ids)
        self.actions = {item.id: item for item in case.actions}

    def view(self):
        return {
            "case_id": self.case.id, "track": self.case.track, "question": self.case.question,
            "as_of": self.cutoff.isoformat(), "horizon_end": self.case.horizon_end.isoformat(), "version": self.version,
            "remaining_actions": MAX_ACTIONS - self.actions_used, "stopped": self.stopped,
            "hypotheses": [item.model_dump() for item in self.case.hypotheses],
            "evidence": [self.evidence[ident].model_dump(mode="json") for ident in self.known],
            "actions": [{"id": item.id, "question": item.question,
                         "available_at": item.available_at.isoformat() if item.available_at else None}
                        for item in self.case.actions],
        }

    def apply(self, step):
        if self.stopped:
            raise ValueError("停止後無法再派發查證")
        if step.action == "stop":
            self.stopped = True
            return {"status": "stopped", "new_evidence_ids": []}
        if self.actions_used == MAX_ACTIONS:
            raise ValueError("已達每案兩次查證或等待的上限")
        if step.action == "check" and step.action_id not in self.actions:
            raise ValueError(f"未知查證行動 {step.action_id}")
        self.actions_used += 1
        if step.action == "wait":
            next_release = min((item.available_at for item in self.actions.values()
                                if item.available_at and self.cutoff < item.available_at <= self.case.horizon_end),
                               default=None)
            if next_release is None:
                return {"status": "no_scheduled_release", "new_evidence_ids": []}
            self.cutoff = next_release
            self.version += 1
            return {"status": "advanced_cutoff", "new_evidence_ids": []}
        action = self.actions[step.action_id]
        if action.available_at is None or action.available_at > self.cutoff:
            return {"status": "unavailable", "new_evidence_ids": []}
        if action.evidence_id in self.known:
            return {"status": "duplicate", "new_evidence_ids": []}
        self.known[action.evidence_id] = None
        return {"status": "new_evidence", "new_evidence_ids": [action.evidence_id]}


def score(case, conclusions, known):
    if conclusions.keys() != case.reference.keys():
        raise ValueError("最終判定須對應原來的每條假說")
    known_ids = set(known)
    rows = {}
    for ident, expected in case.reference.items():
        actual = conclusions[ident]
        cited = set(actual.evidence_ids)
        grounded = cited <= known_ids and set(expected.evidence_ids) <= cited
        rows[ident] = {
            "status": actual.status, "reference_status": expected.status,
            "correct": actual.status == expected.status and grounded,
            "false_exclusion": actual.status == "ruled_out" and expected.status != "ruled_out",
            "unknown_evidence_ids": sorted(cited - known_ids),
            "unsupported_resolution": actual.status != "unresolved" and (actual.status != expected.status or not grounded),
        }
    return {"correct_resolution_at_2": all(row["correct"] for row in rows.values()),
            "false_exclusions": sum(row["false_exclusion"] for row in rows.values()), "hypotheses": rows}


def replay_fixture(case, steps, conclusions):
    session = Replay(case)
    initial = session.view()
    entries = []
    required = {ident for item in case.reference.values() for ident in item.evidence_ids}
    for step in steps:
        result = session.apply(step)
        entries.append({"request": step.model_dump(), "receipt": result, "view": session.view(),
                        "useful": bool(required.intersection(result["new_evidence_ids"]))})
    return {"initial_request": initial, "actions": entries, "actions_used": session.actions_used,
            "score": score(case, conclusions, session.known),
            "conclusions": {ident: item.model_dump() for ident, item in conclusions.items()}}


def dry_run(root, fixture_path):
    raw = json.loads(fixture_path.read_text(encoding="utf-8"))
    cases = [Case.model_validate(item) for item in raw["cases"]]
    if len({case.id for case in cases}) != len(cases) or {case.id for case in cases} != raw["traces"].keys():
        raise ValueError("每個封存案例須有唯一編號與對應腳本")
    traces = []
    for case in cases:
        for name, spec in raw["traces"][case.id].items():
            result = replay_fixture(case, [Step.model_validate(step) for step in spec["steps"]],
                                    {ident: Finding.model_validate(item) for ident, item in spec["conclusions"].items()})
            if result["score"]["correct_resolution_at_2"] is not spec["expected_correct"]:
                raise ValueError(f"{case.id} 的 {name} 結果與預期不符")
            if [entry["receipt"]["status"] for entry in result["actions"]] != spec["expected_receipts"]:
                raise ValueError(f"{case.id} 的 {name} 查證狀態與預期不符")
            traces.append({"case_id": case.id, "track": case.track, "script": name, **result})
    summary = {}
    for track in sorted({row["track"] for row in traces}):
        subset = [row for row in traces if row["track"] == track]
        summary[track] = {
            "cases": len({row["case_id"] for row in subset}), "traces": len(subset),
            "correct_resolutions": sum(row["score"]["correct_resolution_at_2"] for row in subset),
            "false_exclusions": sum(row["score"]["false_exclusions"] for row in subset),
            "action_statuses": dict(Counter(entry["receipt"]["status"] for row in subset for entry in row["actions"])),
            "useful_checks": sum(entry["useful"] for row in subset for entry in row["actions"]),
        }
    manifest = {"case_sha256": digest(raw), "max_actions": MAX_ACTIONS, "model_calls_started": 0,
                "runner_sha256": digest(Path(__file__).read_text(encoding="utf-8")), "execution": "scripted_fixture"}
    with journal.exclusive(root):
        existing = root / "manifest.json"
        if existing.is_file() and json.loads(existing.read_text(encoding="utf-8")) != manifest:
            raise ValueError("封存案例或執行器已變動，請另用新輸出目錄")
        journal.atomic(root / "manifest.json", manifest)
        journal.atomic(root / "traces.json", traces)
        journal.atomic(root / "summary.json", manifest | {"tracks": summary})
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=Path(__file__).resolve().parents[1] /
                        "docs/experiments/hypothesis-improvement/e3-fixtures.json")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    print(json.dumps(dry_run(args.out, args.cases), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
