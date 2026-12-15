"""Seal and replay fresh hypothesis generation and common-task checking.

No model/network calls are made. Explicit fixture runs are software exercises,
never live Astra results. Actual outputs arrive through separately dispatched
workers; unknown provider metadata remain null. Private selection and source
artifacts never enter the public summary.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

import pydantic

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_review as review
from benchmarks.fresh_generation_selection import validate_selection
from benchmarks.objective_selector_trial import canonical, digest, file_hash, read, utcnow, write_once

REPO = Path(__file__).resolve().parents[1]
DOCS = Path("docs/experiments/fresh-generation-check")
ACTION_DOCS = Path("docs/experiments/action-contract")
POLICY_DOCS = Path("docs/experiments/independent-antecedent-policy")
CLAIM_EVIDENCE_DOCS = Path("docs/experiments/claim-evidence-policy")
MODEL = "gpt-6.2-astra"
ROUND_IDS = ("review-1", "review-2")
MAX_STARTS = 8
MAX_RETRIES = 2
# The historical path inventory is part of the protocol digest. Preserve it
# independently of the installed app. New runs also seal every runtime module.
ORIGINAL_APP_MODULES = (
    '__init__.py adapters.py api.py business_linkage.py '
    'consensus.py demo.py discovery.py earnings.py '
    'financial_units.py full_revision.py goal_completeness.py goal_completeness_cli.py '
    'guidance_arithmetic.py hypothesis_inputs.py hypothesis_questions.py hypothesis_shortlist.py '
    'hypothesis_tree.py mcp_benchmarks.py mcp_guidance.py mcp_server.py '
    'mcp_state.py memo_export.py memo_workflow.py observation_contract_cli.py '
    'observation_contracts.py research.py revenue.py revision_bridge.py '
    'revision_memo.py scenario_research.py schema.py store.py '
).split()
SEALED_FILES = [
    "benchmarks/fresh_generation_core.py", "benchmarks/fresh_generation_review.py",
    "benchmarks/fresh_generation_selection.py", "benchmarks/fresh_generation_trial.py",
    "benchmarks/verified_check_core.py", "benchmarks/hypothesis_evidence_e3.py",
    "benchmarks/objective_selector_trial.py",
    *[f"research_app/{name}" for name in ORIGINAL_APP_MODULES],
    *[str(DOCS / n) for n in ("plan.md", "protocol.json", "review-rubric.md", "formulas.md", "references.md", "source-selection.md")],
]
ACTION_CONTRACT_FILES = [
    "benchmarks/fresh_generation_actions.py",
    *[str(ACTION_DOCS / name) for name in ("plan.md", "protocol.json", "formulas.md", "review-rubric.md", "references.md")],
]
SOURCE_FRAME_DOCS = Path("docs/experiments/independent-antecedent-source-preflight")
SOURCE_FRAME_FILES = [
    "benchmarks/fresh_generation_selection_next240.py",
    str(SOURCE_FRAME_DOCS / "source-selection.md"),
]
P313_SOURCE_FRAME_DOCS = Path("docs/experiments/constructive-source-preflight")
P313_SOURCE_FRAME_FILES = [
    "benchmarks/fresh_generation_selection_481_720.py",
    str(P313_SOURCE_FRAME_DOCS / "source-selection.md"),
]
GENERATION_POLICY_FILES = [
    "benchmarks/fresh_generation_policy.py",
    *[str(POLICY_DOCS / name) for name in ("plan.md", "protocol.json", "formulas.md", "references.md", "policy.md")],
]
CLAIM_EVIDENCE_POLICY_FILES = [
    "benchmarks/fresh_generation_claim_evidence_policy.py",
    *[str(CLAIM_EVIDENCE_DOCS / name) for name in ("plan.md", "protocol.json", "formulas.md", "references.md", "policy.md")],
]


def _contract_version(value):
    if type(value) is not int or value not in (1, 2):
        raise ValueError("action_contract_version must be the strict integer 1 or 2")
    return value


def _artifact_version(value):
    """Absence is the original v1 format; an explicit value is always strict."""
    return _contract_version(value.get("action_contract_version", 1))


def _version_fields(version):
    return {"action_contract_version": 2} if _contract_version(version) == 2 else {}


def _artifact_policy(value):
    """Only absent metadata means original; explicit policy values are strict."""
    return core._generation_policy(value.get("generation_policy", "original"), _artifact_version(value))


def _source_frame_policy(value):
    if type(value) is not str or value not in ("original", "p309_next240_v1", "p313_481_720_v1"):
        raise ValueError("source_frame_policy must be original, p309_next240_v1 or p313_481_720_v1")
    return value


def _artifact_source_frame(value):
    """Only absent metadata selects the original first-240 contract."""
    return _source_frame_policy(value.get("source_frame_policy", "original"))


def _source_frame_fields(policy):
    return {"source_frame_policy": policy} if policy != "original" else {}


def sealed_files(action_contract_version=1, generation_policy="original", source_frame_policy="original"):
    version = _contract_version(action_contract_version)
    policy = core._generation_policy(generation_policy, version)
    frame = _source_frame_policy(source_frame_policy)
    policy_files = (GENERATION_POLICY_FILES if policy == "independent_antecedents_v1" else
                    CLAIM_EVIDENCE_POLICY_FILES if policy in ("claim_evidence_obligations_v1", "evidence_exclusion_v1") else [])
    if policy == "evidence_exclusion_v1":
        policy_files = [*policy_files, "benchmarks/fresh_generation_exclusion.py"]
    frame_files = (SOURCE_FRAME_FILES if frame == "p309_next240_v1" else
                   P313_SOURCE_FRAME_FILES if frame == "p313_481_720_v1" else [])
    return (SEALED_FILES + (ACTION_CONTRACT_FILES if version == 2 else [])
            + policy_files
            + frame_files)


def runtime_files(version, policy, frame):
    original = sealed_files(version, policy, frame)
    installed = sorted(p.relative_to(REPO).as_posix() for p in (REPO / "research_app").glob("*.py"))
    return list(dict.fromkeys([*original, *installed]))


def _read_utf8(path):
    return Path(path).read_bytes().decode("utf-8")


def _write_bytes_once(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != value:
            raise ValueError("Refusing to replace a different sealed artifact")
        return
    with path.open("xb") as stream:
        stream.write(value)


def _seal(body):
    return body | {"seal_sha256": digest(body)}

def _check_seal(value):
    body = {k: v for k, v in value.items() if k != "seal_sha256"}
    if value.get("seal_sha256") != digest(body):
        raise ValueError("Seal digest mismatch")
    return value

def request_id(arm, stage):
    if arm not in core.ARMS or type(stage) is not int or stage not in range(core.STAGE_COUNT):
        raise ValueError("Unknown arm or stage")
    return f"{arm}-s{stage}"

def _generation_id(ident):
    for arm in core.ARMS:
        for stage in range(core.STAGE_COUNT):
            if ident == request_id(arm, stage):
                return arm, stage
    raise ValueError("Unknown generation request")

def _packet_hash(packet):
    return digest({k: v for k, v in packet.items() if k != "request_sha256"})

def history(root, arm):
    values, missing = [], False
    for stage in range(core.STAGE_COUNT):
        path = Path(root) / "responses" / f"{request_id(arm, stage)}.json"
        if path.exists():
            if missing:
                raise ValueError("Noncontiguous generation history")
            values.append(read(path))
        else:
            missing = True
    return values

def _save_stage(root, data, stage):
    root = Path(root)
    trial = read(root / "trial-seal.json")
    version = _artifact_version(trial)
    policy = _artifact_policy(trial)
    requests, dependencies = {}, {}
    for arm in core.ARMS:
        past = history(root, arm)
        if len(past) != stage:
            raise ValueError("Both arms must complete the previous stage before advancing")
        packet = core.build_request(data, arm, past, action_contract_version=version, generation_policy=policy)
        ident = request_id(arm, stage)
        path = root / "requests" / f"{ident}.json"
        write_once(path, packet)
        requests[ident] = file_hash(path)
        for earlier in range(stage):
            old = request_id(arm, earlier)
            for folder in ("responses", "events"):
                name = f"{folder}/{old}.json"
                dependencies[name] = file_hash(root / name)
    value = _seal({**_version_fields(version), **core._policy_fields(policy),
                   "stage": stage, "trial_seal_sha256": trial["seal_sha256"],
                   "requests": requests, "dependencies": dependencies})
    write_once(root / "stage-seals" / f"stage-{stage}.json", value)
    return value

def verify_generation(root, complete=False):
    root = Path(root)
    seal, data = load_trial(root)
    version = _artifact_version(seal)
    policy = _artifact_policy(seal)
    replays = {}
    for stage in range(core.STAGE_COUNT):
        path = root / "stage-seals" / f"stage-{stage}.json"
        if not path.exists():
            if complete:
                raise ValueError("Generation stage has not been sealed")
            continue
        stage_seal = _check_seal(read(path))
        if (_artifact_version(stage_seal) != version or _artifact_policy(stage_seal) != policy
                or stage_seal["stage"] != stage
                or stage_seal["trial_seal_sha256"] != seal["seal_sha256"]):
            raise ValueError("Stage seal scope mismatch")
        expected_ids = {request_id(a, stage) for a in core.ARMS}
        if set(stage_seal["requests"]) != expected_ids:
            raise ValueError("Stage request coverage mismatch")
        expected_dependencies = {f"{folder}/{request_id(arm, old)}.json" for arm in core.ARMS
                                 for old in range(stage) for folder in ("responses", "events")}
        if set(stage_seal["dependencies"]) != expected_dependencies:
            raise ValueError("Stage dependency coverage mismatch")
        for relative, expected in stage_seal["dependencies"].items():
            if file_hash(root / relative) != expected:
                raise ValueError("Previous stage changed after next request was sealed")
        for arm in core.ARMS:
            ident = request_id(arm, stage)
            saved = root / "requests" / f"{ident}.json"
            if file_hash(saved) != stage_seal["requests"][ident]:
                raise ValueError("Frozen generation request changed")
            past = history(root, arm)
            if len(past) < stage or read(saved) != core.build_request(
                    data, arm, past[:stage], action_contract_version=version, generation_policy=policy):
                raise ValueError("Generation request reconstruction mismatch")
    for arm in core.ARMS:
        past = history(root, arm)
        if complete and len(past) != core.STAGE_COUNT:
            raise ValueError("Generation response missing")
        replayed = core.replay(data, arm, past, action_contract_version=version, generation_policy=policy)
        for stage, event in enumerate(replayed["events"]):
            if not (root / "stage-seals" / f"stage-{stage}.json").exists():
                raise ValueError("Response has no preregistered stage")
            if read(root / "events" / f"{request_id(arm, stage)}.json") != event:
                raise ValueError("Accepted event replay mismatch")
        replays[arm] = replayed
    return seal, data, replays

def advance(root):
    _, data, replays = verify_generation(root)
    stages = {r["stage_count"] for r in replays.values()}
    if len(stages) != 1 or next(iter(stages)) not in (1, 2):
        raise ValueError("Both arms must have exactly one or two complete stages")
    return _save_stage(root, data, next(iter(stages)))

def dispatches(root):
    paths = sorted((Path(root) / "dispatches").glob("*.json"))
    rows = [read(p) for p in paths]
    if len(rows) > MAX_STARTS or any(type(r["serial"]) is not int for r in rows) or [r["serial"] for r in rows] != list(range(1, len(rows) + 1)):
        raise ValueError("Worker start ledger invalid")
    if [p.name for p in paths] != [f"{r['serial']:03}.json" for r in rows]:
        raise ValueError("Worker start filenames differ from their serials")
    retries = len(rows) - len({r["request_id"] for r in rows})
    if retries > MAX_RETRIES:
        raise ValueError("Retry limit exceeded")
    return rows

def _pending(root, ident):
    rows = [r for r in dispatches(root) if r["request_id"] == ident]
    if not rows or (Path(root) / "attempt-results" / f"{rows[-1]['serial']:03}.json").exists():
        raise ValueError("A pending registered dispatch is required")
    trial = read(Path(root) / "trial-seal.json")
    if _artifact_version(rows[-1]) != _artifact_version(trial):
        raise ValueError("Dispatch action-contract version mismatch")
    if _artifact_policy(rows[-1]) != _artifact_policy(trial):
        raise ValueError("Dispatch generation-policy mismatch")
    return rows[-1]

def record_failure(root, ident, reason):
    root = Path(root)
    pending = _pending(root, ident)
    if not isinstance(reason, str) or not reason.strip():
        raise ValueError("Failure reason required")
    value = {**core._policy_fields(_artifact_policy(pending)),
             "serial": pending["serial"], "request_id": ident, "status": "failed",
             "reason": reason, "completed_at": utcnow()}
    raw_path = root / "attempt-raw" / f"{pending['serial']:03}.json"
    if raw_path.exists():
        raw = read(raw_path)
        value["raw_text_sha256"] = sha256(raw["response_text"].encode("utf-8")).hexdigest()
    write_once(root / "attempt-results" / f"{pending['serial']:03}.json", value)
    return value

def _selection_inputs(data, selection, index_text, exclusion_text, *, source_frame_policy="original"):
    frame = _source_frame_policy(source_frame_policy)
    if frame == "p313_481_720_v1":
        from benchmarks.fresh_generation_selection_481_720 import validate_selection as validate_p313
        return validate_p313(selection, index_text, exclusion_text, data,
                             file_hash(REPO / P313_SOURCE_FRAME_DOCS / "source-selection.md"))
    if frame == "p309_next240_v1":
        from benchmarks.fresh_generation_selection_next240 import validate_selection as validate_next240
        return validate_next240(selection, index_text, exclusion_text, data,
                                file_hash(REPO / SOURCE_FRAME_DOCS / "source-selection.md"))
    return validate_selection(selection, index_text, exclusion_text, data,
                              file_hash(REPO / DOCS / "source-selection.md"))


def prepare(dataset_path, root, *, fixture=False, selection_manifest=None,
            index_snapshot=None, exclusion_manifest=None, action_contract_version=1, generation_policy="original",
            source_frame_policy="original"):
    root = Path(root)
    version = _contract_version(action_contract_version)
    policy = core._generation_policy(generation_policy, version)
    frame = _source_frame_policy(source_frame_policy)
    implementation_files = runtime_files(version, policy, frame)
    if root.exists():
        raise ValueError("Use a new output directory")
    if type(fixture) is not bool:
        raise ValueError("Fixture mode must be explicit boolean")
    data = core.validate_dataset(read(dataset_path))
    if fixture != (data["scope"] == "synthetic_fixture"):
        raise ValueError("Synthetic data require explicit fixture mode; archival data forbid it")
    if not any(c["review_eligibility"]["quality_required"] for c in data["cases"]) or not any(
            c["review_eligibility"]["question_required"] for c in data["cases"]):
        raise ValueError("Prefrozen quality and question denominators must both be nonempty")
    snapshots = {}
    if fixture:
        if any(p is not None for p in (selection_manifest, index_snapshot, exclusion_manifest)):
            raise ValueError("Fixture runs cannot claim real selection artifacts")
    else:
        if len(data["cases"]) != 6 or any(p is None for p in (selection_manifest, index_snapshot, exclusion_manifest)):
            raise ValueError("Live development preparation requires six cases and all selection snapshots")
        selection = read(selection_manifest)
        index_bytes, exclusion_bytes = Path(index_snapshot).read_bytes(), Path(exclusion_manifest).read_bytes()
        _selection_inputs(data, selection, index_bytes.decode("utf-8"), exclusion_bytes.decode("utf-8"),
                          source_frame_policy=frame)
        snapshots = {"selection-manifest.json": canonical(selection), "index-snapshot.txt": index_bytes,
                     "exclusion-manifest.json": exclusion_bytes}
        # A code/method commit must exist before the first real model output.
        subprocess.run(["git", "ls-files", "--error-unmatch", *implementation_files], cwd=REPO,
                       check=True, capture_output=True)
        subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", *implementation_files], cwd=REPO,
                       check=True, capture_output=True)
    reachability = core.reference_reachability(data)
    if not fixture and not all(row["reachable"] for row in reachability.values()):
        raise ValueError("A prefrozen common-task reference has no legal two-action evidence path")
    hashes = {name: file_hash(REPO / name) for name in implementation_files}
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip()
    write_once(root / "source-snapshot.json", data)
    write_once(root / "private/reference-reachability.json", reachability)
    for name, contents in snapshots.items():
        _write_bytes_once(root / "private" / name, contents)
    private_hashes = {str(p.relative_to(root)): file_hash(p) for p in sorted((root / "private").iterdir())}
    seal = _seal({**_version_fields(version), **core._policy_fields(policy), **_source_frame_fields(frame),
                  "study": "fresh_generation_check", "version": 1, "prepared_at": utcnow(),
                  "implementation_commit": commit, "dataset_sha256": core.digest(data),
                  "source_file_sha256": file_hash(root / "source-snapshot.json"), "sealed_files": hashes,
                  "private_preflight_files": private_hashes,
                  "arms": list(core.ARMS), "case_ids": [c["id"] for c in data["cases"]],
                  "requested_model": None if fixture else MODEL, "generation_stages": core.STAGE_COUNT,
                  "maximum_worker_starts_including_retries": MAX_STARTS, "maximum_retries": MAX_RETRIES,
                  "data_role": data["scope"], "fixture_mode": fixture, "confirmation_ready": False,
                  "runtime_versions": {"python": sys.version.split()[0], "pydantic": pydantic.__version__}})
    write_once(root / "trial-seal.json", seal)
    _save_stage(root, data, 0)
    return seal


def load_trial(root):
    root = Path(root)
    seal = _check_seal(read(root / "trial-seal.json"))
    version = _artifact_version(seal)
    policy = _artifact_policy(seal)
    frame = _artifact_source_frame(seal)
    if seal["study"] != "fresh_generation_check" or seal["version"] != 1:
        raise ValueError("Wrong study seal")
    if set(seal["sealed_files"]) != set(runtime_files(version, policy, frame)):
        raise ValueError("Sealed implementation coverage mismatch")
    if file_hash(root / "source-snapshot.json") != seal["source_file_sha256"]:
        raise ValueError("Private source snapshot changed")
    for name, expected in seal["sealed_files"].items():
        if file_hash(REPO / name) != expected:
            raise ValueError(f"Frozen implementation/protocol changed: {name}")
    data = core.validate_dataset(read(root / "source-snapshot.json"))
    fixture = data["scope"] == "synthetic_fixture"
    if (core.digest(data) != seal["dataset_sha256"] or seal["data_role"] != data["scope"]
            or seal["fixture_mode"] is not fixture or seal["requested_model"] != (None if fixture else MODEL)):
        raise ValueError("Dataset role or normalization changed")
    expected_private = {"private/reference-reachability.json"}
    if not fixture:
        expected_private |= {"private/selection-manifest.json", "private/index-snapshot.txt", "private/exclusion-manifest.json"}
    if set(seal["private_preflight_files"]) != expected_private:
        raise ValueError("Private preflight snapshot coverage mismatch")
    for name, expected in seal["private_preflight_files"].items():
        if file_hash(root / name) != expected:
            raise ValueError("Private preflight source or selection snapshot changed")
    if read(root / "private/reference-reachability.json") != core.reference_reachability(data):
        raise ValueError("Common-task reference reachability changed")
    if not fixture:
        _selection_inputs(data, read(root / "private/selection-manifest.json"),
                          _read_utf8(root / "private/index-snapshot.txt"), _read_utf8(root / "private/exclusion-manifest.json"),
                          source_frame_policy=frame)
    return seal, data


def register_dispatch(root, ident, worker):
    root = Path(root)
    if not isinstance(worker, str) or not worker.strip():
        raise ValueError("Worker identity is required")
    if ident in ROUND_IDS:
        load_evaluation(root)
        if (root / "ratings" / f"{ident}.json").exists():
            raise ValueError("Evaluation is already accepted")
    else:
        verify_generation(root)
        arm, stage = _generation_id(ident)
        if len(history(root, arm)) != stage:
            raise ValueError("Request is not the next uncompleted stage")
    packet = read(root / "requests" / f"{ident}.json")
    rows = dispatches(root)
    if len(rows) >= MAX_STARTS:
        raise ValueError("Eight-start experiment budget exhausted")
    same = [r for r in rows if r["request_id"] == ident]
    if same and not (root / "attempt-results" / f"{same[-1]['serial']:03}.json").exists():
        raise ValueError("Previous dispatch is still pending")
    if same and read(root / "attempt-results" / f"{same[-1]['serial']:03}.json")["status"] == "accepted":
        raise ValueError("Cannot redraw an accepted answer")
    if same and len(rows) - len({r["request_id"] for r in rows}) >= MAX_RETRIES:
        raise ValueError("Retry budget exhausted")
    if any(r["worker"] == worker for r in rows):
        raise ValueError("Use a fresh worker identity for every registered start")
    trial = read(root / "trial-seal.json")
    version = _artifact_version(trial)
    if _artifact_version(packet) != version:
        raise ValueError("Dispatch action-contract version mismatch")
    row = {**_version_fields(version), **core._policy_fields(_artifact_policy(trial)),
           "serial": len(rows) + 1, "request_id": ident, "worker": worker,
           "requested_model": trial["requested_model"], "request_sha256": packet["request_sha256"], "started_at": utcnow(),
           "provider_calls": None, "provider_tokens": None, "provider_cost_usd": None,
           "provider_snapshot": None, "provider_inference_latency_seconds": None}
    write_once(root / "dispatches" / f"{row['serial']:03}.json", row)
    return row

def ingest_generation(root, ident, response_path):
    root = Path(root)
    trial, data, _ = verify_generation(root)
    arm, stage = _generation_id(ident)
    past = history(root, arm)
    if len(past) != stage:
        raise ValueError("Response stage already complete or out of order")
    pending = _pending(root, ident)
    raw_text = _read_utf8(response_path)
    write_once(root / "attempt-raw" / f"{pending['serial']:03}.json", {"response_text": raw_text})
    try:
        response = read(response_path)
        event = core.accept_response(data, arm, past, response, action_contract_version=_artifact_version(trial),
                                     generation_policy=_artifact_policy(trial))
        if event["request_sha256"] != pending["request_sha256"]:
            raise ValueError("Dispatch/response hash mismatch")
    except (ValueError, TypeError) as error:
        record_failure(root, ident, str(error))
        raise
    write_once(root / "responses" / f"{ident}.json", response)
    write_once(root / "events" / f"{ident}.json", event)
    result = {**core._policy_fields(_artifact_policy(trial)),
              "serial": pending["serial"], "request_id": ident, "status": "accepted",
              "response_sha256": file_hash(root / "responses" / f"{ident}.json"),
              "raw_text_sha256": sha256(raw_text.encode("utf-8")).hexdigest(), "completed_at": utcnow()}
    write_once(root / "attempt-results" / f"{pending['serial']:03}.json", result)
    return result

def _evaluation_bundle(data, replays):
    rubric = (REPO / DOCS / "review-rubric.md").read_text(encoding="utf-8")
    if review.replay_contract_version(replays) == 2:
        rubric += "\n\n" + (REPO / ACTION_DOCS / "review-rubric.md").read_text(encoding="utf-8")
    return review.make_review_packets(data, replays, rubric)


def freeze_evaluation(root):
    root = Path(root)
    trial, data, replays = verify_generation(root, complete=True)
    bundle = _evaluation_bundle(data, replays)
    requests, maps = {}, {}
    for ident in ROUND_IDS:
        write_once(root / "requests" / f"{ident}.json", bundle[ident]["packet"])
        write_once(root / "private" / f"{ident}-map.json", bundle[ident]["mapping"])
        requests[ident] = file_hash(root / "requests" / f"{ident}.json")
        maps[ident] = file_hash(root / "private" / f"{ident}-map.json")
    dependencies = {f"{folder}/{request_id(arm, stage)}.json": file_hash(root / folder / f"{request_id(arm, stage)}.json")
                    for folder in ("responses", "events") for arm in core.ARMS for stage in range(core.STAGE_COUNT)}
    value = _seal({**_version_fields(_artifact_version(trial)), **core._policy_fields(_artifact_policy(trial)),
                   "trial_seal_sha256": trial["seal_sha256"], "requests": requests, "maps": maps,
                   "generation_dependencies": dependencies})
    write_once(root / "evaluation-seal.json", value)
    return value


def load_evaluation(root):
    root = Path(root)
    trial, data, replays = verify_generation(root, complete=True)
    seal = _check_seal(read(root / "evaluation-seal.json"))
    if (_artifact_version(seal) != _artifact_version(trial) or _artifact_policy(seal) != _artifact_policy(trial)
            or seal["trial_seal_sha256"] != trial["seal_sha256"]
            or set(seal["requests"]) != set(ROUND_IDS) or set(seal["maps"]) != set(ROUND_IDS)):
        raise ValueError("Evaluation seal scope mismatch")
    expected = {f"{folder}/{request_id(arm, stage)}.json" for folder in ("responses", "events")
                for arm in core.ARMS for stage in range(core.STAGE_COUNT)}
    if set(seal["generation_dependencies"]) != expected:
        raise ValueError("Evaluation dependencies incomplete")
    for name, value in seal["generation_dependencies"].items():
        if file_hash(root / name) != value:
            raise ValueError("Generation changed after evaluation freeze")
    bundle = _evaluation_bundle(data, replays)
    for ident in ROUND_IDS:
        packet = read(root / "requests" / f"{ident}.json")
        mapping = read(root / "private" / f"{ident}-map.json")
        if file_hash(root / "requests" / f"{ident}.json") != seal["requests"][ident] or _packet_hash(packet) != packet["request_sha256"]:
            raise ValueError("Evaluation request changed")
        if file_hash(root / "private" / f"{ident}-map.json") != seal["maps"][ident]:
            raise ValueError("Private arm mapping changed")
        if packet != bundle[ident]["packet"] or mapping != bundle[ident]["mapping"]:
            raise ValueError("Blind packet or mapping reconstruction mismatch")
    return seal, data, replays


def ingest_review(root, ident, response_path):
    root = Path(root)
    if ident not in ROUND_IDS:
        raise ValueError("Unknown reviewer round")
    load_evaluation(root)
    pending = _pending(root, ident)
    raw_text = _read_utf8(response_path)
    write_once(root / "attempt-raw" / f"{pending['serial']:03}.json", {"response_text": raw_text})
    packet = read(root / "requests" / f"{ident}.json")
    try:
        raw = read(response_path)
        ratings = review.validate_review(packet, raw)
        if raw["request_sha256"] != pending["request_sha256"]:
            raise ValueError("Dispatch/review hash mismatch")
    except (ValueError, TypeError) as error:
        record_failure(root, ident, str(error))
        raise
    write_once(root / "review-responses" / f"{ident}.json", raw)
    write_once(root / "ratings" / f"{ident}.json", ratings)
    result = {**core._policy_fields(_artifact_policy(pending)),
              "serial": pending["serial"], "request_id": ident, "status": "accepted",
              "response_sha256": file_hash(root / "review-responses" / f"{ident}.json"),
              "raw_text_sha256": sha256(raw_text.encode("utf-8")).hexdigest(), "completed_at": utcnow()}
    write_once(root / "attempt-results" / f"{pending['serial']:03}.json", result)
    return result


def _attempt_summary(root, *, allow_pending=False):
    trial, _ = load_trial(root)
    version = _artifact_version(trial)
    policy = _artifact_policy(trial)
    starts, accepted_ids, attempts = dispatches(root), set(), []
    expected_ids = {request_id(a, s) for a in core.ARMS for s in range(core.STAGE_COUNT)} | set(ROUND_IDS)
    serial_files = {f"{r['serial']:03}.json" for r in starts}
    for folder in ("attempt-results", "attempt-raw"):
        if not {p.name for p in (root / folder).glob("*.json")} <= serial_files:
            raise ValueError("Attempt artifact has no corresponding dispatch")
    if len({r["worker"] for r in starts}) != len(starts):
        raise ValueError("Worker identity reused within the experiment")
    previous_status = {}
    for row in starts:
        if row["request_id"] not in expected_ids:
            raise ValueError("Unknown dispatched request")
        if row["request_id"] in previous_status and previous_status[row["request_id"]] != "failed":
            raise ValueError("Retry requires a previously failed attempt; pending or accepted work cannot be redrawn")
        if row["request_id"] not in ROUND_IDS:
            _, stage = _generation_id(row["request_id"])
            stage_path = root / "stage-seals" / f"stage-{stage}.json"
            if not stage_path.exists() or row["request_id"] not in _check_seal(read(stage_path))["requests"]:
                raise ValueError("Generation dispatch requires its frozen stage seal")
        packet = read(root / "requests" / f"{row['request_id']}.json")
        if (_artifact_version(row) != version or _artifact_version(packet) != version
                or _artifact_policy(row) != policy
                or row["requested_model"] != trial["requested_model"]
                or packet["request_sha256"] != row["request_sha256"]):
            raise ValueError("Dispatch provenance mismatch")
        result_path = root / "attempt-results" / f"{row['serial']:03}.json"
        if not result_path.exists():
            if allow_pending:
                previous_status[row["request_id"]] = "pending"
                attempts.append({"request_id": row["request_id"], "status": "pending"})
                continue
            raise ValueError("A registered worker remains pending")
        result = read(result_path)
        # Attempt receipts have no action-version field. The trial version
        # constrains their policy; raw responses and ratings remain untouched.
        if core._generation_policy(result.get("generation_policy", "original"), version) != policy:
            raise ValueError("Attempt generation-policy mismatch")
        if result["request_id"] != row["request_id"] or type(result["serial"]) is not int or result["serial"] != row["serial"]:
            raise ValueError("Dispatch/result identity mismatch")
        if result["status"] not in ("accepted", "failed"):
            raise ValueError("Unknown attempt status")
        previous_status[row["request_id"]] = result["status"]
        if result["status"] == "accepted":
            if row["request_id"] in accepted_ids:
                raise ValueError("Repeated accepted semantic attempt")
            accepted_ids.add(row["request_id"])
            folder = "review-responses" if row["request_id"] in ROUND_IDS else "responses"
            response_path = root / folder / f"{row['request_id']}.json"
            if result["response_sha256"] != file_hash(response_path):
                raise ValueError("Accepted response receipt changed")
            raw = read(root / "attempt-raw" / f"{row['serial']:03}.json")
            if set(raw) != {"response_text"} or type(raw["response_text"]) is not str:
                raise ValueError("Original response text is missing")
            if sha256(raw["response_text"].encode("utf-8")).hexdigest() != result["raw_text_sha256"]:
                raise ValueError("Original response text hash changed")
            if core._object(raw["response_text"]) != read(response_path):
                raise ValueError("Original and accepted response JSON differ")
        else:
            raw_path = root / "attempt-raw" / f"{row['serial']:03}.json"
            if raw_path.exists() != ("raw_text_sha256" in result):
                raise ValueError("Failed-attempt original text/receipt coverage differs")
            if raw_path.exists():
                raw = read(raw_path)
                if set(raw) != {"response_text"} or type(raw["response_text"]) is not str or sha256(raw["response_text"].encode("utf-8")).hexdigest() != result["raw_text_sha256"]:
                    raise ValueError("Failed-attempt original text changed")
        attempts.append({"request_id": row["request_id"], "status": result["status"]})
    stored_ids = {path.stem for folder in ("responses", "review-responses") for path in (root / folder).glob("*.json")}
    if stored_ids != accepted_ids:
        raise ValueError("Accepted response and dispatch/result coverage differ")
    return starts, attempts, accepted_ids == expected_ids


def summarize(root):
    root = Path(root)
    evaluation, data, replays = load_evaluation(root)
    starts, attempts, complete = _attempt_summary(root)
    reviews = {}
    for ident in ROUND_IDS:
        packet, response = read(root / "requests" / f"{ident}.json"), read(root / "review-responses" / f"{ident}.json")
        if review.validate_review(packet, response) != read(root / "ratings" / f"{ident}.json"):
            raise ValueError("Accepted ratings differ from the raw review")
        reviews[ident] = {"packet": packet, "response": response,
                          "mapping": read(root / "private" / f"{ident}-map.json")}
    measured = review.summarize_reviews(data, replays, reviews, delivery_complete=complete)
    if review.replay_generation_policy(replays) == "evidence_exclusion_v1":
        from benchmarks.fresh_generation_exclusion import diagnostics

        measured["diagnostics"] = diagnostics(measured, replays, ROUND_IDS)
    fixture = data["scope"] == "synthetic_fixture"
    if fixture and measured["pilot_gate"]["passed"]:
        raise ValueError("Software fixture cannot pass a live development gate")
    actions = {}
    version = review.replay_contract_version(replays)
    for arm, replayed in replays.items():
        counts = {}
        for event in (replayed["events"] if version == 2 else replayed["events"][:2]):
            for receipt in event["receipts"].values():
                counts[receipt["status"]] = counts.get(receipt["status"], 0) + 1
        actions[arm] = {"receipts": counts,
                        "actions_used": sum(2 - v["remaining_actions"] for v in replayed["views"].values()),
                        "question_gate_changed_cases_by_stage": {str(e["stage"]): e["gate_changed_cases"] for e in replayed["events"]},
                        "candidate_gate_changed_cases_by_stage": {str(e["stage"]): e["candidate_gate_changed_cases"] for e in replayed["events"]}}
        if version == 2:
            actions[arm]["invalid_action_count"] = counts.get("invalid_action", 0)
    trial = read(root / "trial-seal.json")
    return {**measured, **_version_fields(version), **core._policy_fields(_artifact_policy(trial)),
            **_source_frame_fields(_artifact_source_frame(trial)),
            "study": "fresh_generation_check", "data_role": data["scope"],
            "case_count": len(data["cases"]), "case_ids": [c["id"] for c in data["cases"]],
            "common_task_targets": sum(len(c["task_targets"]) for c in data["cases"]),
            "generation_request_slots": 6, "review_request_slots": 2,
            "registered_worker_starts": len(starts), "experimental_worker_starts": 0 if fixture else len(starts),
            "operational_or_format_retries": len(starts) - len({r["request_id"] for r in starts}),
            "attempts": attempts, "delivery_complete": complete, "source_receipts": len(data["receipts"]),
            "requested_model": trial["requested_model"], "provider_calls": None, "provider_tokens": None,
            "provider_cost_usd": None, "provider_snapshot": None, "provider_inference_latency_seconds": None,
            "worker_records_are_provider_attestation": False,
            "real_evidence_development_mode": not fixture, "provider_output_origin_verified": False, "actions": actions,
            "confirmation_ready": False, "production_adoption": False, "semantic_verified": False,
            "integrity": {"trial_seal_sha256": trial["seal_sha256"],
                          "evaluation_seal_sha256": evaluation["seal_sha256"],
                          "dataset_sha256": trial["dataset_sha256"],
                          "implementation_commit": trial["implementation_commit"]}}


def report(root):
    result = summarize(Path(root))
    write_once(Path(root) / "summary-public.json", result)
    return result


def verify(root):
    """Check every present accepted layer, including before a report exists."""
    root = Path(root)
    trial, _, _ = verify_generation(root)
    _, attempts, complete = _attempt_summary(root, allow_pending=True)
    has_evaluation = (root / "evaluation-seal.json").exists()
    if any(row["request_id"] in ROUND_IDS for row in attempts) and not has_evaluation:
        raise ValueError("Review dispatch requires its frozen evaluation seal")
    if has_evaluation:
        load_evaluation(root)
    for ident in ROUND_IDS:
        raw_path = root / "review-responses" / f"{ident}.json"
        rating_path = root / "ratings" / f"{ident}.json"
        if raw_path.exists() != rating_path.exists():
            raise ValueError("Accepted review/rating coverage differs")
        if raw_path.exists():
            packet = read(root / "requests" / f"{ident}.json")
            if review.validate_review(packet, read(raw_path)) != read(rating_path):
                raise ValueError("Accepted ratings differ from raw review")
    if complete:
        summary = summarize(root)
        if (root / "summary-public.json").exists() and read(root / "summary-public.json") != summary:
            raise ValueError("Public summary replay mismatch")
    elif (root / "summary-public.json").exists():
        raise ValueError("An incomplete trial cannot have a complete public summary")
    return {**_version_fields(_artifact_version(trial)), **core._policy_fields(_artifact_policy(trial)),
            **_source_frame_fields(_artifact_source_frame(trial)),
            "integrity_verified": True, "semantic_verified": False,
            "delivery_complete": complete, "pending_worker_records": sum(row["status"] == "pending" for row in attempts)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "advance", "dispatch", "fail", "ingest", "freeze-evaluation", "ingest-review", "verify", "report"):
        command = sub.add_parser(name)
        command.add_argument("--out", type=Path, required=True)
        if name == "prepare":
            command.add_argument("--dataset", type=Path, required=True)
            command.add_argument("--fixture", action="store_true")
            command.add_argument("--action-contract-version", type=int, choices=(1, 2), default=1)
            command.add_argument("--generation-policy", choices=(
                "original", "independent_antecedents_v1", "claim_evidence_obligations_v1", "evidence_exclusion_v1"), default="original")
            command.add_argument("--source-frame-policy", choices=(
                "original", "p309_next240_v1", "p313_481_720_v1"), default="original")
            command.add_argument("--selection-manifest", type=Path)
            command.add_argument("--index-snapshot", type=Path)
            command.add_argument("--exclusion-manifest", type=Path)
        if name in ("dispatch", "fail", "ingest", "ingest-review"): command.add_argument("--id", required=True)
        if name == "dispatch": command.add_argument("--worker", required=True)
        if name == "fail": command.add_argument("--reason", required=True)
        if name in ("ingest", "ingest-review"): command.add_argument("--response", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare": value = prepare(args.dataset, args.out, fixture=args.fixture,
        selection_manifest=args.selection_manifest, index_snapshot=args.index_snapshot, exclusion_manifest=args.exclusion_manifest,
        action_contract_version=args.action_contract_version, generation_policy=args.generation_policy,
        source_frame_policy=args.source_frame_policy)
    elif args.command == "advance": value = advance(args.out)
    elif args.command == "dispatch": value = register_dispatch(args.out, args.id, args.worker)
    elif args.command == "fail": value = record_failure(args.out, args.id, args.reason)
    elif args.command == "ingest": value = ingest_generation(args.out, args.id, args.response)
    elif args.command == "freeze-evaluation": value = freeze_evaluation(args.out)
    elif args.command == "ingest-review": value = ingest_review(args.out, args.id, args.response)
    elif args.command == "report": value = report(args.out)
    else: value = verify(args.out)
    print(canonical(value).decode())


if __name__ == "__main__":
    main()
