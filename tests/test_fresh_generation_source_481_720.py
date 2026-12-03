"""P3-13 fabricated engineering fixtures; no real index rows or sources are read."""

import builtins
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from benchmarks import fresh_generation_core as core
from benchmarks import fresh_generation_selection as original
from benchmarks import fresh_generation_selection_next240 as previous
from benchmarks import fresh_generation_selection_481_720 as selection
from benchmarks import fresh_generation_trial as trial
from tests.test_fresh_generation_action_trial import scripted_response
from tests.test_fresh_generation_policy import finish
from tests.test_fresh_generation_review import dataset
from tests.test_fresh_generation_selection import inputs as original_inputs
from tests.test_fresh_generation_trial import save


POLICY = "p313_481_720_v1"
GENERATION_POLICY = "claim_evidence_obligations_v1"
# Captured before P3-13 edits at c6f7bd312ccd37724814e74b1fb4b6bcb44747b3.
OLD_INVENTORY_HASHES = {
    (1, "original", "original"): "f2c2aecd20c0b9d3087dad9ac15db858241cbc86d63fe6da78174914640702d4",
    (1, "original", "p309_next240_v1"): "ef352648c0a9496372eda66a73ed02e06829d392b9d55e17aad571cd2301779c",
    (2, "original", "original"): "b20dafd70b0a954937722bdfc76b03d4523454962dd0cb1cdc49e4d69c229725",
    (2, "original", "p309_next240_v1"): "9362791f5cdb724f9ed064830957ba6f04522c7ba30987b619799eb97645f270",
    (2, "independent_antecedents_v1", "original"): "2d01871026c86a8368b275c6223e6b6709cfcfb9f8fcdce900449a8fffc6b2b7",
    (2, "independent_antecedents_v1", "p309_next240_v1"): "9879563d31b39cf7f10e53b3d200f8d500760e4356c3e9121fb0881706a0975c",
    (2, GENERATION_POLICY, "original"): "56f66b17765dbeaf26aca343f39046ed8ec23cbcdce077076f8b04ae1f8e98ef",
    (2, GENERATION_POLICY, "p309_next240_v1"): "0e863a28e7c3ac117019050ed877df57f75867e6d4fe5997bfbdd3e3b3e3ace5",
}
OLD_SOURCE_HASHES = {
    "benchmarks/fresh_generation_selection.py": "bb9b921935d552940bbe0d13be9ca29ac07f68eac00f37f6f947b5aa68fcbc07",
    "benchmarks/fresh_generation_selection_next240.py": "adb670cef515d6e4149a9cfa0f78e253e678918fe9aee7d40a88ba4d2e24e6ec",
    "docs/experiments/fresh-generation-check/source-selection.md": "1f6ecb3eebb4c84a78d666e6c01a8ad34d2cb3126850891f894416d4af519102",
    "docs/experiments/independent-antecedent-source-preflight/source-selection.md": "7d8b1d94854ee529c707a286e724eb14fb897ea0ebce7fd6b018c7bdf671ce0d",
}
OLD_REQUEST_HASHES = {
    "direct_astra-s0.json": "0d8b067883a2d1b31551189c6526241458c40807d6e31a6f5b140df58503d89d",
    "direct_astra-s1.json": "72b9e4dc9a0bd72f3734ff915e02c429375df74eea0ca22d964e64a490cfa707",
    "direct_astra-s2.json": "278241b9d154486183d81ff3a0106b561f4086cba44023baa7d16b8de06b9171",
    "hypogen-s0.json": "653ed94d0e5f359dd5c7b8a4db72b1ebaf6f155c21fc2be86607c594b59ed902",
    "hypogen-s1.json": "80976521fe0f1d5811c1dfeea486b38af650f5a0b5fbbf7d7b9a929f1ceb198a",
    "hypogen-s2.json": "fe5cf4a66566717aab696142c72b7047d6a4f39735081c70dd78337d67d83276",
    "review-1.json": "4855cd1b36f2237b2e8cd50f4653f54202161c36296e4926ef46292b18dd6600",
    "review-2.json": "81de112b9eb32104f503c83fa1b87dec784ec8dc0d460daf8d25be785f28f992",
}


