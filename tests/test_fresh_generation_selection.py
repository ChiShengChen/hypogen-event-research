"""Fabricated software fixtures only; no SEC retrieval or Astra output occurs."""

from copy import deepcopy
from hashlib import sha256
import json

import pytest

from benchmarks import fresh_generation_selection as selection


def inputs():
    rows = []
    for i in range(245):
        cik = 1000000 + i
        path = f"edgar/data/{cik}/{cik:010d}-25-{i:06d}.txt"
        rows.append(f"{cik}|Fictional Fixture {i}|8-K|2025-01-02|{path}")
    text = "Description: fabricated master-index fixture\nCIK|Company Name|Form Type|Date Filed|Filename\n-----\n"
    text += "123|Not an 8-K|10-K|2025-01-01|edgar/data/123/skip.txt\n"
    text += "\n".join(reversed(rows)) + "\n"
    # Independently constructed expected prefix: all same date, ascending CIK URL.
    records, cases, notes = [], [], {}
    for i in range(240):
        cik = 1000000 + i
        ident = f"edgar/data/{cik}/{cik:010d}-25-{i:06d}.txt"
        url = "https://www.sec.gov/Archives/" + ident
        case_id = f"F-{i + 1:02}" if i < 6 else None
        stratum = ("availability", "transmission", "mechanism")[i // 2] if i < 6 else None
        records.append({"record_id": ident, "source_url": url, "published_date": "2025-01-02",
                        "issuer_key": str(cik).zfill(10), "event_family_key": f"fixture-event-{i}",
                        "stratum": stratum, "eligible": i < 6, "reason": "Synthetic software-test classification.",
                        "case_id": case_id})
        if case_id:
            cases.append({"id": case_id, "initial_evidence_ids": ["e0"], "evidence": [{"id": "e0", "source": url}]})
            notes[case_id] = {"selection_record_id": ident, "issuer_key": str(cik).zfill(10),
                              "event_family_key": f"fixture-event-{i}"}
    exposure = json.dumps({"version": 1, "issuer_keys": ["9999999999"], "event_family_keys": ["past-fixture"]})
    manifest = {"version": 1, "frame_id": selection.FRAME_ID, "source_frame_sha256": "a" * 64,
                "case_ids": [c["id"] for c in cases], "output_blind": True, "records": records,
                "index_snapshot": {"url": selection.INDEX_URL, "retrieved_at": "2026-12-03T00:00:00Z",
                                   "sha256": sha256(text.encode()).hexdigest()},
                "eligibility_exclusion_manifest_sha256": sha256(exposure.encode()).hexdigest()}
    return manifest, text, exposure, {"cases": cases, "case_notes": notes}


def validate(values):
    return selection.validate_selection(*values, "a" * 64)


def test_complete_prefix_and_three_strata_are_reproducible():
    values = inputs()
    original = deepcopy(values)
    assert validate(values) == values[0]
    assert values == original
    parsed = selection.index_prefix(values[1])
    assert len(parsed) == 240
    assert parsed[0]["issuer_key"] == "0001000000"
    assert parsed[-1]["issuer_key"] == "0001000239"
    assert all(row["issuer_key"] != "0000000123" for row in parsed)


@pytest.mark.parametrize("field,value", [
    ("frame_id", "another-frame"), ("source_frame_sha256", "b" * 64),
    ("output_blind", False), ("output_blind", 1),
    ("eligibility_exclusion_manifest_sha256", "b" * 64), ("version", True),
])
def test_identity_and_blinding_fields_fail_closed(field, value):
    values = inputs(); values[0][field] = value
    with pytest.raises(ValueError): validate(values)


@pytest.mark.parametrize("field,value", [("url", "https://example.invalid/index"),
    ("sha256", "b" * 64), ("retrieved_at", "2025-01-01T00:00:00Z")])
def test_index_receipt_is_bound(field, value):
    values = inputs(); values[0]["index_snapshot"][field] = value
    with pytest.raises(ValueError): validate(values)


def test_index_cannot_silently_drop_or_change_prefix():
    manifest, text, exposure, data = inputs()
    bad = text.replace("|2025-01-02|", "|2025-04-02|", 1)
    with pytest.raises(ValueError, match="quarter"): selection.index_prefix(bad)
    lines = text.splitlines()
    with pytest.raises(ValueError, match="first-240"): selection.index_prefix("\n".join(lines[:20]))
    with pytest.raises(ValueError, match="Duplicate"): selection.index_prefix(text + lines[-1] + "\n")
    with pytest.raises(ValueError, match="Malformed"): selection.index_prefix(text + "malformed\n")


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "wrong_metadata", "out_of_prefix", "unsorted"])
def test_all_screened_records_are_accounted(mutation):
    values = inputs(); records = values[0]["records"]
    if mutation == "missing": records.pop()
    elif mutation == "duplicate": records[-1] = deepcopy(records[-2])
    elif mutation == "wrong_metadata": records[0]["issuer_key"] = "9999999999"
    elif mutation == "out_of_prefix": records[0]["record_id"] = "edgar/data/outside.txt"
    else: records.reverse()
    with pytest.raises(ValueError): validate(values)


