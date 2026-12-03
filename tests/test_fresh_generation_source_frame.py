"""P3-09 source-frame software checks; fabricated ledgers are not live readiness."""

import builtins
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import fresh_generation_selection as original
from benchmarks import fresh_generation_selection_next240 as selection
from benchmarks import fresh_generation_trial as trial
from tests.test_fresh_generation_policy import POLICY as GENERATION_POLICY, finish
from tests.test_fresh_generation_review import dataset
from tests.test_fresh_generation_selection import inputs as original_inputs
from tests.test_fresh_generation_trial import save


POLICY = "p309_next240_v1"


def inputs():
    """Independent expected window in a fabricated, deliberately reversed index."""
    rows = []
    for i in range(485):
        cik = 1000000 + i
        path = f"edgar/data/{cik}/{cik:010d}-25-{i:06d}.txt"
        rows.append(f"{cik}|Fictional Fixture {i}|8-K|2025-01-02|{path}")
    text = "Fabricated index fixture\nCIK|Company Name|Form Type|Date Filed|Filename\n-----\n"
    text += "123|Not an anchor|8-K/A|2025-01-01|edgar/data/123/skip.txt\n"
    text += "\n".join(reversed(rows)) + "\n"
    records, cases, notes = [], [], {}
    for i in range(240, 480):
        cik = 1000000 + i
        ident = f"edgar/data/{cik}/{cik:010d}-25-{i:06d}.txt"
        url = "https://www.sec.gov/Archives/" + ident
        offset = i - 240
        case_id = f"F-{offset + 1:02}" if offset < 6 else None
        stratum = ("availability", "transmission", "mechanism")[offset // 2] if offset < 6 else None
        records.append({"record_id": ident, "source_url": url, "published_date": "2025-01-02",
                        "issuer_key": str(cik).zfill(10), "event_family_key": f"fixture-event-{i}",
                        "stratum": stratum, "eligible": offset < 6,
                        "reason": "Fabricated software classification, no real source reading.",
                        "case_id": case_id})
        if case_id:
            cases.append({"id": case_id, "initial_evidence_ids": ["e0"],
                          "evidence": [{"id": "e0", "source": url}]})
            notes[case_id] = {"selection_record_id": ident, "issuer_key": str(cik).zfill(10),
                              "event_family_key": f"fixture-event-{i}"}
    exposure = json.dumps({"version": 1, "issuer_keys": ["9999999999"],
                           "event_family_keys": ["past-fixture"]})
    manifest = {"version": 2, "frame_id": selection.FRAME_ID, "source_frame_sha256": "a" * 64,
                "case_ids": [c["id"] for c in cases], "output_blind": True, "records": records,
                "index_snapshot": {"url": selection.INDEX_URL, "retrieved_at": "2026-12-03T00:00:00Z",
                                   "sha256": sha256(text.encode()).hexdigest()},
                "eligibility_exclusion_manifest_sha256": sha256(exposure.encode()).hexdigest()}
    return manifest, text, exposure, {"cases": cases, "case_notes": notes}


def validate_fixture(values):
    # Explicit internal pure-helper exercise. Public APIs additionally require
    # the real pinned index bytes; this result cannot prepare an archival trial.
    return selection._validate_ledger(*values, "a" * 64)


def test_fixed_window_uses_input_ordering_without_replacing_excluded_rows():
    values = inputs()
    saved = deepcopy(values)
    assert validate_fixture(values) == values[0]
    assert values == saved
    rows = selection._index_window(values[1])
    assert len(rows) == 240
    assert rows[0]["issuer_key"] == "0001000240"
    assert rows[-1]["issuer_key"] == "0001000479"
    assert not {row["record_id"] for row in rows} & {
        row["record_id"] for row in original.index_prefix(values[1])}


def test_public_entry_points_require_real_archived_index_bytes():
    values = inputs()
    for text in (values[1], values[1] + "\n"):
        with pytest.raises(ValueError, match="pinned index snapshot"):
            selection.index_window(text)
        with pytest.raises(ValueError, match="pinned index snapshot"):
            selection.validate_selection(values[0], text, values[2], values[3], "a" * 64)
    with pytest.raises(ValueError, match="UTF-8 text"):
        selection.index_window(values[1].encode())


@pytest.mark.parametrize("mutation", ["short", "duplicate", "quarter", "malformed"])
def test_parser_rejects_incomplete_or_invalid_source_index(mutation):
    text = inputs()[1]
    if mutation == "short":
        text = "\n".join(text.splitlines()[:470])
    elif mutation == "duplicate":
        text += text.splitlines()[-1] + "\n"
    elif mutation == "quarter":
        text = text.replace("|2025-01-02|", "|2025-04-01|", 1)
    else:
        text += "malformed\n"
    with pytest.raises(ValueError):
        selection._index_window(text)


@pytest.mark.parametrize("field,value", [
    ("version", 1), ("version", True), ("frame_id", original.FRAME_ID),
    ("source_frame_sha256", "b" * 64), ("output_blind", 1),
])
def test_new_contract_cannot_be_confused_with_legacy_or_self_attestation(field, value):
    values = inputs()
    values[0][field] = value
    with pytest.raises(ValueError):
        validate_fixture(values)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "first240", "row481", "metadata", "unsorted", "skip_first", "wrong_case_binding"])
