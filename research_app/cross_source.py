"""Bounded external retrieval and conservative tests of a shared mechanism.

An issuer's account of attribution, industry co-movement and a bilateral
transaction are different claims. Only an independently matched observation
can test the last of these. This module never identifies causal effects.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from math import isfinite

from .mechanism_research import CAUTION, FUTURE, has
from .research_archive import Reader, same, tokens
from .research_loop import signals


def _date(s):
    d = date.fromisoformat(s)
    if d.isoformat() != s:
        raise ValueError("noncanonical date")
    return d


def _valid(c, r, cutoff):
    """Use original SEC 10-Q provenance, not the publisher's display name."""
    cik = c["cik"]
    a = r["accession"]
    if not re.fullmatch(r"\d{10}", cik) or not re.fullmatch(r"\d{10}-\d{2}-\d{6}", a):
        raise ValueError("malformed id")
    prefix = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{a.replace('-', '')}/"
    stamp = datetime.fromisoformat(c["accepted"])
    if (
        r["issuer"] != cik
        or r["kind"] != "report"
        or not stamp.tzinfo
        or stamp.astimezone(UTC).date() > _date(cutoff)
        or not _date(c["end"]) < _date(r["filed"]) <= _date(cutoff)
        or not re.fullmatch(re.escape(prefix) + r"[A-Za-z0-9_.-]+\.html?", r["url"])
        or sha256(r["quote"].encode()).hexdigest() != r["id"]
        or not re.fullmatch("[a-f0-9]{64}", r["sha256"])
    ):
        raise ValueError("invalid, late or mismatched source")


def industry(c, p):
    if c["cik"] == p["cik"]:
        return 0
    if not all(
        re.fullmatch("[0-9]{4}", z["sic"]) and z["sic"] != "0000" for z in (c, p)
    ):
        return 0
    if abs((_date(c["end"]) - _date(p["end"])).days) > 15:
        return 0
    return next((k for k in (4, 3, 2) if c["sic"][:k] == p["sic"][:k]), 0)


def _unique(focal, external):
    if focal["issuer"] == external["issuer"] or any(
        focal[k] == external[k] for k in ("id", "accession", "sha256")
    ):
        return False
    normalized = lambda s: tokens(re.sub(r"\d+", "", s))
    return not same(normalized(focal["quote"]), normalized(external["quote"]))


def outside(c, pool, seen, query, cutoff):
    """Best available SIC tier first. Never select on agreement of signs."""
    if not seen:
        raise ValueError("need a focal excerpt")
    for a in seen:
        _valid(c, a, cutoff)
    peers = {}
    tiers = {}
    for p in pool:
        level = industry(c, p)
        if not level:
            continue
        if p["cik"] in peers:
            raise ValueError("duplicate publisher")
        peers[p["cik"]] = p
        for r in p["passages"]:
            _valid(p, r, cutoff)
            if all(_unique(a, r) for a in seen):
                tiers.setdefault(level, []).append(r)
    if not tiers:
        return None
    level = max(tiers)
    r = Reader(tiers[level]).ask(query)
    p = peers[r["issuer"]]
    return {
        "level": level,
        "record": r,
        "end": p["end"],
        "sic": p["sic"],
        "issuer": p["cik"],
    }


def _signed(r):
    q = r["quote"]
    if (
        has(CAUTION, q)
        or has(FUTURE, q)
        or has(
            r"\b(?:no|not|flat|without|unchanged|six months|nine months|full year|pro forma|subsequent|expects?|outlook|interest rates?|tax rate)\b",
            q,
        )
    ):
        return {}
    return {
        k: v
        for k, v in signals(q).items()
        if v and k in ("price", "units", "demand", "cost", "expense")
    }


def compare_context(seen, external):
    """Agreement is descriptive, even for a 4-digit industry match."""
    if not external:
        return {"status": "no_peer", "axes": {}}
    r = external["record"]
    if not all(_unique(x, r) for x in seen):
        return {"status": "dependent", "axes": {}}
    if external["level"] < 3 or not r["matched"]:
        return {"status": "insufficient_scope", "axes": {}}
    left = {}
    for a in seen:
        for k, v in _signed(a).items():
            left.setdefault(k, set()).add(v)
    axes = {
        k: (
            "mixed" if len(left[k]) > 1 else "parallel" if v in left[k] else "divergent"
        )
        for k, v in _signed(r).items()
        if k in left
    }
    labels = set(axes.values())
    return {
        "status": (
            "unmatched"
            if not labels
            else next(iter(labels))
            if len(labels) == 1
            else "mixed"
        ),
        "axes": axes,
    }


@dataclass(frozen=True)
class Measure:
    """Reviewed series identity and signed change interval in a documented unit."""

    group: str
    subject: str
    product: str
    metric: str
    region: str
    start: str
    end: str
    unit: str
    low: float
    high: float

    def __post_init__(self):
        if (
            not all(
                isinstance(a, str) and a.strip()
                for a in (
                    self.group,
                    self.subject,
                    self.product,
                    self.metric,
                    self.region,
                    self.unit,
                )
            )
            or _date(self.start) > _date(self.end)
            or not all(isfinite(x) for x in (self.low, self.high))
            or self.low > self.high
        ):
            raise ValueError("invalid series")

    @property
    def key(self):
        return (
            self.subject,
            self.product,
            self.metric,
            self.region,
            self.start,
            self.end,
            self.unit,
        )

    @property
    def sign(self):
        return int(self.low > 0) - int(self.high < 0)


