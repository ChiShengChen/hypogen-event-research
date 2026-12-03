"""P3-12 synthetic engineering checks; no model calls or quality experiment."""

import builtins
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import fresh_generation_claim_evidence_policy as policy
from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_handoff as handoff
from benchmarks import fresh_generation_review as review
from benchmarks import fresh_generation_trial as trial
from benchmarks.fresh_generation_actions import ACTION_CONTRACT_INSTRUCTION
from benchmarks.fresh_generation_policy import INDEPENDENT_ANTECEDENTS_SUFFIX
from tests.test_fresh_generation_action_trial import save, scripted_response, scripted_review
from tests.test_fresh_generation_core import dataset as private_marker_dataset
from tests.test_fresh_generation_policy import LEGACY_BASELINE, core_run
from tests.test_fresh_generation_review import dataset


POLICY = "claim_evidence_obligations_v1"
PRIOR_POLICY = "independent_antecedents_v1"
# Captured from this clean commit BEFORE P3-12 implementation, using the existing
# synthetic builders. The private baseline receipt preserves all source hashes
# and full Direct Astra request bytes; these constants are compatibility hashes.
BASELINE_COMMIT = "822a5167fcb186efb8ffd34cbe9c60383c6a6ff0"
PRIOR_BASELINE = {
    "direct_astra": {
        "requests": [
            "b207896101095ec84f9c2b4808667c3ee58653996f8332c6a7489dc04db04d0a",
            "8f5c7a4a33bd94b86fcc5085107d4ba3230261abc0f2e4317724d9d0b9f1325a",
            "6e36bf486925f043ed2c506955821633ffeb6a3b1e71081e702ee3c27bc9a055",
        ],
        "events": [
            "f3b23c17063861fbb12ba181da7059018da4b548af4d9a3efe7d482691ce1d80",
            "fe25aa8548a273d0fa42ce0cafa2eb486fc7273dd6e07bb67968ecff1f93937e",
            "6241ca977a1ec86f643473824a1debb8c9262657001f4b6874a0cbfea451ae92",
        ],
        "replay": "c44371f73c0744e8a6605e7e285dfcd1518dbbb648bc96bc4cc71890211d4b55",
    },
    "hypogen": {
        "requests": [
            "9b3ea2c0a8a8dd72c01cf79fd7cfbe6f0b8b13c016245a7b630f624cad534f87",
            "d3566f1b9430a9aaa96edbf43a60f06903a763953c4b03190cfa415858ddc766",
            "824c882dceb5aea1878fbab8308bfd7d2183819232571074491f87909d78574a",
        ],
        "events": [
            "cc6f80c1f46334723d44d947cecbfe08230b200e90f6c46d3e91223db2338f84",
            "2b6e2757a713c3cac7232e84d555c8fb594bdd32d9b84373b5b3604b7d223f1e",
            "0f1100a917ece34803ce38521b92716f6adad911adcafd406973c5555ceae3a0",
        ],
        "replay": "9e916364b6526ecbc0845556af420353c67b70a591798ae43f7de9caa938d5b8",
    },
}
PRIOR_REVIEW_BASELINE = {
    "review-1": "0a44d284896e98d09532197cef7db363e83203776792f1ec74280b013da65ee6",
    "review-2": "dbf58e41b982710ce3722bc2fde1cb228fdd4c4e9a0028b680a62ba4f21301ec",
}


@pytest.fixture
def frozen_claim_repo(tmp_path, monkeypatch):
    original, copied = trial.REPO, tmp_path / "frozen-claim-repository"
    for name in trial.sealed_files(2, POLICY):
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / name, target)
    gitdir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"],
                                    cwd=original, text=True).strip()
    (copied / ".git").write_text(f"gitdir: {gitdir}\n")
    monkeypatch.setattr(trial, "REPO", copied)
    return copied


def prepare(tmp_path):
    source = save(tmp_path / "synthetic-input.json", dataset())
    root = tmp_path / "trial"
    trial.prepare(source, root, fixture=True, action_contract_version=2, generation_policy=POLICY)
    return root


