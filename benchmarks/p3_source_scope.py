"""Opt-in E3 archival receipt and semantic-adjudication boundary (no model calls)."""
import hashlib
import json
from datetime import datetime
from urllib.parse import urlparse

DIRECT_PROMPT = (
    "Use only visible point-in-time evidence to assess each fixed hypothesis. "
    "Distinguish facts, expectations, and unknowns; cite visible evidence IDs. "
    "Choose the most useful available check or wait, or stop if no feasible action helps. "
    "Explain what the observation would distinguish and how it changes the conclusion. "
    "Missing disclosure is not contrary economic evidence. Never use later information."
)


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def instant(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt


def source_receipt(evidence, record, as_of):
    """Bind a retrieved E3 excerpt to provenance; never infer full-document bytes."""
    if evidence["synthetic"] or record["url"] != evidence["source"]:
        raise ValueError("not matching archival evidence")
    url = urlparse(record["url"])
    if url.scheme != "https" or not url.hostname:
        raise ValueError("HTTPS source required")
    available = instant(evidence["available_at"])
    published = instant(record["published_at_proxy"])
    obtained = instant(record["obtained_at"])
    if not published <= available <= instant(as_of) or obtained < published:
        raise ValueError("invalid publication/availability/retrieval ordering")
    if record["document_sha256"] is not None:
        raise ValueError("this excerpt-only adapter does not verify full documents")
    if record["excerpt_sha256"] != digest(evidence["quote"]):
        raise ValueError("excerpt mismatch")
    if not record["locator"].strip() or record["availability_basis"] != "publication_day_proxy":
        raise ValueError("explicit source locator and archival proxy required")
    keys = ("url", "locator", "excerpt_sha256", "published_at_proxy", "obtained_at",
            "availability_basis", "document_sha256")
    return {**{k: record[k] for k in keys}, "evidence_id": evidence["id"],
            "quote": evidence["quote"], "available_at": evidence["available_at"]}


def action_receipts(before, after, result, records):
    """Enrich E3 Replay.apply result using only the evidence delta, not hidden data."""
    old = {e["id"]: e for e in before["evidence"]}
    new = {e["id"]: e for e in after["evidence"]}
    ids = result["new_evidence_ids"]
    if (len(old) != len(before["evidence"]) or len(new) != len(after["evidence"])
            or instant(after["as_of"]) < instant(before["as_of"])
            or len(ids) != len(set(ids)) or not old.keys() <= new.keys()
            or any(new[k] != v for k, v in old.items())
            or set(ids) != new.keys() - old.keys()
            or bool(ids) != (result["status"] == "new_evidence")):
        raise ValueError("receipt differs from E3 visible evidence delta")
    return [source_receipt(new[k], records[k], after["as_of"]) for k in ids]


def public_view(view, planned_wait_at=None):
    """Remove hindsight availability labels from the E3 policy input.

    Wait dates must be derived from initial public evidence, not future receipts.
    The caller must verify that provenance and use the same date for both arms.
    """
    now, end = instant(view["as_of"]), instant(view["horizon_end"])
    options = []
    if not view["stopped"] and view["remaining_actions"]:
        options = [{"id": "check:" + a["id"], "question": a["question"]} for a in view["actions"]]
        if (view["remaining_actions"] >= 2 and planned_wait_at is not None
                and now < instant(planned_wait_at) <= end):
            options.append({"id": "wait", "planned_at": planned_wait_at})
    return {k: v for k, v in view.items() if k != "actions"} | {"action_options": options}


def validate_wait(before, after, result, planned_at):
    """Do not let E3's actual next release silently choose a hindsight wait date."""
    if (result["status"] != "advanced_cutoff" or result["new_evidence_ids"]
            or before["evidence"] != after["evidence"]
            or not instant(before["as_of"]) < instant(planned_at) == instant(after["as_of"])):
        raise ValueError("wait differs from the predeclared public date")


def review_packet(case_id, claim_id, claim, finding, visible_receipts):
    """Hash-bind an external semantic review to the exact claim and delivered reason."""
    ids = finding["evidence_ids"]
    if len(ids) != len(set(ids)) or not set(ids) <= visible_receipts.keys():
        raise ValueError("unknown or duplicate citation")
    return {"case_id": case_id, "claim_id": claim_id, "claim": claim,
            "finding": finding, "visible_receipts": [visible_receipts[k] for k in sorted(visible_receipts)]}


def adjudicated_resolution(mechanical, packets, judgments):
    """Separate mechanical correctness from semantic review; missing review stays NA.

    A supplied judgment is not proof of independence or of factual correctness.
    The caller must validate review provenance outside this function.
    """
    if not packets or set(mechanical["hypotheses"]) != set(packets):
        raise ValueError("mechanical and semantic denominators differ")
    if mechanical["correct_resolution_at_2"] != all(row["correct"] for row in mechanical["hypotheses"].values()):
        raise ValueError("inconsistent mechanical summary")
    if not set(judgments) <= set(packets):
        raise ValueError("unexpected judgment")
    rows = {}
    for key, packet in packets.items():
        if packet["claim_id"] != key or packet["finding"]["status"] != mechanical["hypotheses"][key]["status"]:
            raise ValueError("claim/status differs from mechanical score")
        j = judgments.get(key)
        if j is None:
            rows[key] = None
            continue
        if j["packet_sha256"] != digest(packet) or not j["reason"].strip():
            raise ValueError("unbound judgment or missing reason")
        flags = [j[k] for k in ("scope_match", "status_justified", "reason_faithful")]
        if not all(type(v) is bool for v in flags):
            raise ValueError("judgment fields must be boolean")
        rows[key] = bool(mechanical["hypotheses"][key]["correct"] and all(flags))
    return {"mechanical_resolution_at_2": mechanical["correct_resolution_at_2"],
            "reviewed_resolution_at_2": None if any(v is None for v in rows.values()) else all(rows.values()),
            "reviewed_claims": sum(v is not None for v in rows.values()),
            "assigned_claims": len(rows), "rows": rows,
            "independent_truth_verified": False}
