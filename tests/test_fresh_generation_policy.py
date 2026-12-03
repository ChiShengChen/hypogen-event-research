"""P3-08 synthetic engineering tests; no model calls or quality experiment."""

import builtins
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_handoff as handoff
from benchmarks import fresh_generation_review as review
from benchmarks import fresh_generation_trial as trial
from benchmarks.fresh_generation_policy import INDEPENDENT_ANTECEDENTS_POLICY, INDEPENDENT_ANTECEDENTS_SUFFIX
from tests.test_fresh_generation_action_trial import save, scripted_response, scripted_review
from tests.test_fresh_generation_review import dataset

POLICY = "independent_antecedents_v1"
BASE_COMMIT = "0985e06d0e19feaa84be8919197fa66998c3e9c6"
# Captured from BASE_COMMIT before implementation, using the same existing
# synthetic input/answer builders. These are compatibility hashes, not scores.
LEGACY_BASELINE = {
    "v1/direct_astra": {
        "requests": [
            "c695a2cfdd90fa62a5ab32ab2c1e3ca020e10edfebd2066e14e7f2b81f7829e1",
            "22f05a90f3013d526f8ba9c9b2992254385c85c2ce09ed861624937ddd76b13a",
            "b1023fe39175aea4d5a7f1853247dc8c5ef2f4fe93ec54e3ef40259fa18ad7e1"
        ],
        "events": [
            "093fed15d67310c79acf730850db4f9fd56d451ea0d3bf75fd0121b95d036583",
            "9d9ba9f434ed7f87ad157bfacecb528c46f956b08d8b866329a24ed0fe8bdc8f",
            "4772e252128e9e4b57a0f1e5a298cb58120248c6d26a8484c16c3fe9f8c22bbd"
        ],
        "replay": "7170581356062293efa34f8be87c405d1577f4d9d22d90664958b67263d9a57a"
    },
    "v1/hypogen": {
        "requests": [
            "49c9c8fa7d71c44a423d851d818afcbd745ee24b513eeb0f961ec4d739dd775e",
            "a0d4ff7b22ac83d938efd62c2b1a08c32144bd56264ebae3fefa4c099d0a1516",
            "0d6b6982e89671ebd802cfc5cd4ef13181c068909d440e913a2dfb0544ac3ae3"
        ],
        "events": [
            "dbb8d588a15932d528a0f376f8690657b609335e959a9cf027529905e34f9fd3",
            "799a20e5cc732845cd5e9d395a55dbcaa6588105fca06527eb7d64156b76a447",
            "e32859acbae27312b072e5c4808aaf6a520e1c043a4c85f1279ec5944b2e3b81"
        ],
        "replay": "f03bf786a8c4b1e79f9e21a95631ac2689d69541d8640b5921b91891e986e869"
    },
    "v1/reviews": {
        "review-1": "b38ae698cabbe2c4dee7a559d4f4841ed6de93a9891f859ba53f127b4e93b47c",
        "review-2": "970125a33bd180375979d9c3f9cf074e108aedadb51025c0c32a57f4872fe21b"
    },
    "v2/direct_astra": {
        "requests": [
            "b207896101095ec84f9c2b4808667c3ee58653996f8332c6a7489dc04db04d0a",
            "8f5c7a4a33bd94b86fcc5085107d4ba3230261abc0f2e4317724d9d0b9f1325a",
            "6e36bf486925f043ed2c506955821633ffeb6a3b1e71081e702ee3c27bc9a055"
        ],
        "events": [
            "ef3edaa26998f79a577544d7c94a072075aa801f3b72e39affc5d52f5320a1fb",
            "f330cd1d70836aa09d3e3c35f562110d8b85a50cb8e7e552996a6d51151da903",
            "a17bb0f142b9de3d41b275b393458f41445db796a190a93b568f565b18a24b62"
        ],
        "replay": "bb16d220d0031ef74e492c707f4e4dde5ffbe5a379cf72c0451d31abf26c2755"
    },
    "v2/hypogen": {
        "requests": [
            "910e383079c7c0799ff0ef239bd19df70b45a56b01eaf43b3db2cdf950e9b7a3",
            "d3566f1b9430a9aaa96edbf43a60f06903a763953c4b03190cfa415858ddc766",
            "824c882dceb5aea1878fbab8308bfd7d2183819232571074491f87909d78574a"
        ],
        "events": [
            "383fc6eee348ecf6a838f2afcd703302e72046b72327175ca011e51cc84ee99f",
            "04d05dd3ca11abfeb8c0ccf28ec39cb17e0cc9f77364a6d27ff034e72781fd93",
            "586dbf3c414b722aa35aec90e095911e2a09b96f0ed9962593c867a48e2d63c0"
        ],
        "replay": "d08d48f0929d7aa8c9c182f69fcd9f0d032d0ce7115e3899fa9263987787df33"
    },
    "v2/reviews": {
        "review-1": "0a44d284896e98d09532197cef7db363e83203776792f1ec74280b013da65ee6",
        "review-2": "dbf58e41b982710ce3722bc2fde1cb228fdd4c4e9a0028b680a62ba4f21301ec"
    }
}


