"""Action-contract v2 software fixtures only; no model or experimental starts."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_review as review
from benchmarks import fresh_generation_trial as trial
from tests.test_fresh_generation_review import candidate, dataset, judgment


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(trial.canonical(value) + b"\n")
    return path


@pytest.fixture
def frozen_repo(tmp_path, monkeypatch):
    original, copied = trial.REPO, tmp_path / "frozen-repository"
    for name in trial.sealed_files(2):
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, target)
    gitdir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=original, text=True).strip()
    (copied / ".git").write_text(f"gitdir: {gitdir}\n")
    monkeypatch.setattr(trial, "REPO", copied)
    return copied


def prepare(tmp_path, *, count=1, version=2):
    source = save(tmp_path / "synthetic-input.json", dataset(count))
    root = tmp_path / "trial"
    trial.prepare(source, root, fixture=True, action_contract_version=version)
    return root


def scripted_response(packet, actions=None):
    """Author new synthetic content against the actual prepared request hash."""
    rows = []
    for view in packet["context"]["cases"]:
        stage, ident = packet["stage"], view["case_id"]
        default = ("ask", "operations") if stage == 0 and not view["stopped"] else ("stop", None)
        action, selected = (actions or {}).get((packet["arm"], stage, ident), default)
        active = action != "stop"
        question = {
            "action": action,
            "question": f"第 {stage} 階段查核此事件的公開營運狀態，結果將如何改變評估？" if active else None,
            "parent_question": view["question"], "rationale": "合成軟體測試的原始行動理由。",
            "evidence_ids": ["e0"],
            "check": {"source": "虛構資料頁", "metric": "產線啟動狀態", "period": "2025 年 1 月"} if active else None,
            "expectations": [
                {"explanation": "產線已啟動", "expected": "來源確認啟動", "update": "支持事件存在，成本影響未決"},
                {"explanation": "產線未啟動", "expected": "來源明示尚未啟動", "update": "撤回當期已啟動前提"},
            ] if active else [],
        }
        known = {item["id"] for item in view["evidence"]}
        rows.append({
            "case_id": ident, "hypotheses": [candidate(1)] if stage == 0 else [],
            "hypothesis_updates": [
                {"hypothesis_id": c["id"], "status": "unresolved", "evidence_ids": ["e0"],
                 "reason": "成本影響缺少資料，保持條件假說。"} for c in view["initial_hypotheses"]],
            "task_findings": [
                {"target_id": t["id"], "status": "supported" if "e1" in known else "unresolved",
                 "evidence_ids": ["e1"] if "e1" in known else ["e0"], "reason": "合成測試判斷。"}
                for t in view["task_targets"]],
            "gaps": ["仍缺少同口徑成本。"], "selected_action_id": selected, "next_question": question,
        })
    return {"request_sha256": packet["request_sha256"], "cases": rows}


def generate(root, actions=None, *, freeze=True):
    for stage in range(3):
        for arm in core.ARMS:
            ident = trial.request_id(arm, stage)
            packet = trial.read(root / "requests" / f"{ident}.json")
            raw = scripted_response(packet, actions)
            path = save(root.parent / "incoming" / f"{ident}.json", raw)
            trial.register_dispatch(root, ident, f"synthetic-{ident}")
            trial.ingest_generation(root, ident, path)
        if stage < 2:
            trial.advance(root)
    if freeze:
        trial.freeze_evaluation(root)


def scripted_review(packet, mapping):
    rows = []
    for item in packet["items"]:
        value = 2 if mapping[item["item_id"]]["arm"] == "hypogen" else 1
        candidates = [{
            "hypothesis_id": c["id"], "quality": dict.fromkeys(review.QUALITY_AXES, value),
            "useful_testable": True, "mechanism_family": f"fictional mechanism {index}", "major_flags": [],
            "rationale": "合成初始品質評分。",
            "evidence_quotes": [{"evidence_id": "e0", "quote": item["initial_evidence"][0]["quote"]}],
        } for index, c in enumerate(item["initial_hypotheses"])]
        stop = item["first_action"]["next_question"]["action"] == "stop"
        rows.append({
            "item_id": item["item_id"], "candidates": candidates,
            "nonredundant_useful_hypothesis_ids": [c["hypothesis_id"] for c in candidates],
            "zero_hypothesis_assessment": "not_applicable" if candidates else "justified", "goal_alignment": 2,
            # Deliberately retain an overgenerous raw label to exercise the
            # deterministic effective-label rule for an invalid first action.
            "first_action": {"appropriate_action": True,
                             "depth": None if stop else dict.fromkeys(review.DEPTH_AXES, value),
                             "stop_assessment": "justified" if stop else "not_applicable",
                             "major_flags": [], "rationale": "虛構行動評估。"},
            "stages": [{"stage": trace["stage"],
                        "task_findings": [judgment("target_id", row["target_id"], trace["visible_evidence"][-1])
                                          for row in trace["task_findings"]],
                        "hypothesis_updates": [judgment("hypothesis_id", row["hypothesis_id"], trace["visible_evidence"][-1])
                                               for row in trace["hypothesis_updates"]],
                        "major_flags": [], "rationale": "虛構逐階段評分。"} for trace in item["stages"]],
        })
    return {"request_sha256": packet["request_sha256"], "items": rows,
            "limitations": "Fabricated software ratings only; no model was invoked."}


def rate(root):
    for ident in trial.ROUND_IDS:
        packet = trial.read(root / "requests" / f"{ident}.json")
        mapping = trial.read(root / "private" / f"{ident}-map.json")
        path = save(root.parent / "incoming" / f"{ident}.json", scripted_review(packet, mapping))
        trial.register_dispatch(root, ident, f"synthetic-{ident}")
        trial.ingest_review(root, ident, path)


@pytest.fixture
def completed(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    generate(root, {("direct_astra", 0, "FIX-1"): ("ask", "address")})
    rate(root)
    return root


@pytest.mark.parametrize("version", [True, False, "2", 2.0, None, 0, 3])
def test_prepare_rejects_non_strict_or_unknown_version_before_writes(tmp_path, version):
    source = save(tmp_path / "input.json", dataset())
    with pytest.raises(ValueError, match="strict integer"):
        trial.prepare(source, tmp_path / "blocked", fixture=True, action_contract_version=version)
    assert not (tmp_path / "blocked").exists()


def test_prepare_cli_opts_in_and_seals_every_v2_dependency(tmp_path, frozen_repo, monkeypatch, capsys):
    source = save(tmp_path / "input.json", dataset())
    root = tmp_path / "v2"
    monkeypatch.setattr("sys.argv", ["fresh-generation-check", "prepare", "--out", str(root),
                                    "--dataset", str(source), "--fixture", "--action-contract-version", "2"])
    trial.main()
    seal = json.loads(capsys.readouterr().out)
    assert seal["action_contract_version"] == 2
    assert set(seal["sealed_files"]) == set(trial.SEALED_FILES + trial.ACTION_CONTRACT_FILES)
    assert len(trial.ACTION_CONTRACT_FILES) == 6
    assert all(trial.read(root / "requests" / f"{arm}-s0.json")["action_contract_version"] == 2 for arm in core.ARMS)
    assert trial.read(root / "stage-seals/stage-0.json")["action_contract_version"] == 2
    assert trial.verify(root)["action_contract_version"] == 2
    assert trial.dispatches(root) == []


def test_default_and_explicit_legacy_seals_keep_original_shape(tmp_path, frozen_repo):
    source = save(tmp_path / "input.json", dataset())
    default, explicit = tmp_path / "default", tmp_path / "explicit"
    left = trial.prepare(source, default, fixture=True)
    right = trial.prepare(source, explicit, fixture=True, action_contract_version=1)
    assert "action_contract_version" not in left and "action_contract_version" not in right
    assert set(left["sealed_files"]) == set(right["sealed_files"]) == set(trial.SEALED_FILES)
    assert not set(trial.ACTION_CONTRACT_FILES) & set(left["sealed_files"])
    for arm in core.ARMS:
        assert trial.read(default / "requests" / f"{arm}-s0.json") == trial.read(explicit / "requests" / f"{arm}-s0.json")
    assert "action_contract_version" not in trial.verify(default)


def test_invalid_case_is_accepted_without_retry_preserves_raw_and_other_cases(tmp_path, frozen_repo):
    root = prepare(tmp_path, count=2)
    ident = "hypogen-s0"
    packet = trial.read(root / "requests" / f"{ident}.json")
    raw = scripted_response(packet, {("hypogen", 0, "FIX-1"): ("wait", None)})
    original = json.dumps(raw, ensure_ascii=False, indent=2).replace("\n", "\r\n") + "\r\n  "
    path = root.parent / "original.json"
    path.write_bytes(original.encode("utf-8"))
    dispatch = trial.register_dispatch(root, ident, "synthetic-invalid-wait")
    receipt = trial.ingest_generation(root, ident, path)
    assert dispatch["action_contract_version"] == 2 and receipt["status"] == "accepted"
    assert receipt["raw_text_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert trial.read(root / "attempt-raw/001.json")["response_text"] == original
    assert trial.read(root / "responses/hypogen-s0.json") == raw
    _, _, replays = trial.verify_generation(root)
    event = replays["hypogen"]["events"][0]
    invalid, valid = event["receipts"]["FIX-1"], event["receipts"]["FIX-2"]
    assert invalid["status"] == "invalid_action" and invalid["consumed_action"] is True
    assert invalid["new_evidence_ids"] == []
    assert invalid["as_of_before"] == invalid["as_of_after"]
    assert event["accepted_cases"]["FIX-1"]["next_question"] == raw["cases"][0]["next_question"]
    assert valid["status"] == "new_evidence"
    assert replays["hypogen"]["views"]["FIX-1"]["remaining_actions"] == 1
    assert {e["id"] for e in replays["hypogen"]["views"]["FIX-1"]["evidence"]} == {"e0"}
    assert trial.verify(root)["integrity_verified"] is True
    assert len(trial.dispatches(root)) == 1


def test_complete_v2_fixture_propagates_version_and_cannot_pass_live_gate(completed):
    seal, _, replays = trial.verify_generation(completed, complete=True)
    assert seal["action_contract_version"] == 2
    for arm in core.ARMS:
        assert replays[arm]["action_contract_version"] == 2
        assert all(event["action_contract_version"] == 2 for event in replays[arm]["events"])
    assert trial.read(completed / "evaluation-seal.json")["action_contract_version"] == 2
    assert all(row["action_contract_version"] == 2 for row in trial.dispatches(completed))
    result = trial.report(completed)
    assert result["action_contract_version"] == 2
    assert result["registered_worker_starts"] == 8 and result["experimental_worker_starts"] == 0
    assert result["operational_or_format_retries"] == 0 and result["delivery_complete"] is True
    assert result["pilot_gate"]["descriptive_checks_passed"] is True
    assert result["pilot_gate"]["failed_checks"] == ["synthetic_fixture_not_live_evidence"]
    assert result["pilot_gate"]["passed"] is result["pilot_gate"]["formal_success"] is False
    assert all(row["invalid_action_count"] == 0 and row["first_action_legality"] == 1 for row in result["aggregates"])
    assert all(row["first_action_legality"] is True for row in result["case_scores"])
    assert all(row["checks"]["hypogen_zero_invalid_actions"] for row in result["comparisons"])
    assert trial.verify(completed)["delivery_complete"] is True
    assert trial.report(completed) == trial.summarize(completed)


def test_invalid_first_action_keeps_raw_rating_but_cannot_be_effectively_appropriate(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    generate(root, {("hypogen", 0, "FIX-1"): ("wait", None),
                    ("hypogen", 1, "FIX-1"): ("ask", "operations")})
    rate(root)
    result = trial.report(root)
    h = next(row for row in result["case_scores"] if row["arm"] == "hypogen")
    assert h["first_action"] == "wait" and h["invalid_action_count"] == 1
    assert h["reviewer_appropriate_first_action"] is True
    assert h["first_action_legality"] is False and h["appropriate_first_action"] is False
    assert h["initial_quality_mean"] == 12 and h["depth_total"] == 8
    # A subsequent legal acquisition can establish the common final task;
    # an action violation is not an arbitrary zero for Q, D or R.
    assert h["mechanical_task_resolution"] is h["reviewed_task_resolution"] is True
    for comparison in result["comparisons"]:
        assert comparison["regression_case_ids"]["invalid_action_count"] == ["FIX-1"]
        assert comparison["regression_case_ids"]["appropriate_action"] == ["FIX-1"]
        assert comparison["checks"]["hypogen_zero_invalid_actions"] is False
    packet = trial.read(root / "requests/review-1.json")
    assert "invalid_action" in packet["instruction"]
    invalid_item = next(item for item in packet["items"] if item["stages"][0]["receipt"]["status"] == "invalid_action")
    assert invalid_item["initial_action_contract"] == invalid_item["stages"][0]["action_contract"]
    assert invalid_item["first_action"]["next_question"]["action"] == "wait"
    assert {e["id"] for e in invalid_item["stages"][1]["visible_evidence"]} == {"e0"}
    serialized = json.dumps(packet, ensure_ascii=False)
    for forbidden in ('"arm"', "hypogen", "direct_astra", "gate_changed_cases", "candidate_gate_rejections", "private_marker"):
        assert forbidden not in serialized
    assert trial.verify(root)["integrity_verified"] is True


def test_later_and_final_invalid_actions_cannot_hide_behind_valid_first_action(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    generate(root, {("hypogen", 1, "FIX-1"): ("ask", "unoffered-check"),
                    ("hypogen", 2, "FIX-1"): ("wait", None)})
    rate(root)
    result = trial.report(root)
    h = next(row for row in result["case_scores"] if row["arm"] == "hypogen")
    assert h["first_action_legality"] is True and h["appropriate_first_action"] is True
    assert h["invalid_action_count"] == 2
    assert h["reviewed_task_resolution"] is True
    assert result["actions"]["hypogen"]["invalid_action_count"] == 2
    assert result["actions"]["hypogen"]["receipts"]["invalid_action"] == 2
    events = trial.verify_generation(root, complete=True)[2]["hypogen"]["events"]
    assert events[1]["receipts"]["FIX-1"]["consumed_action"] is True
    assert events[2]["receipts"]["FIX-1"]["consumed_action"] is False
    assert all(not c["checks"]["hypogen_zero_invalid_actions"] for c in result["comparisons"])


def test_invalid_action_nonregression_is_casewise_even_when_arm_totals_tie(tmp_path, frozen_repo):
    root = prepare(tmp_path, count=2)
    generate(root, {("direct_astra", 1, "FIX-1"): ("ask", "bad-id"),
                    ("hypogen", 1, "FIX-2"): ("ask", "bad-id")})
    rate(root)
    result = trial.report(root)
    assert all(row["invalid_action_count"] == 1 for row in result["aggregates"])
    assert all(c["regression_case_ids"]["invalid_action_count"] == ["FIX-2"] for c in result["comparisons"])
    assert all(not c["checks"]["no_regression_invalid_action_count"] for c in result["comparisons"])


@pytest.mark.parametrize("artifact", ["trial-seal.json", "stage-seals/stage-1.json", "evaluation-seal.json"])
def test_resealed_version_downgrade_is_rejected(completed, artifact):
    path = completed / artifact
    value = trial.read(path)
    value.pop("action_contract_version")
    value.pop("seal_sha256")
    save(path, trial._seal(value))
    with pytest.raises(ValueError):
        trial.verify(completed)


@pytest.mark.parametrize("artifact", ["requests/hypogen-s0.json", "dispatches/001.json", "events/hypogen-s2.json", "requests/review-1.json"])
def test_version_mismatch_in_bound_artifacts_is_rejected(completed, artifact):
    path = completed / artifact
    value = trial.read(path)
    value["action_contract_version"] = 1
    save(path, value)
    with pytest.raises(ValueError):
        trial.verify(completed)


def test_pending_dispatch_version_mismatch_is_rejected_before_ingest(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    packet = trial.read(root / "requests/hypogen-s0.json")
    raw = save(tmp_path / "incoming.json", scripted_response(packet))
    trial.register_dispatch(root, "hypogen-s0", "synthetic-pending")
    row = trial.read(root / "dispatches/001.json")
    row["action_contract_version"] = 1
    save(root / "dispatches/001.json", row)
    with pytest.raises(ValueError, match="version mismatch"):
        trial.ingest_generation(root, "hypogen-s0", raw)
    assert not (root / "responses/hypogen-s0.json").exists()


def test_legacy_response_cannot_be_rescued_under_a_v2_request(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    _, data = trial.load_trial(root)
    legacy_packet = core.build_request(data, "hypogen", [])
    raw = scripted_response(legacy_packet, {("hypogen", 0, "FIX-1"): ("wait", None)})
    path = save(tmp_path / "legacy-output.json", raw)
    original_bytes = path.read_bytes()
    trial.register_dispatch(root, "hypogen-s0", "synthetic-legacy-mismatch")
    with pytest.raises(ValueError, match="hash"):
        trial.ingest_generation(root, "hypogen-s0", path)
    assert path.read_bytes() == original_bytes
    assert trial.read(root / "attempt-results/001.json")["status"] == "failed"
    assert trial.read(root / "attempt-raw/001.json")["response_text"] == original_bytes.decode("utf-8")
    assert not (root / "responses/hypogen-s0.json").exists()
    assert trial.verify(root)["integrity_verified"] is True


@pytest.mark.parametrize("name", ["benchmarks/fresh_generation_actions.py", "docs/experiments/action-contract/formulas.md"])
def test_v2_helper_and_method_changes_break_the_seal(tmp_path, frozen_repo, name):
    root = prepare(tmp_path)
    path = frozen_repo / name
    path.write_text(path.read_text() + "\nChanged after sealing.\n")
    with pytest.raises(ValueError, match="Frozen implementation/protocol changed"):
        trial.verify(root)


def test_review_reconstruction_rejects_mixed_or_noninteger_versions(completed):
    _, data, replays = trial.verify_generation(completed, complete=True)
    mixed = deepcopy(replays)
    mixed["hypogen"].pop("action_contract_version")
    with pytest.raises(ValueError, match="Mixed action-contract"):
        review.make_review_packets(data, mixed, "Synthetic rubric")
    for value in (True, "2", 2.0):
        invalid = deepcopy(replays)
        invalid["hypogen"]["action_contract_version"] = value
        with pytest.raises(ValueError, match="strict integer"):
            review.make_review_packets(data, invalid, "Synthetic rubric")


def test_removing_both_replay_versions_cannot_reinterpret_v2_history_as_legacy(completed):
    _, data, replays = trial.verify_generation(completed, complete=True)
    for replayed in replays.values():
        replayed.pop("action_contract_version")
    with pytest.raises(ValueError):
        review.make_review_packets(data, replays, "Synthetic rubric")