def inputs(*, filed="2025-01-02"):
    rows = []
    for i in range(725):
        cik = 2000000 + i
        name = f"edgar/data/{cik}/{cik:010d}-25-{i:06d}.txt"
        rows.append(f"{cik}|Fabricated Fixture {i}|8-K|{filed}|{name}")
    text = "Fabricated index fixture\nCIK|Company Name|Form Type|Date Filed|Filename\n-----\n"
    text += "123|Not an anchor|8-K/A|2025-01-01|edgar/data/123/skip.txt\n"
    text += "\n".join(reversed(rows)) + "\n"
    cutoff = datetime.fromisoformat(filed + "T23:59:59+00:00")
    records, cases, notes = [], [], {}
    for i in range(480, 720):
        cik, offset = 2000000 + i, i - 480
        ident = f"edgar/data/{cik}/{cik:010d}-25-{i:06d}.txt"
        url = "https://www.sec.gov/Archives/" + ident
        case_id = f"F-{offset + 1:02}" if offset < 6 else None
        stratum = ("availability", "transmission", "mechanism")[offset // 2] if offset < 6 else None
        records.append({"record_id": ident, "source_url": url, "published_date": filed,
                        "issuer_key": str(cik).zfill(10), "event_family_key": f"fixture-event-{i}",
                        "stratum": stratum, "eligible": offset < 6,
                        "reason": "Fabricated classification only; no real metadata or source was read.",
                        "case_id": case_id})
        if case_id:
            cases.append({"id": case_id, "initial_evidence_ids": ["e0"],
                          "cutoff": cutoff.isoformat(), "horizon_end": (cutoff + timedelta(days=90)).isoformat(),
                          "evidence": [{"id": "e0", "source": url}]})
            notes[case_id] = {"selection_record_id": ident, "issuer_key": str(cik).zfill(10),
                              "event_family_key": f"fixture-event-{i}"}
    exposure = json.dumps({"version": 1, "issuer_keys": ["9999999999"], "event_family_keys": ["past-fixture"]})
    manifest = {"version": 3, "frame_id": selection.FRAME_ID, "source_frame_sha256": "a" * 64,
                "case_ids": [case["id"] for case in cases], "output_blind": True, "records": records,
                "index_snapshot": {"url": selection.INDEX_URL, "retrieved_at": "2026-12-03T00:00:00Z",
                                   "sha256": sha256(text.encode()).hexdigest()},
                "eligibility_exclusion_manifest_sha256": sha256(exposure.encode()).hexdigest()}
    return manifest, text, exposure, {"cases": cases, "case_notes": notes}


def validate_fixture(values):
    # A private pure helper permits fabricated inputs; public entry points pin
    # real bytes and cannot prepare a live trial using these fixtures.
    return selection._validate_ledger(*values, "a" * 64)


def sort_records(records):
    order = {name: i for i, name in enumerate((*selection.STRATA, None))}
    records.sort(key=lambda row: (order[row["stratum"]], row["published_date"], row["source_url"], row["record_id"]))


def test_fixed_window_exact_boundaries_are_disjoint_from_both_old_frames():
    values = inputs()
    saved = deepcopy(values)
    assert validate_fixture(values) == values[0] and values == saved
    rows = selection._index_window(values[1])
    assert len(rows) == 240
    assert rows[0]["issuer_key"] == "0002000480"
    assert rows[-1]["issuer_key"] == "0002000719"
    earlier = original.index_prefix(values[1]) + previous._index_window(values[1])
    assert not {row["record_id"] for row in rows} & {row["record_id"] for row in earlier}


def test_public_apis_pin_original_index_and_offer_no_fixture_bypass():
    values = inputs()
    assert selection.INDEX_SHA256 == previous.INDEX_SHA256 == "0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f"
    for text in (values[1], values[1] + "\n"):
        with pytest.raises(ValueError, match="pinned index snapshot"):
            selection.index_window(text)
        with pytest.raises(ValueError, match="pinned index snapshot"):
            selection.validate_selection(values[0], text, values[2], values[3], "a" * 64)
    with pytest.raises(ValueError, match="UTF-8 text"):
        selection.index_window(values[1].encode())
    with pytest.raises(TypeError):
        selection.index_window(values[1], bypass_hash=True)


@pytest.mark.parametrize("mutation", ["short", "duplicate", "quarter", "malformed", "path", "cik"])
def test_parser_rejects_incomplete_or_invalid_index(mutation):
    text = inputs()[1]
    if mutation == "short":
        text = "\n".join(text.splitlines()[:700])
    elif mutation == "duplicate":
        text += text.splitlines()[-1] + "\n"
    elif mutation == "quarter":
        text = text.replace("|2025-01-02|", "|2025-04-01|", 1)
    elif mutation == "malformed":
        text += "invalid\n"
    elif mutation == "path":
        text = text.replace("edgar/data/2000724/", "edgar/data/../2000724/", 1)
    else:
        text = text.replace("2000724|Fabricated", "not-a-cik|Fabricated", 1)
    with pytest.raises(ValueError):
        selection._index_window(text)


@pytest.mark.parametrize("field,value", [
    ("version", 1), ("version", 2), ("version", True), ("version", 3.0),
    ("frame_id", previous.FRAME_ID), ("source_frame_sha256", "b" * 64), ("output_blind", 1),
])
def test_strict_v3_identity_and_method_binding(field, value):
    values = inputs()
    values[0][field] = value
    with pytest.raises(ValueError):
        validate_fixture(values)


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "earlier_frame", "row721", "metadata", "unsorted",
                                      "skip_first", "wrong_binding", "case_order", "quota", "unselected_case"])
