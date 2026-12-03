"""Opt-in P3-13 selection: the original SEC index ordinals 481 through 720.

This v3 contract preserves both earlier frame implementations unchanged.
Its cutoff is the anchor filing date at 23:59:59 UTC; its horizon is exactly
90 days later. The public method hash binds these prospective rules. The
external preflight seal, not this parser, binds private protocol/metadata files. Public entry points pin the archived index bytes. Private pure helpers
allow fabricated unit fixtures without a production bypass flag. Mechanical
validation does not establish source semantics or exposure completeness.
No network or model call is made.
"""

from datetime import date, datetime, time, timedelta, timezone
from hashlib import sha256

from benchmarks.verified_check_core import _object, _time


FRAME_ID = "p313-sec-q1-481-720-v1"
INDEX_URL = "https://www.sec.gov/Archives/edgar/full-index/2025/QTR1/master.idx"
INDEX_SHA256 = "0a35b8959382710f3c894bdcc10bc4707cd6f466f04c851c7f93aa8de0b0850f"
FIRST_ORDINAL = 481
LAST_ORDINAL = 720
ROW_COUNT = LAST_ORDINAL - FIRST_ORDINAL + 1
STRATA = ("availability", "transmission", "mechanism")


def _index_window(index_text):
    """Pure parser; public entry points separately enforce archived byte identity."""
    if type(index_text) is not str:
        raise ValueError("Index snapshot must be UTF-8 text")
    rows, started, seen = [], False, set()
    for line in index_text.splitlines():
        if not started:
            if line.startswith("-----"):
                started = True
            continue
        if not line.strip():
            continue
        parts = line.split("|")
        if len(parts) != 5:
            raise ValueError("Malformed master-index row")
        cik, company, form, filed, filename = (value.strip() for value in parts)
        if form != "8-K":
            continue
        if not cik.isdigit() or not 1 <= len(cik) <= 10 or not company:
            raise ValueError("Invalid CIK or issuer in master index")
        filed_date = date.fromisoformat(filed)
        if not date(2025, 1, 1) <= filed_date <= date(2025, 3, 31):
            raise ValueError("8-K index row is outside the frozen quarter")
        if not filename.startswith("edgar/data/") or not filename.endswith(".txt") or ".." in filename:
            raise ValueError("Unexpected master-index filing path")
        if filename in seen:
            raise ValueError("Duplicate index filing")
        seen.add(filename)
        rows.append({"record_id": filename, "source_url": "https://www.sec.gov/Archives/" + filename,
                     "published_date": filed_date.isoformat(), "issuer_key": cik.zfill(10)})
    if not started or len(rows) < LAST_ORDINAL:
        raise ValueError("The complete 481-720 8-K window is unavailable")
    return sorted(rows, key=lambda row: (row["published_date"], row["source_url"], row["record_id"]))[FIRST_ORDINAL - 1:LAST_ORDINAL]