def core_run(*, version=2, policy="original"):
    replays, fingerprints, packets = {}, {}, {}
    for arm in core.ARMS:
        past, request_hashes, event_hashes = [], [], []
        for stage in range(3):
            packet = core.build_request(dataset(), arm, past, action_contract_version=version,
                                        generation_policy=policy)
            packets[arm, stage] = packet
            request_hashes.append(packet["request_sha256"])
            raw = scripted_response(packet)
            event = core.accept_response(dataset(), arm, past, raw, action_contract_version=version,
                                         generation_policy=policy)
            event_hashes.append(core.digest(event))
            past.append(raw)
        replays[arm] = core.replay(dataset(), arm, past, action_contract_version=version,
                                   generation_policy=policy)
        fingerprints[arm] = {"requests": request_hashes, "events": event_hashes,
                             "replay": core.digest(replays[arm])}
    return replays, fingerprints, packets


@pytest.fixture
def frozen_policy_repo(tmp_path, monkeypatch):
    original, copied = trial.REPO, tmp_path / "frozen-policy-repository"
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


def finish(root):
    for stage in range(3):
        for arm in core.ARMS:
            ident = trial.request_id(arm, stage)
            packet = trial.read(root / "requests" / f"{ident}.json")
            trial.register_dispatch(root, ident, f"synthetic-{ident}")
            raw = scripted_response(packet)
            if stage == 0:
                launch = handoff.prepare_handoff(root, ident)
                read = handoff.read_handoff(launch["job"], launch["expected_seal"], offset=0, limit=24000)
                assert read["text"] == (root / "requests" / f"{ident}.json").read_text()[:24000]
                path = Path(launch["response_path"])
                with path.open("x", encoding="utf-8") as stream:
                    stream.write(json.dumps(raw, ensure_ascii=False, indent=2) + "\n")
                assert handoff.response_path(launch["job"], launch["expected_seal"]) == path
            else:
                path = save(root.parent / "incoming" / f"{ident}.json", raw)
            original_text = path.read_text()
            trial.ingest_generation(root, ident, path)
            serial = len(trial.dispatches(root))
            assert trial.read(root / "attempt-raw" / f"{serial:03}.json")["response_text"] == original_text
        if stage < 2:
            trial.advance(root)
    trial.freeze_evaluation(root)
    for ident in trial.ROUND_IDS:
        packet = trial.read(root / "requests" / f"{ident}.json")
        mapping = trial.read(root / "private" / f"{ident}-map.json")
        path = save(root.parent / "incoming" / f"{ident}.json", scripted_review(packet, mapping))
        trial.register_dispatch(root, ident, f"synthetic-{ident}")
        trial.ingest_review(root, ident, path)
    return trial.report(root)


@pytest.fixture
def completed(tmp_path, frozen_policy_repo):
    root = prepare(tmp_path)
    finish(root)
    return root


@pytest.mark.parametrize("version", [1, 2])
def test_original_matches_frozen_request_event_replay_and_review_hashes(version):
    replays, actual, _ = core_run(version=version)
    for arm in core.ARMS:
        assert actual[arm] == LEGACY_BASELINE[f"v{version}/{arm}"]
        assert "generation_policy" not in replays[arm]
        past = [event["response"] for event in replays[arm]["events"]]
        for stage in range(3):
            assert core.build_request(dataset(), arm, past[:stage], action_contract_version=version) == (
                core.build_request(dataset(), arm, past[:stage], action_contract_version=version,
                                   generation_policy="original"))
        assert core.replay(dataset(), arm, past, action_contract_version=version) == replays[arm]
    packets = review.make_review_packets(dataset(), replays, "Synthetic compatibility rubric.")
    assert {k: core.digest(v) for k, v in packets.items()} == LEGACY_BASELINE[f"v{version}/reviews"]


@pytest.mark.parametrize("version,count,digest", [
    (1, 45, "f2c2aecd20c0b9d3087dad9ac15db858241cbc86d63fe6da78174914640702d4"),
    (2, 51, "b20dafd70b0a954937722bdfc76b03d4523454962dd0cb1cdc49e4d69c229725"),
])
def test_original_seal_inventory_unchanged_and_policy_files_are_opt_in(version, count, digest):
    original = trial.sealed_files(version)
    assert len(original) == count and core.digest(original) == digest
    assert original == trial.sealed_files(version, "original")
    assert not set(trial.GENERATION_POLICY_FILES) & set(original)
    assert trial.sealed_files(2, POLICY) == trial.sealed_files(2) + trial.GENERATION_POLICY_FILES