def deliver_synthetic(root, ident, raw):
    """Exercise full sealed handoff bytes without invoking an experimental worker."""
    trial.register_dispatch(root, ident, f"synthetic-{ident}")
    launch = handoff.prepare_handoff(root, ident)
    chunks = [handoff.read_handoff(launch["job"], launch["expected_seal"], offset=offset,
                                  limit=24000)["text"]
              for offset in range(0, launch["request_characters"], 24000)]
    assert "".join(chunks) == (root / "requests" / f"{ident}.json").read_text()
    path = Path(launch["response_path"])
    # Noncanonical whitespace deliberately tests literal raw preservation.
    text = json.dumps(raw, ensure_ascii=False, indent=2).replace("\n", "\r\n") + "\r\n  "
    with path.open("xb") as stream:
        stream.write(text.encode("utf-8"))
    assert handoff.response_path(launch["job"], launch["expected_seal"]) == path
    ingest = trial.ingest_review if ident in trial.ROUND_IDS else trial.ingest_generation
    result = ingest(root, ident, path)
    serial = len(trial.dispatches(root))
    assert trial.read(root / "attempt-raw" / f"{serial:03}.json")["response_text"] == text
    assert result["raw_text_sha256"] == sha256(text.encode("utf-8")).hexdigest()
    assert path.read_bytes() == text.encode("utf-8")


@pytest.fixture
def completed(tmp_path, frozen_claim_repo):
    root = prepare(tmp_path)
    for stage in range(3):
        for arm in core.ARMS:
            ident = trial.request_id(arm, stage)
            packet = trial.read(root / "requests" / f"{ident}.json")
            deliver_synthetic(root, ident, scripted_response(packet))
        if stage < 2:
            trial.advance(root)
    trial.freeze_evaluation(root)
    for ident in trial.ROUND_IDS:
        packet = trial.read(root / "requests" / f"{ident}.json")
        mapping = trial.read(root / "private" / f"{ident}-map.json")
        deliver_synthetic(root, ident, scripted_review(packet, mapping))
    trial.report(root)
    return root


@pytest.mark.parametrize("version", [1, 2])
def test_original_request_event_replay_and_reviews_remain_byte_compatible(version):
    replays, fingerprints, _ = core_run(version=version)
    for arm in core.ARMS:
        assert fingerprints[arm] == LEGACY_BASELINE[f"v{version}/{arm}"]
    packets = review.make_review_packets(dataset(), replays, "Synthetic compatibility rubric.")
    assert {k: core.digest(v) for k, v in packets.items()} == LEGACY_BASELINE[f"v{version}/reviews"]


def test_prior_independent_policy_matches_preimplementation_fingerprints():
    replays, fingerprints, _ = core_run(policy=PRIOR_POLICY)
    assert fingerprints == PRIOR_BASELINE
    packets = review.make_review_packets(dataset(), replays, "Synthetic compatibility rubric.")
    assert {k: core.digest(v) for k, v in packets.items()} == PRIOR_REVIEW_BASELINE


@pytest.mark.parametrize("prior", ["original", PRIOR_POLICY])
def test_replacement_changes_only_hypogen_instruction_at_all_three_stages(prior):
    _, _, before = core_run(policy=prior)
    _, _, after = core_run(policy=POLICY)
    for arm in core.ARMS:
        for stage in range(3):
            old, new = before[arm, stage], after[arm, stage]
            assert "generation_policy" not in new
            if arm == "direct_astra":
                assert core.canonical(new) == core.canonical(old)
                continue
            assert new["instruction"] == core.BASE_INSTRUCTION + ACTION_CONTRACT_INSTRUCTION + policy.instruction(stage)
            assert new["instruction"] != old["instruction"]
            for legacy_text in (core.TREE_PROMPT, core.SUGGESTION_PROMPT, INDEPENDENT_ANTECEDENTS_SUFFIX):
                assert legacy_text not in new["instruction"]
            assert {k: v for k, v in new.items() if k not in ("instruction", "request_sha256")} == {
                k: v for k, v in old.items() if k not in ("instruction", "request_sha256")}


def test_new_policy_docs_match_exact_guidance_and_inventories_are_opt_in():
    for version in (1, 2):
        assert not set(trial.CLAIM_EVIDENCE_POLICY_FILES) & set(trial.sealed_files(version))
    assert trial.sealed_files(2, PRIOR_POLICY) == trial.sealed_files(2) + trial.GENERATION_POLICY_FILES
    assert trial.sealed_files(2, POLICY) == trial.sealed_files(2) + trial.CLAIM_EVIDENCE_POLICY_FILES
    assert not set(trial.GENERATION_POLICY_FILES) & set(trial.sealed_files(2, POLICY))
    text = (trial.REPO / trial.CLAIM_EVIDENCE_DOCS / "policy.md").read_text()
    assert [line[2:] for line in text.splitlines() if line.startswith("> ")] == [
        policy.COMMON_POLICY, *policy.STAGE_POLICIES]


