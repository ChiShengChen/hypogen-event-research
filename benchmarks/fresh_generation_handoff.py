"""Opt-in, exact-request delivery for an already registered v2 worker.

This helper never chooses a request by searching for filenames. A controller
creates a new job for one pending dispatch and supplies the job's seal out of
band. The reader checks the native trial and all job bindings before returning
any packet text. A receipt describes the verified character range prepared by
this helper, not transport completion, model attention or filesystem isolation.

Live job paths are intentionally fixed. Copying a job does not create a valid
new delivery. Historical trials remain replayable with the original runner;
future live protocols must separately freeze this helper and delivery policy.
No model/network calls, answer rewriting, scoring or native runner edits occur.
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any, TypedDict
from uuid import uuid4

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_trial as trial


DEFAULT_LIMIT = 12000
MAX_LIMIT = 24000
KIND = "fresh_generation_worker_handoff"
PACKET = "request.json"
RESPONSE = "response.json"
MANIFEST = "manifest.json"
READS = "reads"
BINDING_KEYS = {
    "trial_root", "trial_seal_sha256", "trial_seal_file_sha256",
    "implementation_commit", "action_contract_version", "request_id",
    "request_kind", "request_sha256", "packet_sha256", "packet_bytes",
    "packet_characters", "scope_file", "scope_file_sha256", "dispatch_serial",
    "worker", "dispatch_file_sha256", "reader_source_sha256",
}
MANIFEST_KEYS = BINDING_KEYS | {
    "version", "kind", "created_at", "job_directory", "packet_file",
    "response_file", "receipt_directory", "seal_sha256",
}


class HandoffError(ValueError):
    """A safe, content-free delivery error."""


class HandoffLaunch(TypedDict):
    job: str
    expected_seal: str
    request_id: str
    request_characters: int
    recommended_chunk_characters: int
    response_path: str


class HandoffRead(TypedDict):
    text: str
    receipt: dict[str, Any]
    receipt_path: str


def _path(value):
    if not isinstance(value, (str, Path)):
        raise HandoffError("An absolute literal path is required")
    path = Path(value)
    if not path.is_absolute() or ".." in path.parts:
        raise HandoffError("An absolute literal path is required")
    return path


def _open(path, flags, mode=0o600):
    """Open literal components without following ancestor or leaf symlinks."""
    path = _path(path)
    directory = os.open(path.anchor, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in path.parts[1:-1]:
            next_directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                                     dir_fd=directory)
            os.close(directory)
            directory = next_directory
        return os.open(path.name, flags | os.O_NOFOLLOW, mode, dir_fd=directory)
    except OSError:
        raise HandoffError("Missing, nonliteral or symlink path") from None
    finally:
        os.close(directory)


def _directory(path):
    handle = _open(path, os.O_RDONLY | os.O_DIRECTORY)
    os.close(handle)


def _bytes(path):
    handle = _open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(handle, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise HandoffError("Only regular files are permitted")
        return stream.read()


def _object(data):
    try:
        return core._object(data.decode("utf-8"))
    except (ValueError, TypeError, UnicodeError):
        raise HandoffError("Invalid sealed JSON object") from None


def _hash(data):
    return sha256(data).hexdigest()


def _hex(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise HandoffError("A literal SHA-256 seal is required")
    return value


def _check_tree(root):
    # This is a path-safety inventory, never a search for an alternative input.
    _directory(root)
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            info = (Path(directory) / name).lstat()
            if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
                raise HandoffError("Symlinks and special files are forbidden in a trial")


def _exclusive(path, data):
    handle = _open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    with os.fdopen(handle, "wb") as stream:
        stream.write(data)


def _request_kind(ident):
    if type(ident) is not str:
        raise HandoffError("A registered request ID is required")
    if ident in trial.ROUND_IDS:
        return "review", "evaluation-seal.json"
    try:
        _, stage = trial._generation_id(ident)
    except ValueError:
        raise HandoffError("A registered request ID is required") from None
    return "generation", f"stage-seals/stage-{stage}.json"


def _snapshot(root, ident):
    """Use the native verifier, then bind the exact pending artifact buffers."""
    root = _path(root)
    kind, scope_name = _request_kind(ident)
    # Reject a non-trial before walking its directory tree.
    seal_bytes = _bytes(root / "trial-seal.json")
    _check_tree(root)
    try:
        # Native validation may format private references in exceptions. None
        # of that output, including warnings/tracebacks, belongs to a worker.
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            trial.verify(root)
            pending = trial._pending(root, ident)
            seal = trial._check_seal(_object(seal_bytes))
    except Exception:
        raise HandoffError("Frozen trial or pending dispatch verification failed") from None
    if type(seal.get("action_contract_version")) is not int or seal["action_contract_version"] != 2:
        raise HandoffError("This handoff requires an explicit version-2 trial")
    dispatch_bytes = _bytes(root / "dispatches" / f"{pending['serial']:03}.json")
    if _object(dispatch_bytes) != pending:
        raise HandoffError("Pending dispatch changed during verification")
    scope_bytes = _bytes(root / scope_name)
    try:
        scope = trial._check_seal(_object(scope_bytes))
    except (ValueError, TypeError):
        raise HandoffError("Frozen request scope is invalid") from None
    packet_bytes = _bytes(root / "requests" / f"{ident}.json")
    packet = _object(packet_bytes)
    packet_hash = packet.get("request_sha256")
    if (scope.get("trial_seal_sha256") != seal["seal_sha256"]
            or scope.get("requests", {}).get(ident) != _hash(packet_bytes)
            or packet_hash != trial._packet_hash(packet)
            or packet_hash != pending["request_sha256"]
            or packet.get("action_contract_version") != 2):
        raise HandoffError("Request and sealed dispatch identities differ")
    _hex(packet_hash)
    if kind == "generation":
        arm, stage = trial._generation_id(ident)
        if packet.get("arm") != arm or type(packet.get("stage")) is not int or packet["stage"] != stage:
            raise HandoffError("Generation request identity differs")
    elif type(packet.get("round")) is not int or packet["round"] != trial.ROUND_IDS.index(ident) + 1:
        raise HandoffError("Review request identity differs")
    return {
        "trial_root": str(root), "trial_seal_sha256": seal["seal_sha256"],
        "trial_seal_file_sha256": _hash(seal_bytes),
        "implementation_commit": seal["implementation_commit"], "action_contract_version": 2,
        "request_id": ident, "request_kind": kind, "request_sha256": packet_hash,
        "packet_sha256": _hash(packet_bytes), "packet_bytes": len(packet_bytes),
        "packet_characters": len(packet_bytes.decode("utf-8")),
        "scope_file": scope_name, "scope_file_sha256": _hash(scope_bytes),
        "dispatch_serial": pending["serial"], "worker": pending["worker"],
        "dispatch_file_sha256": _hash(dispatch_bytes),
        "reader_source_sha256": _hash(_bytes(Path(__file__).absolute())),
    }, packet_bytes


def _job(root, serial, request_hash):
    return root / "handoffs" / f"{serial:03}-{request_hash}"


def prepare_handoff(root: str | Path, ident: str) -> HandoffLaunch:
    """Create one exclusive job after dispatch registration; never choose a worker."""
    root = _path(root)
    binding, packet_bytes = _snapshot(root, ident)
    job = _job(root, binding["dispatch_serial"], binding["request_sha256"])
    body = {"version": 1, "kind": KIND, "created_at": trial.utcnow(), **binding,
            "job_directory": str(job), "packet_file": PACKET, "response_file": RESPONSE,
            "receipt_directory": READS}
    manifest = trial._seal(body)
    # All input checks precede mutation. A partial job from an I/O failure is
    # retained and cannot be quietly overwritten by another preparation.
    try:
        job.parent.mkdir(exist_ok=True)
        _directory(job.parent)
        job.mkdir(exist_ok=False)
        (job / READS).mkdir()
    except OSError:
        raise HandoffError("A new exclusive handoff directory could not be created") from None
    _exclusive(job / PACKET, packet_bytes)
    _exclusive(job / MANIFEST, trial.canonical(manifest) + b"\n")
    return {"job": str(job), "expected_seal": manifest["seal_sha256"],
            "request_id": ident, "request_characters": binding["packet_characters"],
            "recommended_chunk_characters": DEFAULT_LIMIT, "response_path": str(job / RESPONSE)}


def _verified(job, expected_seal):
    """Return the one verified packet buffer, never reopen it for emission."""
    expected_seal = _hex(expected_seal)
    job = _path(job)
    manifest = _object(_bytes(job / MANIFEST))
    try:
        if (set(manifest) != MANIFEST_KEYS or type(manifest["version"]) is not int
                or manifest["version"] != 1 or manifest["kind"] != KIND
                or manifest["seal_sha256"] != expected_seal
                or trial._check_seal(manifest)["seal_sha256"] != expected_seal
                or manifest["packet_file"] != PACKET or manifest["response_file"] != RESPONSE
                or manifest["receipt_directory"] != READS
                or type(manifest["dispatch_serial"]) is not int or manifest["dispatch_serial"] < 1):
            raise ValueError
        core._time(manifest["created_at"])
    except (ValueError, TypeError, KeyError):
        raise HandoffError("Handoff manifest or external seal mismatch") from None
    root = _path(manifest["trial_root"])
    if (manifest["job_directory"] != str(job)
            or job != _job(root, manifest["dispatch_serial"], _hex(manifest["request_sha256"]))):
        raise HandoffError("Handoff job cannot be moved or retargeted")
    binding, source_bytes = _snapshot(root, manifest["request_id"])
    if trial.canonical({key: manifest[key] for key in BINDING_KEYS}) != trial.canonical(binding):
        raise HandoffError("Handoff is stale or its frozen bindings changed")
    packet_bytes = _bytes(job / PACKET)
    if _hash(packet_bytes) != manifest["packet_sha256"] or packet_bytes != source_bytes:
        raise HandoffError("Handoff packet bytes differ from the frozen request")
    _directory(job / READS)
    return manifest, packet_bytes.decode("utf-8")


def read_handoff(job: str | Path, expected_seal: str, *,
                 offset: int = 0, limit: int = DEFAULT_LIMIT) -> HandoffRead:
    """Prepare one verified Unicode-character range and a private receipt.

    Overlapping calls are separate range receipts, not independent samples or
    proof of whole-packet delivery. Tool truncation and attention are unknown.
    """
    if type(offset) is not int or offset < 0 or type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise HandoffError("Invalid character range")
    manifest, text = _verified(job, expected_seal)
    if offset >= len(text):
        raise HandoffError("Character offset is outside the packet")
    end = min(offset + limit, len(text))
    chunk = text[offset:end]
    body = {"version": 1, "kind": "verified_packet_range_prepared", "prepared_at": trial.utcnow(),
            "handoff_seal_sha256": expected_seal, "request_sha256": manifest["request_sha256"],
            "packet_sha256": manifest["packet_sha256"], "offset": offset,
            "requested_limit": limit, "end_exclusive": end, "total_characters": len(text),
            "chunk_utf8_sha256": _hash(chunk.encode("utf-8")),
            "transport_completion_verified": False, "model_attention_verified": False}
    receipt = trial._seal(body)
    path = _path(job) / READS / f"{uuid4().hex}.json"
    _exclusive(path, trial.canonical(receipt) + b"\n")
    return {"text": chunk, "receipt": receipt, "receipt_path": str(path)}


def response_path(job: str | Path, expected_seal: str) -> Path:
    """Return the fixed ordinary response path for unchanged native ingestion.

    This does not parse, normalize, grade or rewrite response bytes, and it
    does not claim that the worker read the entire packet.
    """
    _verified(job, expected_seal)
    path = _path(job) / RESPONSE
    handle = _open(path, os.O_RDONLY | os.O_NONBLOCK)
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            raise HandoffError("Response must be a regular file")
    finally:
        os.close(handle)
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("--trial", type=Path, required=True)
    prepare.add_argument("--id", required=True)
    for name in ("read", "response-path"):
        command = commands.add_parser(name)
        command.add_argument("--job", type=Path, required=True)
        command.add_argument("--expected-seal", required=True)
        if name == "read":
            command.add_argument("--offset", type=int, default=0)
            command.add_argument("--limit", type=int, default=DEFAULT_LIMIT)
    args = parser.parse_args(argv)
    try:
        if args.command == "prepare":
            value = prepare_handoff(args.trial, args.id)
            output = json.dumps(value, ensure_ascii=False) + "\n"
        elif args.command == "read":
            value = read_handoff(args.job, args.expected_seal, offset=args.offset, limit=args.limit)
            # No metadata, private mapping, added newline or exception text.
            output = value["text"]
        else:
            output = str(response_path(args.job, args.expected_seal)) + "\n"
    except Exception:
        # Native Pydantic/JSON errors can contain private input. Fail closed
        # with no traceback or interpolated exception text on either stream.
        sys.stderr.write("Handoff rejected; no request content emitted.\n")
        return 2
    try:
        sys.stdout.write(output)
    except (OSError, UnicodeError):
        sys.stderr.write("Verified output transport did not complete.\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