def test_complete_ledger_and_deterministic_allocation_are_required(mutation):
    values = inputs()
    records = values[0]["records"]
    if mutation == "missing":
        records.pop()
    elif mutation == "duplicate":
        records[-1] = deepcopy(records[-2])
    elif mutation == "first240":
        records[0].update(original.index_prefix(values[1])[0])
    elif mutation == "row481":
        records[-1]["record_id"] = "edgar/data/1000480/0001000480-25-000480.txt"
    elif mutation == "metadata":
        records[0]["issuer_key"] = "9999999999"
    elif mutation == "unsorted":
        records.reverse()
    elif mutation == "skip_first":
        records[0]["case_id"] = None
    else:
        values[3]["case_notes"]["F-01"]["selection_record_id"] = "wrong"
    with pytest.raises(ValueError):
        validate_fixture(values)


@pytest.mark.parametrize("key", ["issuer_keys", "event_family_keys"])
def test_exposed_eligible_cases_are_rejected_without_refilling_window(key):
    values = list(inputs())
    exposure = json.loads(values[2])
    exposure[key].append(values[0]["records"][0]["issuer_key" if key == "issuer_keys" else "event_family_key"])
    values[2] = json.dumps(exposure)
    values[0]["eligibility_exclusion_manifest_sha256"] = sha256(values[2].encode()).hexdigest()
    with pytest.raises(ValueError, match="Previously exposed"):
        validate_fixture(values)


def test_exclusion_snapshot_is_byte_bound_and_source_must_be_initial():
    values = list(inputs())
    values[2] += "\n"
    with pytest.raises(ValueError, match="snapshot hash"):
        validate_fixture(values)
    values = inputs()
    values[3]["cases"][0]["evidence"][0]["source"] = "https://example.invalid/wrong"
    with pytest.raises(ValueError, match="initial evidence"):
        validate_fixture(values)


@pytest.fixture
def frozen_frame_repo(tmp_path, monkeypatch):
    original_repo, copied = trial.REPO, tmp_path / "frozen-frame-repository"
    for name in trial.sealed_files(2, GENERATION_POLICY, POLICY):
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original_repo / name, target)
    gitdir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"],
                                    cwd=original_repo, text=True).strip()
    (copied / ".git").write_text(f"gitdir: {gitdir}\n")
    monkeypatch.setattr(trial, "REPO", copied)
    return copied


def prepare_fixture(tmp_path, name="trial", **kwargs):
    source = save(tmp_path / "synthetic-input.json", dataset())
    root = tmp_path / name
    trial.prepare(source, root, fixture=True, action_contract_version=2,
                  generation_policy=GENERATION_POLICY, **kwargs)
    return root


@pytest.mark.parametrize("invalid", [None, True, 1, "", "next240", {}, []])
def test_invalid_policy_is_rejected_before_creating_trial(tmp_path, invalid):
    source = save(tmp_path / "input.json", dataset())
    with pytest.raises(ValueError, match="source_frame_policy"):
        trial.prepare(source, tmp_path / "blocked", fixture=True, source_frame_policy=invalid)
    with pytest.raises(ValueError, match="source_frame_policy"):
        trial.sealed_files(source_frame_policy=invalid)
    assert not (tmp_path / "blocked").exists()


def test_default_selection_and_dependency_inventory_remain_legacy(monkeypatch):
    for version in (1, 2):
        assert trial.sealed_files(version) == trial.sealed_files(version, source_frame_policy="original")
        assert not set(trial.SOURCE_FRAME_FILES) & set(trial.sealed_files(version))
    assert trial.sealed_files(2, GENERATION_POLICY, POLICY) == (
        trial.sealed_files(2, GENERATION_POLICY) + trial.SOURCE_FRAME_FILES)
    values = original_inputs()
    values[0]["source_frame_sha256"] = trial.file_hash(trial.REPO / trial.DOCS / "source-selection.md")
    old_import = builtins.__import__
    def guarded_import(name, *args, **kwargs):
        if name == "benchmarks.fresh_generation_selection_next240":
            raise AssertionError("Default path imported the opt-in module")
        return old_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded_import)
    assert trial._selection_inputs(values[3], values[0], values[1], values[2]) == values[0]