@pytest.mark.parametrize("stage", [True, -1, 3, "0", None])
def test_stage_instruction_rejects_unknown_or_coerced_stage(stage):
    with pytest.raises(ValueError, match="stage must be the integer"):
        policy.instruction(stage)


def test_new_policy_requires_explicit_v2_at_public_entries_before_writes(tmp_path):
    raw = scripted_response(core.build_request(dataset(), "hypogen", [], action_contract_version=2,
                                              generation_policy=POLICY))
    for method, args in ((core.build_request, (dataset(), "hypogen", [])),
                         (core.accept_response, (dataset(), "hypogen", [], raw)),
                         (core.replay, (dataset(), "hypogen", []))):
        with pytest.raises(ValueError, match="requires action_contract_version=2"):
            method(*args, generation_policy=POLICY)
    with pytest.raises(ValueError, match="requires action_contract_version=2"):
        trial.prepare(tmp_path / "unread.json", tmp_path / "blocked", fixture=True, generation_policy=POLICY)
    assert not (tmp_path / "blocked").exists()


@pytest.mark.parametrize("alias", ["claim-evidence-obligations-v1", "claim_evidence_obligations", "CLAIM_EVIDENCE_OBLIGATIONS_V1"])
def test_unknown_policy_aliases_are_not_silently_selected(tmp_path, alias):
    with pytest.raises(ValueError, match="generation_policy"):
        trial.prepare(tmp_path / "unread.json", tmp_path / "blocked", fixture=True,
                      action_contract_version=2, generation_policy=alias)
    assert not (tmp_path / "blocked").exists()


def test_cli_selects_new_policy_and_seals_only_its_method_files(tmp_path, frozen_claim_repo, monkeypatch, capsys):
    source = save(tmp_path / "synthetic-input.json", dataset())
    root = tmp_path / "cli-trial"
    monkeypatch.setattr("sys.argv", ["fresh-generation-check", "prepare", "--out", str(root),
                                    "--dataset", str(source), "--fixture", "--action-contract-version", "2",
                                    "--generation-policy", POLICY])
    trial.main()
    seal = json.loads(capsys.readouterr().out)
    assert seal["generation_policy"] == POLICY
    assert set(seal["sealed_files"]) == set(trial.sealed_files(2, POLICY))
    assert trial.verify(root)["generation_policy"] == POLICY
    assert trial.dispatches(root) == []


@pytest.mark.parametrize("prior", ["original", PRIOR_POLICY])
def test_legacy_paths_do_not_import_new_module(monkeypatch, prior):
    native_import = builtins.__import__

    def without_new_policy(name, *args, **kwargs):
        if name == "benchmarks.fresh_generation_claim_evidence_policy":
            raise ImportError("New opt-in policy deliberately unavailable")
        return native_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_new_policy)
    core_run(policy=prior)
    with pytest.raises(ImportError, match="deliberately unavailable"):
        core.build_request(dataset(), "hypogen", [], action_contract_version=2, generation_policy=POLICY)


@pytest.mark.parametrize("source,destination", [
    (POLICY, "original"), (POLICY, PRIOR_POLICY), ("original", POLICY), (PRIOR_POLICY, POLICY),
])
def test_hypogen_answers_and_histories_cannot_cross_policy_boundaries(source, destination):
    packet = core.build_request(dataset(), "hypogen", [], action_contract_version=2, generation_policy=source)
    raw = scripted_response(packet)
    with pytest.raises(ValueError, match="request hash"):
        core.accept_response(dataset(), "hypogen", [], raw, action_contract_version=2, generation_policy=destination)
    for method in (core.build_request, core.replay):
        with pytest.raises(ValueError, match="request hash"):
            method(dataset(), "hypogen", [raw], action_contract_version=2, generation_policy=destination)


def test_private_references_notes_eligibility_and_future_evidence_stay_hidden():
    packet = core.build_request(private_marker_dataset(), "hypogen", [], action_contract_version=2,
                                generation_policy=POLICY)
    serialized = json.dumps(packet)
    for hidden in ("PRIVATE TASK REFERENCE", "PRIVATE QUALITY ELIGIBILITY", "PRIVATE QUESTION ELIGIBILITY",
                   "PRIVATE AUTHOR NOTES", "PRIVATE FUTURE EXCERPT", "task_reference", "review_eligibility", "retrieved_at"):
        assert hidden not in serialized


