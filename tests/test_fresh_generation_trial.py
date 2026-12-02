"""Offline runner tests using fabricated fixtures; no model or web execution."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_trial as trial
from tests.test_fresh_generation_review import dataset, response, review_bundles


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(trial.canonical(value) + b"\n")
    return path


@pytest.fixture
def frozen_repo(tmp_path, monkeypatch):
    """Seal copies so concurrent documentation edits do not mutate a fixture."""
    original, copied = trial.REPO, tmp_path / "frozen-repository"
    for name in trial.SEALED_FILES:
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, target)
    gitdir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=original, text=True).strip()
    (copied / ".git").write_text(f"gitdir: {gitdir}\n")
    monkeypatch.setattr(trial, "REPO", copied)
    return copied


@pytest.fixture
def prepared(tmp_path, frozen_repo):
    source = save(tmp_path / "synthetic-input.json", dataset())
    root = tmp_path / "trial"
    trial.prepare(source, root, fixture=True)
    return root


def generate(root, *, freeze=True):
    """Six scripted request completions, never actual experimental workers."""
    _, data = trial.load_trial(root)
    actions = {("direct_astra", "FIX-1"): "address"}
    for stage in range(3):
        for arm in core.ARMS:
            ident = trial.request_id(arm, stage)
            raw = response(data, arm, trial.history(root, arm), actions=actions)
            path = save(root.parent / "incoming" / f"{ident}.json", raw)
            trial.register_dispatch(root, ident, f"fixture-{ident}")
            trial.ingest_generation(root, ident, path)
        if stage < 2:
            trial.advance(root)
    if freeze:
        trial.freeze_evaluation(root)


def scripted_reviews(root):
    _, data, replays = trial.verify_generation(root, complete=True)
    bundles = review_bundles(data, replays, advantage=True)
    for ident, bundle in bundles.items():
        # The fixture ratings use the same deterministic items. Bind their
        # response to the runner's actual frozen rubric packet, not a test rubric.
        bundle["response"]["request_sha256"] = trial.read(root / "requests" / f"{ident}.json")["request_sha256"]
    return {ident: bundle["response"] for ident, bundle in bundles.items()}


def rate(root, *, rounds=trial.ROUND_IDS):
    answers = scripted_reviews(root)
    for ident in rounds:
        path = save(root.parent / "incoming" / f"{ident}.json", answers[ident])
        trial.register_dispatch(root, ident, f"fixture-{ident}")
        trial.ingest_review(root, ident, path)


@pytest.fixture
def completed(prepared):
    generate(prepared)
    rate(prepared)
    return prepared


def verify_cli(root, monkeypatch):
    monkeypatch.setattr("sys.argv", ["fresh-generation-check", "verify", "--out", str(root)])
    trial.main()


def test_eight_slot_fixture_pipeline_replays_without_claiming_live_model_results(completed, monkeypatch, capsys):
    assert not (completed / "summary-public.json").exists()
    verify_cli(completed, monkeypatch)
    assert json.loads(capsys.readouterr().out)["integrity_verified"] is True
    result = trial.report(completed)
    assert result["delivery_complete"] is True
    assert result["registered_worker_starts"] == 8 and result["experimental_worker_starts"] == 0
    assert result["operational_or_format_retries"] == 0
    assert result["requested_model"] is None and result["real_evidence_development_mode"] is False
    assert result["provider_output_origin_verified"] is False
    assert result["pilot_gate"]["descriptive_checks_passed"] is True
    assert result["pilot_gate"]["passed"] is result["pilot_gate"]["formal_success"] is False
    assert result["pilot_gate"]["failed_checks"] == ["synthetic_fixture_not_live_evidence"]
    assert result["provider_calls"] is result["provider_tokens"] is result["provider_cost_usd"] is None
    assert result["confirmation_ready"] is result["production_adoption"] is result["semantic_verified"] is False
    assert trial.report(completed) == trial.summarize(completed) == result
    verify_cli(completed, monkeypatch)
    assert json.loads(capsys.readouterr().out)["semantic_verified"] is False
    serialized = json.dumps(result, ensure_ascii=False)
    for private in ("source.invalid", "虛構公司", "虛構軟體測試評分", "fictional mechanism", "評估虛構產線事件"):
        assert private not in serialized


def test_fixture_mode_must_be_explicit_and_cannot_take_real_selection_claims(tmp_path, frozen_repo):
    source = save(tmp_path / "input.json", dataset())
    with pytest.raises(ValueError, match="explicit fixture"):
        trial.prepare(source, tmp_path / "wrong")
    with pytest.raises(ValueError, match="cannot claim real selection"):
        trial.prepare(source, tmp_path / "wrong2", fixture=True, selection_manifest=source)
    with pytest.raises(ValueError, match="explicit boolean"):
        trial.prepare(source, tmp_path / "wrong3", fixture=1)
    assert not (tmp_path / "wrong").exists()


@pytest.mark.parametrize("count", [1, 6])
def test_live_prepare_requires_six_cases_and_selection_snapshots_before_writes(tmp_path, frozen_repo, monkeypatch, count):
    data = dataset(count)
    # Stub only this validation boundary to test preparation's next gate. No
    # fictional evidence is labelled or persisted as a live/archival artifact.
    validated = deepcopy(data)
    validated["scope"] = "archival_development"
    monkeypatch.setattr(core, "validate_dataset", lambda raw: validated)
    source = save(tmp_path / "input.json", data)
    root = tmp_path / "blocked"
    with pytest.raises(ValueError, match="six cases and all selection"):
        trial.prepare(source, root)
    assert not root.exists()


def test_prepare_rejects_empty_prefrozen_primary_denominator_and_existing_directory(tmp_path, frozen_repo, prepared):
    value = dataset()
    value["cases"][0]["review_eligibility"]["question_required"] = False
    with pytest.raises(ValueError, match="denominators must both"):
        trial.prepare(save(tmp_path / "empty-d.json", value), tmp_path / "empty", fixture=True)
    with pytest.raises(ValueError, match="new output directory"):
        trial.prepare(save(tmp_path / "same.json", dataset()), prepared, fixture=True)


def test_generation_requires_registered_pending_actor_and_no_accepted_redraw(prepared):
    _, data = trial.load_trial(prepared)
    path = save(prepared.parent / "answer.json", response(data, "direct_astra", []))
    with pytest.raises(ValueError, match="pending registered"):
        trial.ingest_generation(prepared, "direct_astra-s0", path)
    trial.register_dispatch(prepared, "direct_astra-s0", "fixture-worker")
    trial.ingest_generation(prepared, "direct_astra-s0", path)
    original = (prepared / "responses/direct_astra-s0.json").read_bytes()
    with pytest.raises(ValueError):
        trial.register_dispatch(prepared, "direct_astra-s0", "semantic-redraw")
    with pytest.raises(ValueError, match="already complete"):
        trial.ingest_generation(prepared, "direct_astra-s0", path)
    assert (prepared / "responses/direct_astra-s0.json").read_bytes() == original


def test_pending_dispatch_cannot_duplicate_and_worker_identity_cannot_recur(prepared):
    trial.register_dispatch(prepared, "direct_astra-s0", "same-context")
    with pytest.raises(ValueError, match="still pending"):
        trial.register_dispatch(prepared, "direct_astra-s0", "another-worker")
    with pytest.raises(ValueError, match="fresh worker identity"):
        trial.register_dispatch(prepared, "hypogen-s0", "same-context")
    assert len(trial.dispatches(prepared)) == 1


def test_verify_accepts_pending_actor_but_checks_its_request_provenance(prepared):
    trial.register_dispatch(prepared, "direct_astra-s0", "fixture-pending")
    result = trial.verify(prepared)
    assert result == {"integrity_verified": True, "semantic_verified": False,
                      "delivery_complete": False, "pending_worker_records": 1}
    change(prepared / "dispatches/001.json", lambda x: x.update(request_sha256="0" * 64))
    with pytest.raises(ValueError, match="provenance"):
        trial.verify(prepared)


@pytest.mark.parametrize("remove", [False, True])
def test_verify_preserves_failed_attempt_original_text(prepared, remove):
    path = prepared.parent / "failed-answer.json"
    path.write_text('{}')
    trial.register_dispatch(prepared, "direct_astra-s0", "fixture-failed-raw")
    with pytest.raises(ValueError):
        trial.ingest_generation(prepared, "direct_astra-s0", path)
    assert trial.verify(prepared)["integrity_verified"] is True
    raw_path = prepared / "attempt-raw/001.json"
    if remove:
        raw_path.unlink()
    else:
        change(raw_path, lambda x: x.update(response_text="{ }"))
    with pytest.raises((ValueError, FileNotFoundError)):
        trial.verify(prepared)


def test_stage_advance_and_review_freeze_require_complete_prior_arms(prepared):
    with pytest.raises(ValueError, match="Both arms"):
        trial.advance(prepared)
    _, data = trial.load_trial(prepared)
    ident = "direct_astra-s0"
    trial.register_dispatch(prepared, ident, "fixture-direct")
    trial.ingest_generation(prepared, ident, save(prepared.parent / "one.json", response(data, "direct_astra", [])))
    with pytest.raises(ValueError, match="Both arms"):
        trial.advance(prepared)
    with pytest.raises(ValueError):
        trial.freeze_evaluation(prepared)
    with pytest.raises(ValueError):
        trial.register_dispatch(prepared, "review-1", "too-early-review")


@pytest.mark.parametrize("raw", ['{}', '{"cases":[],"cases":[]}', '{"value":NaN}'])
def test_bad_json_is_preserved_and_counts_as_failed_attempt(prepared, raw):
    ident = "direct_astra-s0"
    path = prepared.parent / "malformed.json"
    path.write_text(raw)
    trial.register_dispatch(prepared, ident, "fixture-malformed")
    with pytest.raises(ValueError):
        trial.ingest_generation(prepared, ident, path)
    assert trial.read(prepared / "attempt-results/001.json")["status"] == "failed"
    assert trial.read(prepared / "attempt-raw/001.json")["response_text"] == raw
    assert not (prepared / "responses/direct_astra-s0.json").exists()
    assert len(trial.dispatches(prepared)) == 1


def test_failed_start_consumes_eight_slot_budget_and_does_not_allow_ninth_review(prepared):
    bad = prepared.parent / "bad.json"
    bad.write_text('{}')
    trial.register_dispatch(prepared, "direct_astra-s0", "fixture-failed-start")
    with pytest.raises(ValueError):
        trial.ingest_generation(prepared, "direct_astra-s0", bad)
    generate(prepared)
    rate(prepared, rounds=("review-1",))
    assert len(trial.dispatches(prepared)) == 8
    with pytest.raises(ValueError, match="Eight-start"):
        trial.register_dispatch(prepared, "review-2", "forbidden-ninth-start")
    assert not (prepared / "ratings/review-2.json").exists()
    with pytest.raises((ValueError, FileNotFoundError)):
        trial.summarize(prepared)
    assert not (prepared / "summary-public.json").exists()


def test_two_retry_cap_is_independent_of_total_start_cap(prepared):
    for index in range(3):
        trial.register_dispatch(prepared, "direct_astra-s0", f"failed-context-{index}")
        trial.record_failure(prepared, "direct_astra-s0", "Scripted operational failure; no model called.")
    assert len(trial.dispatches(prepared)) == 3
    assert trial.verify(prepared)["integrity_verified"] is True
    with pytest.raises(ValueError, match="Retry budget"):
        trial.register_dispatch(prepared, "direct_astra-s0", "third-retry")


def test_original_utf8_text_hash_retains_crlf_and_whitespace(prepared):
    _, data = trial.load_trial(prepared)
    raw = response(data, "direct_astra", [])
    text = json.dumps(raw, ensure_ascii=False, indent=2).replace('\n', '\r\n') + '\r\n  '
    path = prepared.parent / "crlf.json"
    path.write_bytes(text.encode('utf-8'))
    trial.register_dispatch(prepared, "direct_astra-s0", "fixture-crlf")
    result = trial.ingest_generation(prepared, "direct_astra-s0", path)
    assert result["raw_text_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert trial.read(prepared / "attempt-raw/001.json")["response_text"] == text
    assert trial.read(prepared / "responses/direct_astra-s0.json") == raw


def change(path, fn):
    value = trial.read(path)
    fn(value)
    save(path, value)


@pytest.mark.parametrize("name,mutate", [
    ("trial-seal.json", lambda x: x.update(maximum_worker_starts_including_retries=9)),
    ("source-snapshot.json", lambda x: x["case_notes"]["FIX-1"].update(changed=True)),
    ("private/reference-reachability.json", lambda x: x["FIX-1"].update(reachable=False)),
    ("requests/direct_astra-s0.json", lambda x: x.update(instruction="tampered")),
    ("stage-seals/stage-1.json", lambda x: x["dependencies"].clear()),
    ("responses/direct_astra-s0.json", lambda x: x["cases"][0]["gaps"].append("tampered")),
    ("events/hypogen-s1.json", lambda x: x["receipts"]["FIX-1"].update(status="tampered")),
    ("evaluation-seal.json", lambda x: x["maps"].clear()),
    ("requests/review-2.json", lambda x: x.update(instruction="tampered")),
    ("private/review-1-map.json", lambda x: x["I01"].update(arm="unknown")),
    ("review-responses/review-1.json", lambda x: x["items"][0].update(goal_alignment=0)),
    ("ratings/review-1.json", lambda x: x["I01"].update(goal_alignment=0)),
    ("attempt-raw/001.json", lambda x: x.update(response_text=x["response_text"] + " ")),
    ("attempt-results/001.json", lambda x: x.update(request_id="hypogen-s0")),
    ("dispatches/001.json", lambda x: x.update(request_sha256="0" * 64)),
    ("dispatches/001.json", lambda x: x.update(requested_model="not-a-recorded-model")),
    ("dispatches/002.json", lambda x: x.update(worker="fixture-direct_astra-s0")),
])
def test_completed_summary_rejects_each_sealed_or_actor_artifact_tamper(completed, name, mutate):
    change(completed / name, mutate)
    with pytest.raises(ValueError):
        trial.summarize(completed)


def test_frozen_code_changes_are_detected(prepared, frozen_repo):
    path = frozen_repo / "benchmarks/fresh_generation_core.py"
    path.write_text(path.read_text() + '\n# Changed after sealing\n')
    with pytest.raises(ValueError, match="Frozen implementation"):
        trial.verify_generation(prepared)


def test_public_summary_tamper_is_rejected_by_verify(completed, monkeypatch):
    trial.report(completed)
    change(completed / "summary-public.json", lambda x: x.update(experimental_worker_starts=8))
    with pytest.raises(ValueError, match="Public summary"):
        verify_cli(completed, monkeypatch)


@pytest.mark.parametrize("name,mutate", [
    ("attempt-raw/001.json", lambda x: x.update(response_text=x["response_text"] + " ")),
    ("dispatches/001.json", lambda x: x.update(request_sha256="0" * 64)),
    ("ratings/review-1.json", lambda x: x["I01"].update(goal_alignment=0)),
])
def test_verify_detects_completed_actor_tamper_even_before_public_report(completed, monkeypatch, name, mutate):
    assert not (completed / "summary-public.json").exists()
    change(completed / name, mutate)
    with pytest.raises(ValueError):
        verify_cli(completed, monkeypatch)


def test_review_response_is_bound_to_its_pending_dispatch_at_ingest(prepared):
    generate(prepared)
    answer = scripted_reviews(prepared)["review-1"]
    path = save(prepared.parent / "review.json", answer)
    trial.register_dispatch(prepared, "review-1", "fixture-review")
    change(prepared / "dispatches/007.json", lambda x: x.update(request_sha256="0" * 64))
    with pytest.raises(ValueError, match="hash|provenance|Dispatch"):
        trial.ingest_review(prepared, "review-1", path)
    assert not (prepared / "ratings/review-1.json").exists()


def test_missing_review_never_becomes_zero_quality_or_completed_summary(prepared):
    generate(prepared)
    rate(prepared, rounds=("review-1",))
    with pytest.raises((ValueError, FileNotFoundError)):
        trial.report(prepared)
    assert not (prepared / "summary-public.json").exists()


def test_noncontiguous_generation_history_is_rejected(prepared):
    _, data = trial.load_trial(prepared)
    save(prepared / "responses/direct_astra-s1.json", response(data, "direct_astra", []))
    with pytest.raises(ValueError, match="Noncontiguous"):
        trial.verify_generation(prepared)


@pytest.mark.parametrize("folder,value", [
    ("attempt-results", {"serial": 1, "request_id": "direct_astra-s0",
                         "status": "failed", "reason": "fabricated orphan receipt"}),
    ("attempt-raw", {"response_text": "{}"}),
])
def test_verify_rejects_attempt_artifacts_without_registered_dispatch(prepared, folder, value):
    assert trial.verify(prepared)["integrity_verified"] is True
    save(prepared / folder / "001.json", value)
    with pytest.raises(ValueError):
        trial.verify(prepared)


@pytest.mark.parametrize("previous_accepted", [False, True])
def test_verify_rejects_retry_after_pending_or_accepted_attempt(prepared, previous_accepted):
    ident = "direct_astra-s0"
    first = trial.register_dispatch(prepared, ident, "fixture-original-worker")
    if previous_accepted:
        _, data = trial.load_trial(prepared)
        path = save(prepared.parent / "accepted-answer.json", response(data, "direct_astra", []))
        trial.ingest_generation(prepared, ident, path)
    assert trial.verify(prepared)["integrity_verified"] is True
    # Bypass dispatch's write-time guard to check the offline verifier independently.
    later = deepcopy(first)
    later.update(serial=2, worker="fixture-forbidden-retry")
    save(prepared / "dispatches/002.json", later)
    with pytest.raises(ValueError):
        trial.verify(prepared)


def test_verify_rejects_generation_dispatch_without_its_stage_seal(prepared):
    first = trial.register_dispatch(prepared, "direct_astra-s0", "fixture-unsealed-stage")
    assert trial.verify(prepared)["integrity_verified"] is True
    # A matching hash alone cannot authorize a later, unprepared generation stage.
    save(prepared / "requests/direct_astra-s1.json",
         trial.read(prepared / "requests/direct_astra-s0.json"))
    first["request_id"] = "direct_astra-s1"
    save(prepared / "dispatches/001.json", first)
    assert not (prepared / "stage-seals/stage-1.json").exists()
    with pytest.raises(ValueError):
        trial.verify(prepared)