def test_complete_ledger_fixed_selection_and_identity_are_required(mutation):
    values = inputs()
    records = values[0]["records"]
    if mutation == "missing":
        records.pop()
    elif mutation == "duplicate":
        records[-1] = deepcopy(records[-2])
    elif mutation == "earlier_frame":
        records[0].update(previous._index_window(values[1])[-1])
    elif mutation == "row721":
        records[-1]["record_id"] = "edgar/data/2000720/0002000720-25-000720.txt"
    elif mutation == "metadata":
        records[0]["source_url"] = records[0]["source_url"].replace("www.sec.gov", "example.invalid")
    elif mutation == "unsorted":
        records.reverse()
    elif mutation == "skip_first":
        records[0]["case_id"] = None
    elif mutation == "wrong_binding":
        values[3]["case_notes"]["F-01"]["event_family_key"] = "unrelated-event"
    elif mutation == "case_order":
        values[3]["cases"].reverse()
    elif mutation == "quota":
        records[5].update(eligible=False, case_id=None)
    else:
        records[-1]["case_id"] = "unexpected-case"
    with pytest.raises(ValueError):
        validate_fixture(values)


@pytest.mark.parametrize("key", ["issuer_keys", "event_family_keys"])
def test_prior_exposure_rejection_and_byte_bound_snapshot(key):
    values = list(inputs())
    exposure = json.loads(values[2])
    exposure[key].append(values[0]["records"][0]["issuer_key" if key == "issuer_keys" else "event_family_key"])
    values[2] = json.dumps(exposure)
    with pytest.raises(ValueError, match="snapshot hash"):
        validate_fixture(values)
    values[0]["eligibility_exclusion_manifest_sha256"] = sha256(values[2].encode()).hexdigest()
    with pytest.raises(ValueError, match="Previously exposed"):
        validate_fixture(values)


def test_selected_source_must_be_visible_initial_evidence():
    values = inputs()
    values[3]["cases"][0]["initial_evidence_ids"] = []
    with pytest.raises(ValueError, match="initial evidence"):
        validate_fixture(values)


def test_eligible_beyond_quota_still_occupies_global_event_representative():
    values = inputs()
    records = values[0]["records"]
    extra, later = records[6], records[2]
    extra.update(stratum="availability", eligible=True)
    sort_records(records)
    # A third distinct eligible availability representative is retained but
    # unselected. It must not be ignored when deduplicating a later stratum.
    assert validate_fixture(values) == values[0]
    later["event_family_key"] = extra["event_family_key"]
    values[3]["case_notes"][later["case_id"]]["event_family_key"] = extra["event_family_key"]
    with pytest.raises(ValueError, match="Eligible representatives"):
        validate_fixture(values)