def test_blind_packets_omit_policy_and_are_identical_for_identical_delivered_content():
    new, _, _ = core_run(policy=POLICY)
    prior, _, _ = core_run(policy=PRIOR_POLICY)
    packets = review.make_review_packets(dataset(), new, "Synthetic compatibility rubric.")
    assert packets == review.make_review_packets(dataset(), prior, "Synthetic compatibility rubric.")
    serialized = json.dumps({key: value["packet"] for key, value in packets.items()}, ensure_ascii=False)
    for hidden in (POLICY, "generation_policy", policy.COMMON_POLICY, '"arm"'):
        assert hidden not in serialized


@pytest.mark.parametrize("change", ["mixed_policy", "remove_all", "event_only"])
def test_blind_reconstruction_rejects_policy_reinterpretation(change):
    replays, _, _ = core_run(policy=POLICY)
    altered = deepcopy(replays)
    if change == "mixed_policy":
        altered["direct_astra"]["generation_policy"] = PRIOR_POLICY
    elif change == "event_only":
        altered["hypogen"]["events"][1]["generation_policy"] = PRIOR_POLICY
    else:
        for replayed in altered.values():
            replayed.pop("generation_policy")
            for event in replayed["events"]:
                event.pop("generation_policy")
    with pytest.raises(ValueError):
        review.make_review_packets(dataset(), altered, "Synthetic compatibility rubric.")


def test_zero_candidates_still_update_all_shared_targets_and_preserve_legal_actions():
    data, past = dataset(), []
    for stage in range(3):
        packet = core.build_request(data, "hypogen", past, action_contract_version=2, generation_policy=POLICY)
        raw = scripted_response(packet)
        if stage == 0:
            raw["cases"][0]["hypotheses"] = []
            raw["cases"][0]["gaps"] = ["Synthetic fixture abstains; no model or semantic judgment is implied."]
        past.append(raw)
    result = core.replay(data, "hypogen", past, action_contract_version=2, generation_policy=POLICY)
    assert result["views"]["FIX-1"]["initial_hypotheses"] == []
    for event in result["events"]:
        row = event["accepted_cases"]["FIX-1"]
        assert row["hypotheses"] == row["hypothesis_updates"] == []
        assert len(row["task_findings"]) == len(data["cases"][0]["task_targets"])
        assert event["invalid_action_cases"] == []
    assert result["events"][0]["receipts"]["FIX-1"]["status"] == "new_evidence"
    assert result["final_task_scores"]["FIX-1"]["correct_resolution_at_2"] is True
    assert result["semantic_verified"] is False


def test_unknown_direction_is_allowed_but_policy_does_not_semantically_repair_answers():
    packet = core.build_request(dataset(), "hypogen", [], action_contract_version=2, generation_policy=POLICY)
    raw = scripted_response(packet)
    card = raw["cases"][0]["hypotheses"][0]["case"]
    card["direction"] = "unknown"
    card["conditions"] = ["The future outcome improves."]
    card["prediction"] = "The future outcome improves."
    raw["cases"][0]["task_findings"][0]["reason"] = "Synthetic overclaim kept literally for semantic review."
    original = deepcopy(raw)
    event = core.accept_response(dataset(), "hypogen", [], raw, action_contract_version=2, generation_policy=POLICY)
    assert raw == original and event["response"] == original
    assert event["accepted_cases"]["FIX-1"]["hypotheses"] == original["cases"][0]["hypotheses"]
    assert event["accepted_cases"]["FIX-1"]["task_findings"] == original["cases"][0]["task_findings"]
    assert event["candidate_gate_changed_cases"] == []
    assert event["semantic_verified"] is False


@pytest.mark.parametrize("violation", ["rewrite_candidate", "missing_update", "future_citation"])
def test_new_guidance_cannot_bypass_existing_update_and_citation_contracts(violation):
    data = dataset()
    packet = core.build_request(data, "hypogen", [], action_contract_version=2, generation_policy=POLICY)
    first = scripted_response(packet)
    packet = core.build_request(data, "hypogen", [first], action_contract_version=2, generation_policy=POLICY)
    raw = scripted_response(packet)
    row = raw["cases"][0]
    if violation == "rewrite_candidate":
        row["hypotheses"] = deepcopy(first["cases"][0]["hypotheses"])
    elif violation == "missing_update":
        row["hypothesis_updates"] = []
    else:
        row["task_findings"][0]["evidence_ids"] = ["unknown-future-source"]
    with pytest.raises(ValueError):
        core.accept_response(data, "hypogen", [first], raw, action_contract_version=2, generation_policy=POLICY)


