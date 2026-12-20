"""Local, budgeted document search for the existing full-filing verifier.

The catalog (including issuer, URL, dates and digest) is a trusted caller input.
Only the stored bytes may provide the text, never a proposed model quotation.
"""

import re
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from html import escape
from urllib.parse import urlsplit

from . import full_revision as verifier
from .outlook_context import verify_context
from .schema import MetricKey


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt


def parse(meta, raw):
    if sha256(raw).hexdigest() != meta["sha256"]:
        raise ValueError("digest mismatch")
    html = raw.decode("utf-8-sig")
    if meta.get("media_type", meta.get("content_type")) == "text/plain":
        html = (
            "<body>"
            + "".join(
                "<p>" + escape(s) + "</p>" for s in re.split(r"\r?\n\s*\r?\n", html)
            )
            + "</body>"
        )
    return dict(meta, blocks=verifier.parse_filing(html, document_id=meta["id"]))


def selections(blocks, key, label):
    """Rank local section matches, then try table header and adjacent prose paths."""

    def relevant(text):
        return verifier._period(text, key, label) or bool(
            label
            and re.search(rf"(?<!\w){re.escape(label)}(?!\w)", text, re.IGNORECASE)
        )

    hits = []
    for i, row in enumerate(blocks):
        if not re.search(
            r"\b(?:revenues?|net sales|sales)\b", row["text"], re.IGNORECASE
        ):
            continue
        neighborhood = blocks[max(0, i - 6) : i + 1]
        context = next((b for b in reversed(neighborhood) if relevant(b["text"])), None)
        if context is None:
            continue
        score = 2 * int(relevant(row["text"])) + int(
            bool(
                re.search(
                    r"guidance|outlook|prelimin|expect|forecast|anticipate",
                    row["text"],
                    re.IGNORECASE,
                )
            )
        )
        base = {"amount_ref": row["id"], "context_ref": context["id"]}
        if row["kind"] == "text":
            if not re.search(r"\d", row["text"]):
                continue
            hits.append((score, i, dict(base, header_ref=None, column=None)))
        else:
            for h in reversed(neighborhood[:-1]):
                if not (
                    (h["kind"] == "row" and h["table"] == row["table"])
                    or h["id"] in row.get("table_title_refs", [])
                ):
                    continue
                for j, cell in enumerate(row["cells"][1:]):
                    if re.search(r"\d", cell):
                        hits.append(
                            (
                                score + 2 * int(relevant(h["text"])),
                                i,
                                dict(base, header_ref=h["id"], column=j),
                            )
                        )
    return [r[2] for r in sorted(hits, key=lambda r: (-r[0], r[1]))]


def search(case, fetch, *, reads=3, checks=64, expand=True):
    """Return a cited interval only after all in-scope candidates are checked."""
    if type(reads) is not int or type(checks) is not int or min(reads, checks) < 0:
        raise ValueError("non-negative integer budgets required")
    cutoff = timestamp(case["as_of"])
    event = timestamp(case["event_at"])
    if event > cutoff or timestamp(case["baseline"]["available_at"]) > event:
        raise ValueError("invalid forecast clock")
    key = MetricKey.model_validate({"duration": "quarter", **case["target"]})
    label = case["fiscal_label"]
    trace = []
    used = {"reads": 0, "checks": 0}
    candidates = {}
    incomplete = False
    seen = set()

    def outcome(status, proof=None):
        return {"status": status, "usage": used, "trace": trace, "proof": proof}

    for m in sorted(case["documents"], key=lambda d: d["published_at"], reverse=True):
        link = urlsplit(m["source_url"])
        if (
            m["ticker"] != case["ticker"]
            or link.scheme != "https"
            or not link.hostname
            or link.username is not None
            or link.password is not None
            or not event
            <= timestamp(m["published_at"])
            <= timestamp(m["obtained_at"])
            <= cutoff
        ):
            trace.append({"id": m["id"], "result": "ineligible"})
            continue
        if m["sha256"] in seen:
            continue
        if used["reads"] >= reads:
            return outcome("incomplete")
        used["reads"] += 1
        rec = {"id": m["id"], "source": m["source_url"], "sha256": m["sha256"]}
        trace.append(rec)
        try:
            document = parse(m, fetch(m))
        except (OSError, ValueError) as exc:
            rec["result"] = type(exc).__name__
            incomplete = True
            continue
        if not document["blocks"]:
            rec["result"] = "empty"
            incomplete = True
            continue
        seen.add(m["sha256"])
        proposals = selections(document["blocks"], key, label)
        rec.update(result="searched", candidates=len(proposals), matched=0)
        for selection in proposals:
            if used["checks"] >= checks:
                return outcome("incomplete")
            used["checks"] += 1
            audit = verifier.check_filing_revision(
                key=key,
                incumbent=case["baseline"],
                event_at=event,
                as_of=cutoff,
                documents=[document],
                selection=selection,
                fiscal_label=label,
            )
            if expand and audit["status"] == "blocked":
                audit = (
                    verify_context(document, selection, key, label, case["baseline"])
                    or audit
                )
            if audit["status"] in ("eligible", "noop"):
                rec["matched"] += 1
                pair = tuple(Decimal(audit[k]) for k in ("new_low", "new_high"))
                candidates[pair] = dict(
                    audit, source_sha256=m["sha256"], selection=selection
                )
    if len(candidates) > 1:
        return outcome("conflict")
    if incomplete:
        return outcome("incomplete")
    if not candidates:
        return outcome("abstain")
    return outcome("verified", next(iter(candidates.values())))