@pytest.mark.parametrize("mutation", ["null_eligible", "nonboolean", "no_reason", "unselected_id", "skip_first", "insufficient_stratum"])
def test_quota_and_eligibility_cannot_select_a_later_favorable_case(mutation):
    values = inputs(); records = values[0]["records"]
    if mutation == "null_eligible": records[-1]["eligible"] = True
    elif mutation == "nonboolean": records[0]["eligible"] = 1
    elif mutation == "no_reason": records[-1]["reason"] = ""
    elif mutation == "unselected_id": records[-1]["case_id"] = "F-07"
    elif mutation == "skip_first": records[0]["case_id"] = None
    else:
        records[0]["eligible"] = False
        records[0]["case_id"] = None
    with pytest.raises(ValueError): validate(values)


@pytest.mark.parametrize("key", ["issuer_keys", "event_family_keys"])
def test_known_exposure_cannot_be_eligible(key):
    values = list(inputs()); exposure = json.loads(values[2])
    exposure[key].append(values[0]["records"][0]["issuer_key" if key == "issuer_keys" else "event_family_key"])
    values[2] = json.dumps(exposure)
    values[0]["eligibility_exclusion_manifest_sha256"] = sha256(values[2].encode()).hexdigest()
    with pytest.raises(ValueError, match="Previously exposed"): validate(values)


def test_exposure_snapshot_bytes_are_bound():
    values = list(inputs()); values[2] += "\n"
    with pytest.raises(ValueError, match="snapshot hash"): validate(values)


@pytest.mark.parametrize("field", ["selection_record_id", "issuer_key", "event_family_key"])
def test_case_binding_is_not_just_an_unchecked_label(field):
    values = inputs(); values[3]["case_notes"]["F-01"][field] = "different"
    with pytest.raises(ValueError, match="bound"): validate(values)


def test_selected_filing_must_be_initial_evidence_not_only_a_note_or_later_source():
    values = inputs(); case = values[3]["cases"][0]
    case["evidence"].append({"id": "e1", "source": case["evidence"][0]["source"]})
    case["evidence"][0]["source"] = "https://www.sec.gov/Archives/another-filing.txt"
    with pytest.raises(ValueError, match="initial evidence"): validate(values)


def test_dataset_order_cannot_change_allocation():
    values = inputs(); values[3]["cases"].reverse()
    with pytest.raises(ValueError, match="ordered cases"): validate(values)


def test_same_event_cluster_cannot_supply_two_selected_cases():
    values = inputs(); values[0]["records"][1]["event_family_key"] = values[0]["records"][0]["event_family_key"]
    with pytest.raises(ValueError, match="distinct issuers and event clusters"): validate(values)