def test_unqualified_earlier_record_does_not_reserve_an_event_representative():
    values = inputs()
    records = values[0]["records"]
    earlier, later = records[6], records[2]
    earlier.update(stratum="availability", eligible=False, event_family_key=later["event_family_key"])
    sort_records(records)
    assert validate_fixture(values) == values[0]


def test_two_distinct_filings_from_same_issuer_cannot_both_be_eligible():
    values = list(inputs())
    first, second = values[0]["records"][:2]
    previous_id = second["record_id"]
    replacement_id = previous_id.replace("2000481", "2000480")
    # Preserve two distinct accessions/filenames while changing the second
    # filing's declared issuer consistently in index, ledger and case binding.
    assert replacement_id != first["record_id"]
    old_line = f'2000481|Fabricated Fixture 481|8-K|2025-01-02|{previous_id}'
    new_line = f'2000480|Fabricated Fixture 481|8-K|2025-01-02|{replacement_id}'
    assert values[1].count(old_line) == 1
    values[1] = values[1].replace(old_line, new_line)
    values[0]["index_snapshot"]["sha256"] = sha256(values[1].encode()).hexdigest()
    second.update(record_id=replacement_id, source_url="https://www.sec.gov/Archives/" + replacement_id,
                  issuer_key=first["issuer_key"])
    note = values[3]["case_notes"][second["case_id"]]
    note.update(selection_record_id=replacement_id, issuer_key=first["issuer_key"])
    values[3]["cases"][1]["evidence"][0]["source"] = second["source_url"]
    with pytest.raises(ValueError, match="Eligible representatives"):
        validate_fixture(values)


@pytest.mark.parametrize("field,value,match", [
    ("cutoff", "2025-01-02T23:59:58Z", "cutoff must equal"),
    ("cutoff", "2025-01-03T23:59:59Z", "cutoff must equal"),
    ("cutoff", "2025-01-02T23:59:59.000001Z", "cutoff must equal"),
    ("cutoff", "2025-01-03T07:59:59+08:00", "must use UTC"),
    ("cutoff", "2025-01-02T23:59:59", "include a timezone"),
    ("horizon_end", "2025-01-02T23:59:59Z", "exactly 90 days"),
    ("horizon_end", "2025-04-02T23:59:58Z", "exactly 90 days"),
    ("horizon_end", "2025-04-03T23:59:59Z", "exactly 90 days"),
    ("horizon_end", "2025-04-03T07:59:59+08:00", "must use UTC"),
    ("horizon_end", "2025-04-02T23:59:59", "include a timezone"),
])
def test_cutoff_and_horizon_are_exact_aware_utc_values(field, value, match):
    values = inputs()
    values[3]["cases"][0][field] = value
    with pytest.raises(ValueError, match=match):
        validate_fixture(values)


@pytest.mark.parametrize("filed,expected", [("2025-01-31", "2025-05-01T23:59:59+00:00"),
                                            ("2025-03-31", "2025-06-29T23:59:59+00:00")])
def test_horizon_uses_ninety_days_not_calendar_months(filed, expected):
    values = inputs(filed=filed)
    assert values[3]["cases"][0]["horizon_end"] == expected
    assert validate_fixture(values) == values[0]


def clock_fixture():
    data = dataset()
    case = data["cases"][0]
    case["cutoff"] = "2025-01-02T23:59:59+00:00"
    case["horizon_end"] = "2025-04-02T23:59:59+00:00"
    case["evidence"][1]["available_at"] = "2025-02-01T12:00:00Z"
    case["actions"][0]["available_at"] = "2025-02-01T12:00:00Z"
    return data


def test_longer_horizon_does_not_advance_check_only_clock_or_reveal_future_source():
    data, past = clock_fixture(), []
    for stage in range(3):
        packet = core.build_request(data, "hypogen", past, action_contract_version=2, generation_policy=GENERATION_POLICY)
        view = packet["context"]["cases"][0]
        assert view["as_of"] == data["cases"][0]["cutoff"]
        assert "e1" not in {item["id"] for item in view["evidence"]}
        assert not any(item["kind"] == "wait" or item["id"] == "operations" for item in view["action_options"])
        past.append(scripted_response(packet, {("hypogen", 0, "FIX-1"): ("ask", "address")}))