@pytest.mark.parametrize("policy", [None, True, False, "", "independent-antecedents-v1", 0, {}, ["original"]])
def test_policy_is_strict_at_public_entries_and_prepare_before_writes(tmp_path, policy):
    raw = scripted_response(core.build_request(dataset(), "hypogen", [], action_contract_version=2))
    for method, args in (
        (core.build_request, (dataset(), "hypogen", [])),
        (core.accept_response, (dataset(), "hypogen", [], raw)),
        (core.replay, (dataset(), "hypogen", [])),
    ):
        with pytest.raises(ValueError, match="generation_policy"):
            method(*args, action_contract_version=2, generation_policy=policy)
    with pytest.raises(ValueError, match="generation_policy"):
        trial.sealed_files(2, policy)
    with pytest.raises(ValueError, match="generation_policy"):
        trial.prepare(tmp_path / "unread.json", tmp_path / "blocked", fixture=True,
                      action_contract_version=2, generation_policy=policy)
    assert not (tmp_path / "blocked").exists()


def test_experimental_policy_requires_explicit_v2_before_writes(tmp_path):
    for method, args in ((core.build_request, (dataset(), "hypogen", [])),
                         (core.replay, (dataset(), "hypogen", []))):
        with pytest.raises(ValueError, match="requires action_contract_version=2"):
            method(*args, generation_policy=POLICY)
    with pytest.raises(ValueError, match="requires action_contract_version=2"):
        trial.prepare(tmp_path / "unread.json", tmp_path / "blocked", fixture=True,
                      generation_policy=POLICY)
    assert not (tmp_path / "blocked").exists()


def test_one_stage_zero_suffix_and_identical_direct_packets_and_blind_projection():
    old, _, old_packets = core_run()
    new, _, new_packets = core_run(policy=POLICY)
    for arm in core.ARMS:
        for stage in range(3):
            original, changed = old_packets[arm, stage], new_packets[arm, stage]
            assert "generation_policy" not in changed
            if arm == "direct_astra":
                assert core.canonical(original) == core.canonical(changed)
            elif stage == 0:
                assert changed["instruction"] == original["instruction"] + INDEPENDENT_ANTECEDENTS_SUFFIX
                assert {k: v for k, v in changed.items() if k not in ("instruction", "request_sha256")} == {
                    k: v for k, v in original.items() if k not in ("instruction", "request_sha256")}
            else:
                assert changed["instruction"] == original["instruction"]
            assert new[arm]["events"][stage]["generation_policy"] == POLICY
        assert new[arm]["generation_policy"] == POLICY
    for projections in (
        review.make_review_packets(dataset(), new, "Synthetic compatibility rubric."),
    ):
        assert projections == review.make_review_packets(dataset(), old, "Synthetic compatibility rubric.")
        serialized = json.dumps(projections["review-1"]["packet"], ensure_ascii=False)
        for forbidden in ("generation_policy", POLICY, INDEPENDENT_ANTECEDENTS_POLICY, '"arm"'):
            assert forbidden not in serialized
    policy_doc = (trial.REPO / trial.POLICY_DOCS / "policy.md").read_text()
    assert [line[2:] for line in policy_doc.splitlines() if line.startswith("> ")] == [
        INDEPENDENT_ANTECEDENTS_POLICY]


@pytest.mark.parametrize("version", [1, 2])
def test_original_does_not_import_opt_in_policy_module(monkeypatch, version):
    original_import = builtins.__import__

    def without_policy(name, *args, **kwargs):
        if name == "benchmarks.fresh_generation_policy":
            raise ImportError("Opt-in module deliberately unavailable")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_policy)
    spec = importlib.util.spec_from_file_location("fresh_generation_original_isolated", core.__file__)
    isolated = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(isolated)
    for arm in core.ARMS:
        first = scripted_response(isolated.build_request(dataset(), arm, [], action_contract_version=version))
        event = isolated.accept_response(dataset(), arm, [], first, action_contract_version=version)
        assert isolated.replay(dataset(), arm, [first], action_contract_version=version)["events"] == [event]


@pytest.mark.parametrize("source_policy", ["original", POLICY])
def test_answers_and_later_history_cannot_cross_policy_boundaries(source_policy):
    other = POLICY if source_policy == "original" else "original"
    source = core.build_request(dataset(), "hypogen", [], action_contract_version=2,
                                generation_policy=source_policy)
    raw = scripted_response(source)
    with pytest.raises(ValueError, match="request hash"):
        core.accept_response(dataset(), "hypogen", [], raw, action_contract_version=2,
                             generation_policy=other)
    for method in (core.build_request, core.replay):
        with pytest.raises(ValueError, match="request hash"):
            method(dataset(), "hypogen", [raw], action_contract_version=2, generation_policy=other)