def test_opt_in_routes_to_new_method_hash_without_changing_legacy(tmp_path, frozen_frame_repo, monkeypatch):
    calls = []
    def record(*args):
        calls.append(args)
        return {"stub": "routing-only-not-archival-validation"}
    monkeypatch.setattr(selection, "validate_selection", record)
    assert trial._selection_inputs({}, {}, "index", "exclusions", source_frame_policy=POLICY) == {
        "stub": "routing-only-not-archival-validation"}
    assert calls[0][-1] == trial.file_hash(trial.REPO / trial.SOURCE_FRAME_DOCS / "source-selection.md")


def test_fixture_seals_source_policy_without_claiming_real_selection(tmp_path, frozen_frame_repo):
    root = prepare_fixture(tmp_path, source_frame_policy=POLICY)
    seal, _ = trial.load_trial(root)
    assert seal["source_frame_policy"] == POLICY
    assert seal["fixture_mode"] is True and seal["requested_model"] is None
    assert set(seal["private_preflight_files"]) == {"private/reference-reachability.json"}
    assert trial.verify(root)["source_frame_policy"] == POLICY
    source = tmp_path / "synthetic-input.json"
    with pytest.raises(ValueError, match="cannot claim real selection"):
        trial.prepare(source, tmp_path / "invalid", fixture=True,
                      source_frame_policy=POLICY, selection_manifest=source)


@pytest.mark.parametrize("change", ["remove", "original", None, "unknown"])
def test_resealed_policy_tampering_cannot_resume_different_source_frame(tmp_path, frozen_frame_repo, change):
    root = prepare_fixture(tmp_path, source_frame_policy=POLICY)
    seal = trial.read(root / "trial-seal.json")
    seal.pop("seal_sha256")
    if change == "remove":
        seal.pop("source_frame_policy")
    else:
        seal["source_frame_policy"] = change
    save(root / "trial-seal.json", trial._seal(seal))
    with pytest.raises(ValueError, match="source_frame_policy|coverage mismatch"):
        trial.load_trial(root)


@pytest.mark.parametrize("relative", trial.SOURCE_FRAME_FILES)
def test_changed_opt_in_source_or_method_invalidates_sealed_trial(tmp_path, frozen_frame_repo, relative):
    root = prepare_fixture(tmp_path, source_frame_policy=POLICY)
    path = trial.REPO / relative
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Frozen implementation/protocol changed"):
        trial.load_trial(root)


def test_full_synthetic_pipeline_keeps_both_worker_and_review_packets_identical(tmp_path, frozen_frame_repo):
    original_root = prepare_fixture(tmp_path, "original")
    new_root = prepare_fixture(tmp_path, "next240", source_frame_policy=POLICY)
    original_result, new_result = finish(original_root), finish(new_root)
    assert "source_frame_policy" not in original_result
    assert new_result["source_frame_policy"] == POLICY
    assert new_result["experimental_worker_starts"] == 0
    assert new_result["real_evidence_development_mode"] is False
    assert new_result["semantic_verified"] is False
    assert new_result["pilot_gate"]["passed"] is False
    assert trial.verify(new_root)["integrity_verified"] is True
    for source in (original_root / "requests").glob("*.json"):
        other = new_root / "requests" / source.name
        assert source.read_bytes() == other.read_bytes()
        assert "source_frame_policy" not in source.read_text()
        assert POLICY not in source.read_text()
    for arm in ("direct_astra", "hypogen"):
        assert trial.history(original_root, arm) == trial.history(new_root, arm)


def test_cli_exposes_explicit_opt_in_and_keeps_default_original(tmp_path, frozen_frame_repo, monkeypatch, capsys):
    source = save(tmp_path / "input.json", dataset())
    for index, policy in enumerate((None, POLICY)):
        root = tmp_path / f"cli-{index}"
        argv = ["fresh-generation-check", "prepare", "--out", str(root),
                "--dataset", str(source), "--fixture"]
        if policy:
            argv += ["--source-frame-policy", policy]
        monkeypatch.setattr("sys.argv", argv)
        trial.main()
        seal = json.loads(capsys.readouterr().out)
        assert seal.get("source_frame_policy", "original") == (policy or "original")
        assert trial.load_trial(root)[0] == seal