@pytest.mark.parametrize("announced,allowed", [("2025-04-01", True), ("2025-04-02", False)])
def test_dated_wait_checkpoint_must_fit_fixed_horizon(announced, allowed):
    data = clock_fixture()
    case = data["cases"][0]
    quote = f"Fictional status release scheduled for {announced}."
    case["evidence"][0]["quote"] = quote
    case["wait_bindings"] = [{"action_id": "operations", "announcement_evidence_id": "e0",
                              "announced_for": announced, "announcement_quote": quote}]
    data["receipts"][0]["excerpt_sha256"] = core.excerpt_digest(quote)
    packet = core.build_request(data, "hypogen", [], action_contract_version=2, generation_policy=GENERATION_POLICY)
    waits = [row for row in packet["context"]["cases"][0]["action_options"] if row["kind"] == "wait"]
    assert bool(waits) is allowed
    if allowed:
        assert waits[0]["checkpoint_at"] == "2025-04-02T12:00:00+00:00"


def test_old_source_code_methods_and_all_eight_inventories_remain_unchanged():
    for args, expected in OLD_INVENTORY_HASHES.items():
        assert core.digest(trial.sealed_files(*args)) == expected
        assert not set(trial.P313_SOURCE_FRAME_FILES) & set(trial.sealed_files(*args))
    for name, expected in OLD_SOURCE_HASHES.items():
        assert trial.file_hash(trial.REPO / name) == expected
    assert trial.sealed_files(2, GENERATION_POLICY, POLICY) == (
        trial.sealed_files(2, GENERATION_POLICY) + trial.P313_SOURCE_FRAME_FILES)
    assert not set(trial.SOURCE_FRAME_FILES) & set(trial.sealed_files(2, GENERATION_POLICY, POLICY))


def test_original_route_does_not_import_either_new_frame_module(monkeypatch):
    values = original_inputs()
    values[0]["source_frame_sha256"] = trial.file_hash(trial.REPO / trial.DOCS / "source-selection.md")
    native_import = builtins.__import__

    def guarded(name, *args, **kwargs):
        if name in ("benchmarks.fresh_generation_selection_next240", "benchmarks.fresh_generation_selection_481_720"):
            raise AssertionError("Original route imported a newer frame")
        return native_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded)
    assert trial._selection_inputs(values[3], values[0], values[1], values[2]) == values[0]


@pytest.fixture
def frozen_frame_repo(tmp_path, monkeypatch):
    original_repo, copied = trial.REPO, tmp_path / "frozen-p313-frame-repository"
    names = set(trial.sealed_files(2, GENERATION_POLICY, POLICY)) | set(trial.sealed_files(2, GENERATION_POLICY, "p309_next240_v1"))
    for name in names:
        target = copied / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original_repo / name, target)
    gitdir = subprocess.check_output(["git", "rev-parse", "--absolute-git-dir"], cwd=original_repo, text=True).strip()
    (copied / ".git").write_text(f"gitdir: {gitdir}\n")
    monkeypatch.setattr(trial, "REPO", copied)
    return copied


def prepare_fixture(tmp_path, name="trial", *, frame=POLICY, **kwargs):
    source = save(tmp_path / "synthetic-input.json", dataset())
    root = tmp_path / name
    trial.prepare(source, root, fixture=True, action_contract_version=2,
                  generation_policy=GENERATION_POLICY, source_frame_policy=frame, **kwargs)
    return root


@pytest.mark.parametrize("invalid", [None, True, 1, "", "481-720", {}, []])
def test_invalid_frame_policy_fails_before_trial_creation(tmp_path, invalid):
    with pytest.raises(ValueError, match="source_frame_policy"):
        trial.prepare(tmp_path / "unread.json", tmp_path / "blocked", fixture=True, source_frame_policy=invalid)
    with pytest.raises(ValueError, match="source_frame_policy"):
        trial.sealed_files(source_frame_policy=invalid)
    assert not (tmp_path / "blocked").exists()