def triangulate(issuer, record, claim, witnesses, cutoff):
    """Inputs from a source review, not machine-inferred issuer links.

    Each witness is (metadata, excerpt, Measure, role, explicit relationship).
    'group' identifies ultimate origin (including syndicated material).
    A direct relationship must be attested separately from directional alignment.
    """
    _valid(issuer, record, cutoff)
    if _date(claim.end) > _date(issuer["end"]):
        raise ValueError("claim outside period")
    groups = {}
    log = []
    checked = [record]
    for meta, r, m, role, linked in witnesses:
        _valid(meta, r, cutoff)
        if (
            role not in {"supplier", "customer", "competitor", "publisher"}
            or type(linked) is not bool
        ):
            raise ValueError("unknown role or link")
        if m.group == claim.group or not all(_unique(a, r) for a in checked):
            state = "dependent"
        elif role in {"supplier", "customer"} and not linked:
            state = "unverified_link"
        elif claim.key != m.key or _date(m.end) > _date(meta["end"]):
            state = "scope_mismatch"
        elif not m.sign or not claim.sign:
            state = "ambiguous"
        else:
            state = "aligned" if m.sign == claim.sign else "opposed"
            groups.setdefault(m.group, set()).add(state)
            checked.append(r)
        log.append(
            {"issuer": meta["cik"], "role": role, "source": r["id"], "decision": state}
        )
    votes = set().union(*groups.values())
    status = (
        "defer" if not votes else "conflicting" if len(votes) > 1 else next(iter(votes))
    )
    return {
        "status": status,
        "origins": len(groups),
        "audit": log,
        "causal_identification": False,
    }


def scope_review(local, external):
    """Exploratory triage after the frozen screen. A text match never verifies a link."""
    match = compare_context(local, external)
    if not match["axes"]:
        return {"decision": "defer", "reason": match["status"]}
    if external["level"] != 4:
        return {"decision": "defer", "reason": "industry too broad"}
    relevant = [a for a in local if set(_signed(a)) & set(match["axes"])]
    quotes = [a["quote"] for a in relevant] + [external["record"]["quote"]]
    exclusions = [
        (
            r"\b(focus is|opportunit\w+|plan to|aim to|targeting)\b",
            "intent rather than an observation",
        ),
        (r"volume\s*[/&]\s*mix|volume and mix", "bundled metric"),
        (r"\b(?:lower|higher)\b.{0,48}\bthan\b", "between-product comparison"),
        (r"\b(segment|division|end market)\b", "segment boundary"),
    ]
    for pattern, reason in exclusions:
        if any(has(pattern, q) for q in quotes):
            return {"decision": "defer", "reason": reason}
    if "expense" in match["axes"]:
        return {"decision": "defer", "reason": "expense category not reconciled"}
    return {"decision": "context_only", "reason": "product and market not verified"}


def shipment_check(
    supplier,
    sale,
    customer,
    dispatch,
    cutoff,
    *,
    relationship,
    items,
    invoice_unit,
    dispatch_unit,
    lag_days=None,
    ratio=None,
):
    """Separate a documented exposure from a test of the pass-through channel.

    items identifies the same product, geography and perimeter on both sides.
    Only compare changes under an explicit constant conversion and known lag.
    """
    _valid(supplier, sale, cutoff)
    _valid(customer, dispatch, cutoff)
    if not _unique(sale, dispatch):
        return {"decision": "defer", "reason": "dependent"}
    if not relationship or relationship not in sale["quote"]:
        return {"decision": "defer", "reason": "undocumented link"}
    if not items or not invoice_unit or invoice_unit != dispatch_unit:
        return {
            "decision": "defer",
            "reason": "different measures or product boundaries",
        }
    if (
        type(lag_days) != int
        or (_date(customer["end"]) - _date(supplier["end"])).days != lag_days
    ):
        return {"decision": "defer", "reason": "unknown or mismatched lag"}
    if ratio is None or not isfinite(ratio) or ratio <= 0:
        return {"decision": "defer", "reason": "unknown conversion"}
    return {
        "decision": "comparable",
        "reason": "conditional on scope, lag and conversion",
        "ratio": ratio,
    }


def review(bundle):
    """Check reviewed, normalized measurements against their source references.

    Link evidence must be quoted in a cited document of one of the parties.
    This verifies traceability. Human review of scope and normalization remains necessary.
    """
    primary = bundle["claim"]
    issuer, record = primary["firm"], primary["record"]
    evidence = []
    for x in bundle["witnesses"]:
        meta, doc = x["firm"], x["record"]
        link = x.get("relationship")
        checked = False
        if link:
            side = {issuer["cik"]: issuer, meta["cik"]: meta}.get(
                link["source"]["issuer"]
            )
            if not side:
                raise ValueError("link must come from one of the parties")
            _valid(side, link["source"], bundle["cutoff"])
            name = link["counterparty"]
            target = issuer if side is meta else meta
            checked = (
                isinstance(name, str)
                and len(name.strip()) >= 3
                and name.casefold() in target["company"].casefold()
                and name.casefold() in link["source"]["quote"].casefold()
                and has(
                    r"\b(customers?|suppliers?|sales to|shipments to|purchases from)\b",
                    link["source"]["quote"],
                )
            )
        evidence.append((meta, doc, Measure(**x["measure"]), x["role"], checked))
    return triangulate(
        issuer, record, Measure(**primary["measure"]), evidence, bundle["cutoff"]
    )