def test_new_policy_preserves_invalid_action_receipt_without_repair():
    packet = core.build_request(dataset(), "hypogen", [], action_contract_version=2, generation_policy=POLICY)
    raw = scripted_response(packet, {("hypogen", 0, "FIX-1"): ("wait", None)})
    original = deepcopy(raw)
    event = core.accept_response(dataset(), "hypogen", [], raw, action_contract_version=2, generation_policy=POLICY)
    assert event["response"] == original
    assert event["receipts"]["FIX-1"]["status"] == "invalid_action"
    assert event["receipts"]["FIX-1"]["consumed_action"] is True
    assert event["receipts"]["FIX-1"]["new_evidence_ids"] == []
    assert event["accepted_cases"]["FIX-1"]["next_question"] == original["cases"][0]["next_question"]


def test_full_fixture_binds_policy_preserves_raw_and_never_claims_live_success(completed):
    assert trial.verify(completed) == {
        "action_contract_version": 2, "generation_policy": POLICY, "integrity_verified": True,
        "semantic_verified": False, "delivery_complete": True, "pending_worker_records": 0}
    for relative in ("trial-seal.json", "evaluation-seal.json", "stage-seals/stage-0.json",
                     "stage-seals/stage-1.json", "stage-seals/stage-2.json"):
        assert trial.read(completed / relative)["generation_policy"] == POLICY
    for row in trial.dispatches(completed):
        assert row["generation_policy"] == POLICY
        assert trial.read(completed / "attempt-results" / f"{row['serial']:03}.json")["generation_policy"] == POLICY
    result = trial.read(completed / "summary-public.json")
    assert result["generation_policy"] == POLICY
    assert result["registered_worker_starts"] == 8 and result["experimental_worker_starts"] == 0
    assert result["delivery_complete"] and result["operational_or_format_retries"] == 0
    assert not result["pilot_gate"]["passed"] and not result["pilot_gate"]["formal_success"]
    assert not result["confirmation_ready"] and not result["production_adoption"]
    assert not result["provider_output_origin_verified"]
    for key in ("provider_calls", "provider_tokens", "provider_cost_usd", "provider_snapshot",
                "provider_inference_latency_seconds"):
        assert result[key] is None
    with pytest.raises(ValueError, match="already accepted"):
        trial.register_dispatch(completed, "review-1", "not-a-new-worker")


@pytest.mark.parametrize("artifact", [
    "trial-seal.json", "stage-seals/stage-1.json", "dispatches/001.json",
    "events/hypogen-s1.json", "attempt-results/001.json", "evaluation-seal.json", "summary-public.json",
])
def test_policy_metadata_tampering_rejected_even_if_local_seal_recomputed(completed, artifact):
    path = completed / artifact
    value = trial.read(path)
    value["generation_policy"] = PRIOR_POLICY
    if "seal_sha256" in value:
        value = trial._seal({k: v for k, v in value.items() if k != "seal_sha256"})
    save(path, value)
    with pytest.raises(ValueError):
        trial.verify(completed)


@pytest.mark.parametrize("artifact", trial.CLAIM_EVIDENCE_POLICY_FILES)
def test_new_policy_source_and_each_method_document_are_sealed(tmp_path, frozen_claim_repo, artifact):
    root = prepare(tmp_path)
    path = frozen_claim_repo / artifact
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Frozen implementation/protocol changed"):
        trial.verify(root)


def test_failure_receipt_uses_new_policy_and_rejects_pending_scope_mismatch(tmp_path, frozen_claim_repo):
    root = prepare(tmp_path)
    trial.register_dispatch(root, "hypogen-s0", "synthetic-failure")
    path = root / "dispatches/001.json"
    dispatch = trial.read(path)
    save(path, {**dispatch, "generation_policy": PRIOR_POLICY})
    with pytest.raises(ValueError, match="generation-policy mismatch"):
        trial.record_failure(root, "hypogen-s0", "Synthetic failure.")
    assert not (root / "attempt-results/001.json").exists()
    save(path, dispatch)
    result = trial.record_failure(root, "hypogen-s0", "Synthetic failure.")
    assert result["generation_policy"] == POLICY
    assert trial.verify(root)["pending_worker_records"] == 0
