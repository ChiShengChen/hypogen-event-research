"""Opt-in, candidate-independent byte lock for a development benchmark.

Not a source adjudicator or a replacement for the native trial seal/scorer.
No generation, network access, source selection or quality claim.
"""
import hashlib
import json
import re
from pathlib import Path

ROLES = frozenset({"dataset", "selection_ledger", "exposure_ledger", "source_receipts",
                   "reference_adjudication", "target_order", "native_method_inventory",
                   "direct_prompt", "response_contract", "evaluation_contract"})
BUDGET = {"cases": 6, "worker_starts": 8, "retries": 2, "actions_per_case_arm": 2,
          "new_paid_model_calls": 0}
GATES = {"Q_min_delta": 0.5, "D_min_delta": 0.5, "R_at_2_strict_improvement": True,
         "both_reviews": True, "native_guards_required": True}


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _strict_equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(right, dict):
        return left.keys() == right.keys() and all(_strict_equal(left[k], v) for k, v in right.items())
    return left == right


def verify_lock(root, raw_lock, expected_lock_sha256):
    """Check external pre-output digest, fixed contracts and exact private bytes.

    A digest must be recorded independently before any arm output. Success
    means only bytes match; reviewer independence and time/scope remain separate.
    """
    if not isinstance(raw_lock, bytes) or _digest(raw_lock) != expected_lock_sha256:
        raise ValueError("lock digest differs from external preregistration")
    lock = json.loads(raw_lock, object_pairs_hook=_pairs)
    if type(lock) is not dict or set(lock) != {"version", "data_role", "native_commit", "budget", "gates", "artifacts"}:
        raise ValueError("lock fields mismatch")
    if type(lock["version"]) is not int or lock["version"] != 1 or lock["data_role"] != "development":
        raise ValueError("unsupported lock version or data role")
    if not isinstance(lock["native_commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", lock["native_commit"]):
        raise ValueError("native commit must be an exact Git SHA")
    if not _strict_equal(lock["budget"], BUDGET) or not _strict_equal(lock["gates"], GATES):
        raise ValueError("budget or gates differ from fixed contract")
    artifacts = lock["artifacts"]
    if type(artifacts) is not dict or artifacts.keys() != ROLES:
        raise ValueError("required artifact roles mismatch")
    root = Path(root).resolve(strict=True)
    seen = set()
    for entry in artifacts.values():
        if type(entry) is not dict or set(entry) != {"path", "sha256"}:
            raise ValueError("artifact entry fields mismatch")
        name, digest = entry["path"], entry["sha256"]
        if not isinstance(name, str) or not name or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("artifact path or digest invalid")
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("artifact path escapes root")
        path = (root / rel).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file() or path in seen:
            raise ValueError("artifact missing, aliased or outside root")
        seen.add(path)
        if _digest(path.read_bytes()) != digest:
            raise ValueError("artifact bytes changed")
    return {"lock_sha256": expected_lock_sha256, "artifact_count": len(seen),
            "byte_identity_verified": True, "semantic_readiness_verified": False}