@pytest.mark.parametrize("frame,module,docs", [(POLICY, selection, trial.P313_SOURCE_FRAME_DOCS),
                                             ("p309_next240_v1", previous, trial.SOURCE_FRAME_DOCS)])
def test_explicit_routes_bind_their_own_method_hash(tmp_path, frozen_frame_repo, monkeypatch, frame, module, docs):
    calls = []

    def record(*args):
        calls.append(args)
        return {"stub": "routing-only-not-archival-readiness"}

    monkeypatch.setattr(module, "validate_selection", record)
    assert trial._selection_inputs({}, {}, "fabricated-index", "fabricated-exclusions", source_frame_policy=frame) == {
        "stub": "routing-only-not-archival-readiness"}
    assert calls[0][-1] == trial.file_hash(trial.REPO / docs / "source-selection.md")


def test_fixture_seals_policy_but_cannot_claim_archival_selection(tmp_path, frozen_frame_repo):
    root = prepare_fixture(tmp_path)
    seal, _ = trial.load_trial(root)
    assert seal["source_frame_policy"] == POLICY
    assert seal["fixture_mode"] is True and seal["requested_model"] is None
    assert set(seal["private_preflight_files"]) == {"private/reference-reachability.json"}
    assert trial.verify(root)["source_frame_policy"] == POLICY
    with pytest.raises(ValueError, match="cannot claim real selection"):
        prepare_fixture(tmp_path, "invalid", selection_manifest=tmp_path / "synthetic-input.json")


@pytest.mark.parametrize("change", ["remove", "original", "p309_next240_v1", None, "unknown"])
def test_resealed_frame_metadata_cannot_resume_a_different_policy(tmp_path, frozen_frame_repo, change):
    root = prepare_fixture(tmp_path)
    seal = trial.read(root / "trial-seal.json")
    seal.pop("seal_sha256")
    if change == "remove":
        seal.pop("source_frame_policy")
    else:
        seal["source_frame_policy"] = change
    save(root / "trial-seal.json", trial._seal(seal))
    with pytest.raises(ValueError, match="source_frame_policy|coverage mismatch"):
        trial.load_trial(root)


@pytest.mark.parametrize("relative", trial.P313_SOURCE_FRAME_FILES)
def test_new_module_and_method_document_are_sealed(tmp_path, frozen_frame_repo, relative):
    root = prepare_fixture(tmp_path)
    path = trial.REPO / relative
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Frozen implementation/protocol changed"):
        trial.load_trial(root)


def test_all_three_frames_keep_native_fixture_requests_identical_to_captured_baseline(tmp_path, frozen_frame_repo):
    roots = [prepare_fixture(tmp_path, frame, frame=frame) for frame in ("original", "p309_next240_v1", POLICY)]
    for root in roots:
        result = finish(root)
        assert result["experimental_worker_starts"] == 0
        assert result["real_evidence_development_mode"] is False
        assert result["semantic_verified"] is False and result["pilot_gate"]["passed"] is False
        assert trial.verify(root)["integrity_verified"] is True
        assert {p.name: trial.file_hash(p) for p in (root / "requests").glob("*.json")} == OLD_REQUEST_HASHES
        for name in OLD_REQUEST_HASHES:
            raw = (root / "requests" / name).read_bytes()
            assert raw == (roots[0] / "requests" / name).read_bytes()
            assert POLICY.encode() not in raw and b'source_frame_policy' not in raw
    assert trial.history(roots[0], "hypogen") == trial.history(roots[-1], "hypogen")


def test_cli_keeps_default_and_exposes_only_explicit_new_frame(tmp_path, frozen_frame_repo, monkeypatch, capsys):
    source = save(tmp_path / "synthetic-input.json", dataset())
    for i, frame in enumerate((None, POLICY)):
        root = tmp_path / f"cli-{i}"
        argv = ["fresh-generation-check", "prepare", "--out", str(root), "--dataset", str(source), "--fixture"]
        if frame:
            argv += ["--source-frame-policy", frame]
        monkeypatch.setattr("sys.argv", argv)
        trial.main()
        seal = json.loads(capsys.readouterr().out)
        assert seal.get("source_frame_policy", "original") == (frame or "original")
        assert trial.load_trial(root)[0] == seal