def test_complete_fixture_binds_policy_preserves_raw_and_never_claims_live_success(completed):
    result = trial.read(completed / "summary-public.json")
    assert trial.verify(completed) == {
        "action_contract_version": 2, "generation_policy": POLICY, "integrity_verified": True,
        "semantic_verified": False, "delivery_complete": True, "pending_worker_records": 0}
    for relative in ("trial-seal.json", "evaluation-seal.json", "stage-seals/stage-0.json",
                     "stage-seals/stage-1.json", "stage-seals/stage-2.json"):
        assert trial.read(completed / relative)["generation_policy"] == POLICY
    for row in trial.dispatches(completed):
        assert row["generation_policy"] == POLICY
        assert trial.read(completed / "attempt-results" / f"{row['serial']:03}.json")["generation_policy"] == POLICY
    assert result["generation_policy"] == POLICY
    assert result["registered_worker_starts"] == 8 and result["experimental_worker_starts"] == 0
    assert result["operational_or_format_retries"] == 0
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
    "events/hypogen-s0.json", "attempt-results/001.json", "evaluation-seal.json", "summary-public.json",
])
@pytest.mark.parametrize("change", ["remove", "original", None])
def test_metadata_tampering_is_rejected_even_with_local_seal_recomputed(completed, artifact, change):
    path = completed / artifact
    value = trial.read(path)
    if change == "remove":
        value.pop("generation_policy")
    else:
        value["generation_policy"] = change
    if "seal_sha256" in value:
        value = trial._seal({k: v for k, v in value.items() if k != "seal_sha256"})
    save(path, value)
    with pytest.raises(ValueError):
        trial.verify(completed)


@pytest.mark.parametrize("artifact", trial.GENERATION_POLICY_FILES)
def test_policy_source_and_each_method_document_are_sealed(tmp_path, frozen_policy_repo, artifact):
    root = prepare(tmp_path)
    path = frozen_policy_repo / artifact
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Frozen implementation/protocol changed"):
        trial.verify(root)


@pytest.mark.parametrize("change", ["mixed", "remove_all", "explicit_null", "event_only"])
def test_blind_reconstruction_rejects_policy_reinterpretation(change):
    replays, _, _ = core_run(policy=POLICY)
    altered = deepcopy(replays)
    if change == "mixed":
        altered["direct_astra"].pop("generation_policy")
    elif change == "explicit_null":
        for replayed in altered.values():
            replayed["generation_policy"] = None
    elif change == "event_only":
        altered["hypogen"]["events"][0].pop("generation_policy")
    else:
        for replayed in altered.values():
            replayed.pop("generation_policy")
            for event in replayed["events"]:
                event.pop("generation_policy")
    with pytest.raises(ValueError):
        review.make_review_packets(dataset(), altered, "Synthetic compatibility rubric.")


def test_policy_does_not_filter_or_rewrite_a_semantically_circular_candidate():
    packet = core.build_request(dataset(), "hypogen", [], action_contract_version=2,
                                generation_policy=POLICY)
    raw = scripted_response(packet)
    card = raw["cases"][0]["hypotheses"][0]["case"]
    card["conditions"] = ["下一期同口徑單位成本下降。"]
    card["prediction"] = "下一期同口徑單位成本下降。"
    original = deepcopy(raw)
    event = core.accept_response(dataset(), "hypogen", [], raw, action_contract_version=2,
                                 generation_policy=POLICY)
    assert raw == original and event["response"] == original
    assert event["accepted_cases"]["FIX-1"]["hypotheses"] == original["cases"][0]["hypotheses"]
    assert event["candidate_gate_changed_cases"] == []
    assert not event["semantic_verified"]


def test_failure_receipt_keeps_policy_and_pending_dispatch_mismatch_prevents_failure_write(tmp_path, frozen_policy_repo):
    root = prepare(tmp_path)
    trial.register_dispatch(root, "hypogen-s0", "synthetic-failure")
    dispatch_path = root / "dispatches/001.json"
    dispatch = trial.read(dispatch_path)
    broken = {**dispatch, "generation_policy": "original"}
    save(dispatch_path, broken)
    with pytest.raises(ValueError, match="generation-policy mismatch"):
        trial.record_failure(root, "hypogen-s0", "Synthetic operational failure.")
    assert not (root / "attempt-results/001.json").exists()
    save(dispatch_path, dispatch)
    failure = trial.record_failure(root, "hypogen-s0", "Synthetic operational failure.")
    assert failure["generation_policy"] == POLICY
    assert trial.verify(root)["pending_worker_records"] == 0

