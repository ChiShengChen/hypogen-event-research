"""Synthetic delivery checks only; no model calls or experimental workers."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

import pytest

from benchmarks import fresh_generation_handoff as handoff
from benchmarks import fresh_generation_trial as trial
from tests.test_fresh_generation_action_trial import (
    frozen_repo, generate, prepare, scripted_response, scripted_review,
)


def sha(data):
    return sha256(data).hexdigest()


def snapshot(root):
    return {str(p.relative_to(root)): sha(p.read_bytes()) for p in root.rglob("*") if p.is_file()}


def request_job(root, ident="direct_astra-s0", worker="synthetic-worker"):
    trial.register_dispatch(root, ident, worker)
    return handoff.prepare_handoff(root, ident)


def reader(launch, **kwargs):
    return handoff.read_handoff(launch["job"], launch["expected_seal"], **kwargs)


def cli_read(launch, *args):
    return handoff.main(["read", "--job", launch["job"], "--expected-seal", launch["expected_seal"], *args])


def reseal(job, **changes):
    path = Path(job) / handoff.MANIFEST
    value = trial.read(path)
    body = {k: v for k, v in value.items() if k != "seal_sha256"}
    body.update(changes)
    modified = trial._seal(body)
    path.write_bytes(trial.canonical(modified) + b"\n")
    return modified["seal_sha256"]


@pytest.fixture
def pending(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    return root, request_job(root)


def test_requires_pending_dispatch_and_explicit_v2_before_writes(tmp_path, frozen_repo):
    root = prepare(tmp_path / "v2")
    with pytest.raises(handoff.HandoffError, match="pending"):
        handoff.prepare_handoff(root, "direct_astra-s0")
    assert not (root / "handoffs").exists()
    legacy = prepare(tmp_path / "v1", version=1)
    trial.register_dispatch(legacy, "direct_astra-s0", "legacy-fixture")
    with pytest.raises(handoff.HandoffError, match="version-2"):
        handoff.prepare_handoff(legacy, "direct_astra-s0")
    assert not (legacy / "handoffs").exists()


def test_exact_packet_unicode_ranges_receipts_and_original_files_unchanged(tmp_path, frozen_repo):
    root = prepare(tmp_path)
    trial.register_dispatch(root, "direct_astra-s0", "synthetic-worker")
    original = snapshot(root)
    launch = handoff.prepare_handoff(root, "direct_astra-s0")
    job = Path(launch["job"])
    raw = (root / "requests/direct_astra-s0.json").read_bytes()
    text = raw.decode("utf-8")
    assert (job / handoff.PACKET).read_bytes() == raw
    unicode_at = next(i for i, char in enumerate(text) if ord(char) > 127)
    part = reader(launch, offset=unicode_at, limit=31)
    assert part["text"] == text[unicode_at:unicode_at + 31]
    receipt = trial._check_seal(trial.read(part["receipt_path"]))
    assert receipt["packet_sha256"] == sha(raw)
    assert receipt["chunk_utf8_sha256"] == sha(part["text"].encode("utf-8"))
    assert receipt["offset"] == unicode_at and receipt["end_exclusive"] == unicode_at + 31
    assert receipt["total_characters"] == len(text)
    assert receipt["transport_completion_verified"] is receipt["model_attention_verified"] is False
    # Overlapping calls remain distinct range receipts; no sum-as-coverage claim.
    again = reader(launch, offset=unicode_at, limit=12)
    assert part["receipt_path"] != again["receipt_path"]
    assert again["text"] == part["text"][:12]
    assert all(sha((root / path).read_bytes()) == value for path, value in original.items())


def test_cli_emits_exact_chunk_only_without_added_newline(pending, capsys):
    root, launch = pending
    text = (root / "requests/direct_astra-s0.json").read_bytes().decode("utf-8")
    assert cli_read(launch, "--offset", "7", "--limit", "41") == 0
    captured = capsys.readouterr()
    assert captured.out == text[7:48] and captured.err == ""


def test_fixed_response_path_preserves_bytes_for_native_ingest_then_job_is_stale(pending):
    root, launch = pending
    packet = trial.read(root / "requests/direct_astra-s0.json")
    original = (json.dumps(scripted_response(packet), ensure_ascii=False, indent=2)
                .replace("\n", "\r\n") + "\r\n  ").encode("utf-8")
    output = Path(launch["response_path"])
    with output.open("xb") as stream:
        stream.write(original)
    source = handoff.response_path(launch["job"], launch["expected_seal"])
    assert source == output and source.read_bytes() == original
    # Path verification does not imply the worker read or understood the packet.
    assert list((Path(launch["job"]) / handoff.READS).iterdir()) == []
    accepted = trial.ingest_generation(root, "direct_astra-s0", source)
    assert accepted["status"] == "accepted" and accepted["raw_text_sha256"] == sha(original)
    assert trial.read(root / "attempt-raw/001.json")["response_text"].encode("utf-8") == original
    assert output.read_bytes() == original
    with pytest.raises(handoff.HandoffError, match="pending"):
        reader(launch)


def test_invalid_answer_is_not_repaired_or_prevalidated_by_response_path(pending):
    root, launch = pending
    path = Path(launch["response_path"])
    original = b"This is intentionally not a JSON answer.\r\n"
    path.write_bytes(original)
    assert handoff.response_path(launch["job"], launch["expected_seal"]) == path
    with pytest.raises(ValueError):
        trial.ingest_generation(root, "direct_astra-s0", path)
    assert trial.read(root / "attempt-results/001.json")["status"] == "failed"
    assert trial.read(root / "attempt-raw/001.json")["response_text"].encode() == original
    assert path.read_bytes() == original


def test_job_is_exclusive_and_cannot_overwrite_packet_response_or_receipts(pending):
    root, launch = pending
    Path(launch["response_path"]).write_bytes(b"existing literal output")
    reader(launch, limit=17)
    before = snapshot(root)
    with pytest.raises(handoff.HandoffError, match="exclusive"):
        handoff.prepare_handoff(root, "direct_astra-s0")
    assert snapshot(root) == before


@pytest.mark.parametrize("field,value", [
    ("worker", "another-worker"), ("dispatch_serial", 2),
    ("request_id", "hypogen-s0"), ("scope_file", "stage-seals/stage-2.json"),
    ("reader_source_sha256", "0" * 64), ("version", True), ("created_at", False),
])
def test_resealed_wrong_identity_rejected_even_with_its_new_external_seal(pending, field, value):
    _, launch = pending
    changed = reseal(launch["job"], **{field: value})
    with pytest.raises(handoff.HandoffError):
        handoff.read_handoff(launch["job"], changed)
    assert list((Path(launch["job"]) / handoff.READS).iterdir()) == []


def test_integer_bindings_cannot_be_replaced_by_equal_floats(pending):
    _, launch = pending
    manifest = trial.read(Path(launch["job"]) / handoff.MANIFEST)
    changed = reseal(launch["job"], packet_bytes=float(manifest["packet_bytes"]))
    with pytest.raises(handoff.HandoffError, match="bindings"):
        handoff.read_handoff(launch["job"], changed)


def test_external_seal_is_required_and_old_seal_rejects_resealed_manifest(pending, capsys):
    _, launch = pending
    reseal(launch["job"], worker="wrong-worker")
    assert cli_read(launch) == 2
    result = capsys.readouterr()
    assert result.out == "" and result.err == "Handoff rejected; no request content emitted.\n"
    for invalid in (None, True, "", "a" * 63, "A" * 64, " " + launch["expected_seal"]):
        with pytest.raises(handoff.HandoffError, match="SHA-256"):
            handoff.read_handoff(launch["job"], invalid)


@pytest.mark.parametrize("target", ["packet", "source", "manifest"])
def test_tampered_packet_source_or_malformed_manifest_never_reaches_stdout(pending, capsys, target):
    root, launch = pending
    paths = {"packet": Path(launch["job"]) / handoff.PACKET,
             "source": root / "requests/direct_astra-s0.json",
             "manifest": Path(launch["job"]) / handoff.MANIFEST}
    paths[target].write_bytes(b'{"PRIVATE-REFERENCE-SENTINEL":invalid JSON}')
    assert cli_read(launch) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "PRIVATE" not in captured.err and "Traceback" not in captured.err
    assert list((Path(launch["job"]) / handoff.READS).iterdir()) == []


@pytest.mark.parametrize("substitute", [True, False])
def test_another_valid_request_never_substitutes_for_the_literal_job_packet(pending, capsys, substitute):
    root, launch = pending
    selected = Path(launch["job"]) / handoff.PACKET
    other = (root / "requests/hypogen-s0.json").read_bytes()
    assert other != selected.read_bytes()
    if substitute:
        selected.write_bytes(other)
    else:
        selected.unlink()
    assert cli_read(launch) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == "Handoff rejected; no request content emitted.\n"
    assert list((Path(launch["job"]) / handoff.READS).iterdir()) == []


@pytest.mark.parametrize("field,value", [("worker", "retargeted"), ("request_sha256", "0" * 64)])
def test_changed_pending_dispatch_rejected_by_full_native_verification_or_binding(pending, field, value):
    root, launch = pending
    path = root / "dispatches/001.json"
    row = trial.read(path); row[field] = value
    path.write_bytes(trial.canonical(row) + b"\n")
    with pytest.raises(handoff.HandoffError):
        reader(launch)


def test_failed_and_retried_old_job_remains_stale_while_new_pending_job_works(pending):
    root, old = pending
    trial.record_failure(root, "direct_astra-s0", "Synthetic operational failure")
    with pytest.raises(handoff.HandoffError, match="pending"):
        reader(old)
    new = request_job(root, worker="second-synthetic-worker")
    assert new["job"] != old["job"]
    with pytest.raises(handoff.HandoffError, match="stale|bindings"):
        reader(old)
    assert reader(new, limit=20)["text"]


def test_copy_to_another_trial_is_not_a_new_valid_delivery(tmp_path, frozen_repo):
    a, b = prepare(tmp_path / "a"), prepare(tmp_path / "b")
    launch = request_job(a)
    trial.register_dispatch(b, "direct_astra-s0", "synthetic-worker")
    moved = b / "handoffs" / Path(launch["job"]).name
    shutil.copytree(launch["job"], moved)
    with pytest.raises(handoff.HandoffError, match="moved|retargeted"):
        handoff.read_handoff(moved, launch["expected_seal"])
    assert not list((moved / handoff.READS).iterdir())


@pytest.mark.parametrize("target", [
    "job", "manifest", "packet", "reads", "response", "source", "trial_seal", "scope", "dispatch",
])
def test_same_content_symlinks_are_rejected_before_any_packet_output(pending, tmp_path, capsys, target):
    root, launch = pending
    job = Path(launch["job"])
    paths = {"job": job, "manifest": job / handoff.MANIFEST, "packet": job / handoff.PACKET,
             "reads": job / handoff.READS, "response": job / handoff.RESPONSE,
             "source": root / "source-snapshot.json", "trial_seal": root / "trial-seal.json",
             "scope": root / "stage-seals/stage-0.json", "dispatch": root / "dispatches/001.json"}
    path = paths[target]
    if target == "response": path.write_bytes(b"literal response")
    destination = tmp_path / "symlink-target"
    path.rename(destination)
    path.symlink_to(destination, target_is_directory=destination.is_dir())
    assert cli_read(launch) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and "Traceback" not in captured.err


@pytest.mark.parametrize("offset,limit", [(True, 10), (-1, 10), (0, True), (0, 0), (0, 24001), (0.0, 10)])
def test_ranges_are_strict_and_rejections_create_no_receipt(pending, offset, limit):
    _, launch = pending
    with pytest.raises(handoff.HandoffError, match="range"):
        reader(launch, offset=offset, limit=limit)
    with pytest.raises(handoff.HandoffError, match="outside"):
        reader(launch, offset=launch["request_characters"], limit=1)
    assert list((Path(launch["job"]) / handoff.READS).iterdir()) == []


def test_emission_uses_the_same_verified_buffer_without_reopening(pending, monkeypatch):
    _, launch = pending
    path = Path(launch["job"]) / handoff.PACKET
    original = path.read_bytes()
    original_reader = handoff._bytes
    calls = 0
    def swap_after_read(selected):
        nonlocal calls
        value = original_reader(selected)
        if Path(selected) == path:
            calls += 1
            path.write_bytes(b"UNVERIFIED SUBSTITUTE THAT MUST NOT BE EMITTED")
        return value
    monkeypatch.setattr(handoff, "_bytes", swap_after_read)
    result = reader(launch, limit=81)
    assert calls == 1 and result["text"] == original.decode("utf-8")[:81]
    assert result["receipt"]["packet_sha256"] == sha(original)


def test_native_exception_and_native_streams_cannot_disclose_private_material(pending, monkeypatch, capsys):
    _, launch = pending
    def failing_verify(_):
        print("PRIVATE-STDOUT-SENTINEL")
        print("PRIVATE-STDERR-SENTINEL", file=sys.stderr)
        raise ValueError("PRIVATE-PYDANTIC-input_value-SENTINEL")
    monkeypatch.setattr(trial, "verify", failing_verify)
    assert cli_read(launch) == 2
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == "Handoff rejected; no request content emitted.\n"


def test_review_delivery_preserves_only_the_sealed_anonymous_packet(tmp_path, frozen_repo, capsys):
    root = prepare(tmp_path)
    generate(root)
    launch = request_job(root, ident="review-1", worker="SENSITIVE_CONTROLLER_WORKER")
    original = (root / "requests/review-1.json").read_bytes().decode("utf-8")
    outputs = []
    for offset in range(0, len(original), handoff.DEFAULT_LIMIT):
        assert cli_read(launch, "--offset", str(offset)) == 0
        captured = capsys.readouterr()
        assert captured.err == ""
        outputs.append(captured.out)
    assert "".join(outputs) == original
    assert "SENSITIVE_CONTROLLER_WORKER" not in "".join(outputs)
    assert trial.read(Path(launch["job"]) / handoff.MANIFEST)["request_kind"] == "review"
    assert len(trial.dispatches(root)) == 7
    packet = trial.read(root / "requests/review-1.json")
    # This mapping and all grades are fabricated fixture data, never a live review.
    mapping = trial.read(root / "private/review-1-map.json")
    raw = (json.dumps(scripted_review(packet, mapping), ensure_ascii=False, indent=2)
           .replace("\n", "\r\n") + "\r\n  ").encode("utf-8")
    output = Path(launch["response_path"])
    output.write_bytes(raw)
    source = handoff.response_path(launch["job"], launch["expected_seal"])
    accepted = trial.ingest_review(root, "review-1", source)
    assert accepted["status"] == "accepted" and accepted["raw_text_sha256"] == sha(raw)
    assert trial.read(root / "attempt-raw/007.json")["response_text"].encode("utf-8") == raw
    assert source.read_bytes() == raw