def _validate_ledger(selection, index_text, exclusion_text, data, source_frame_sha256):
    """Validate a private, output-blind ledger and its exact index/exposure inputs."""
    if type(exclusion_text) is not str:
        raise ValueError("Prior-exposure snapshot must be UTF-8 text")
    value, exclusion = _object(selection), _object(exclusion_text)
    fields = {"version", "frame_id", "source_frame_sha256", "case_ids", "output_blind", "records",
              "index_snapshot", "eligibility_exclusion_manifest_sha256"}
    if set(value) != fields or type(value["version"]) is not int or value["version"] != 3:
        raise ValueError("Selection manifest fields/version mismatch")
    if value["frame_id"] != FRAME_ID or value["source_frame_sha256"] != source_frame_sha256:
        raise ValueError("Selection frame does not match the frozen policy")
    if value["output_blind"] is not True:
        raise ValueError("Selection requires an explicit output-blind declaration")
    snapshot = value["index_snapshot"]
    if type(snapshot) is not dict or set(snapshot) != {"url", "retrieved_at", "sha256"}:
        raise ValueError("Index snapshot receipt fields mismatch")
    if snapshot["url"] != INDEX_URL or snapshot["sha256"] != sha256(index_text.encode("utf-8")).hexdigest():
        raise ValueError("Index snapshot identity/hash mismatch")
    if _time(snapshot["retrieved_at"]).date() < date(2025, 3, 31):
        raise ValueError("Quarter index retrieval date precedes the completed frame")
    if value["eligibility_exclusion_manifest_sha256"] != sha256(exclusion_text.encode("utf-8")).hexdigest():
        raise ValueError("Prior-exposure snapshot hash mismatch")
    if set(exclusion) != {"version", "issuer_keys", "event_family_keys"} or type(exclusion["version"]) is not int or exclusion["version"] != 1:
        raise ValueError("Prior-exposure manifest fields/version mismatch")
    for key in ("issuer_keys", "event_family_keys"):
        if (type(exclusion[key]) is not list or any(type(item) is not str or not item.strip() for item in exclusion[key])
                or len(exclusion[key]) != len(set(exclusion[key]))):
            raise ValueError("Prior-exposure lists must contain unique nonempty keys")
    if any(len(key) != 10 or not key.isdigit() for key in exclusion["issuer_keys"]):
        raise ValueError("Prior issuer keys must be normalized ten-digit CIKs")
    prefix = {row["record_id"]: row for row in _index_window(index_text)}
    records = value["records"]
    if type(records) is not list or len(records) != ROW_COUNT:
        raise ValueError("Selection ledger must account for the entire fixed 481-720 window")
    record_fields = {"record_id", "stratum", "source_url", "published_date", "issuer_key",
                     "event_family_key", "eligible", "reason", "case_id"}
    seen, selected, eligible_issuers, eligible_events, quotas = set(), [], set(), set(), {s: 0 for s in STRATA}
    for row in records:
        if type(row) is not dict or set(row) != record_fields:
            raise ValueError("Selection record fields mismatch")
        ident = row["record_id"]
        if ident not in prefix or ident in seen:
            raise ValueError("Selection record is outside the index window or duplicated")
        seen.add(ident)
        if any(row[key] != expected for key, expected in prefix[ident].items()):
            raise ValueError("Selection filing metadata differs from the index")
        if row["stratum"] not in (*STRATA, None) or type(row["eligible"]) is not bool:
            raise ValueError("Invalid selection stratum or eligibility type")
        if any(type(row[key]) is not str or not row[key].strip() for key in ("event_family_key", "reason")):
            raise ValueError("Each screened record requires a cluster key and reason")
        if row["stratum"] is None and (row["eligible"] or row["case_id"] is not None):
            raise ValueError("Unclassified records cannot be eligible or selected")
        excluded = row["issuer_key"] in exclusion["issuer_keys"] or row["event_family_key"] in exclusion["event_family_keys"]
        if excluded and row["eligible"]:
            raise ValueError("Previously exposed issuer/event cannot be eligible")
        if row["eligible"]:
            # Deduplicate all qualifying representatives before applying each
            # stratum's quota, including eligible rows beyond its two slots.
            if row["issuer_key"] in eligible_issuers or row["event_family_key"] in eligible_events:
                raise ValueError("Eligible representatives must use distinct issuers and event clusters")
            eligible_issuers.add(row["issuer_key"])
            eligible_events.add(row["event_family_key"])
        choose = row["eligible"] and quotas[row["stratum"]] < 2
        if choose:
            if type(row["case_id"]) is not str or not row["case_id"].strip():
                raise ValueError("Each first eligible filing requires a selected case ID")
            selected.append(row["case_id"])
            quotas[row["stratum"]] += 1
        elif row["case_id"] is not None:
            raise ValueError("A nonselected ledger row cannot carry a case ID")
    order = {stratum: index for index, stratum in enumerate((*STRATA, None))}
    expected_order = sorted(records, key=lambda row: (order[row["stratum"]], row["published_date"], row["source_url"], row["record_id"]))
    if records != expected_order:
        raise ValueError("Selection ledger is not in the prespecified order")
    case_ids = [case["id"] for case in data["cases"]]
    if any(count != 2 for count in quotas.values()) or len(set(selected)) != 6:
        raise ValueError("All three strata require two eligible, distinct cases")
    if selected != value["case_ids"] or selected != case_ids:
        raise ValueError("Dataset allocation differs from the selected ordered cases")
    by_case = {row["case_id"]: row for row in records if row["case_id"] is not None}
    cases = {case["id"]: case for case in data["cases"]}
    for case_id in selected:
        note, record, case = data["case_notes"][case_id], by_case[case_id], cases[case_id]
        if (note.get("selection_record_id") != record["record_id"]
                or note.get("issuer_key") != record["issuer_key"]
                or note.get("event_family_key") != record["event_family_key"]):
            raise ValueError("Dataset case is not bound to its screened source record")
        cutoff, horizon = _time(case["cutoff"]), _time(case["horizon_end"])
        if cutoff.utcoffset() != timedelta(0) or horizon.utcoffset() != timedelta(0):
            raise ValueError("P3-13 cutoff and horizon must use UTC")
        expected_cutoff = datetime.combine(date.fromisoformat(record["published_date"]),
                                           time(23, 59, 59), tzinfo=timezone.utc)
        if cutoff != expected_cutoff:
            raise ValueError("P3-13 cutoff must equal the anchor filing date at 23:59:59 UTC")
        if horizon != expected_cutoff + timedelta(days=90):
            raise ValueError("P3-13 horizon must equal cutoff plus exactly 90 days")
        initial_sources = {item["source"] for item in case["evidence"] if item["id"] in case["initial_evidence_ids"]}
        if record["source_url"] not in initial_sources:
            raise ValueError("Selected filing must be part of the case's initial evidence")
    return value


def _require_index_snapshot(index_text):
    if type(index_text) is not str:
        raise ValueError("Index snapshot must be UTF-8 text")
    if sha256(index_text.encode("utf-8")).hexdigest() != INDEX_SHA256:
        raise ValueError("P3-13 requires the original pinned index snapshot SHA-256")


def index_window(index_text):
    """Return the fixed metadata window only for the preserved original bytes."""
    _require_index_snapshot(index_text)
    return _index_window(index_text)


def validate_selection(selection, index_text, exclusion_text, data, source_frame_sha256):
    """Validate contract v3 against the original index and full selected ledger."""
    _require_index_snapshot(index_text)
    return _validate_ledger(selection, index_text, exclusion_text, data, source_frame_sha256)
