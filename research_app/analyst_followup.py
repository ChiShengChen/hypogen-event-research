"""Evidence 1.2. Budgeted research sidecar. HTTP endpoints search local documents only."""

from collections import defaultdict
from datetime import datetime
from typing import Annotated, Protocol
from zoneinfo import ZoneInfo

from fastapi import HTTPException, Response
from pydantic import Field, model_validator

from . import analyst_core as core
from . import analyst_v3 as model
from .analyst_evidence import LABELS, Source, audit, eligible, norm
from .schema import Schema

PATH = core.PATH + "/evidence"
TZ = ZoneInfo("Asia/Taipei")
Units = Annotated[int, Field(strict=True, ge=0, le=1000000)]


class Policy(Schema):
    max_queries: int = Field(default=0, strict=True, ge=0, le=5)
    max_documents: int = Field(default=6, strict=True, ge=0, le=20)
    max_units: Units = 10
    per_query: Units = 1
    per_document: Units = 1
    eps_cost_per_unit: float = Field(default=0, strict=True, ge=0, le=1000)
    min_eps_swing: float = Field(default=0, strict=True, ge=0, le=1000)


class Review(Schema):
    request: core.AnalystRequest
    documents: list[Source] = Field(default_factory=list, max_length=20)
    archive: list[Source] = Field(default_factory=list, max_length=60)
    policy: Policy = Field(default_factory=Policy)

    @model_validator(mode="after")
    def bounded(self):
        if sum(len(s.text) for s in self.documents + self.archive) > 450000:
            raise ValueError("請縮小查核文件範圍")
        return self


class Finder(Protocol):
    """An operator-configured live provider. Search returns URLs, never facts."""

    def search(self, query: str, limit: int) -> list[str]: ...
    def read(self, url: str) -> Source: ...


def gaps(report, packet, tried, policy):
    # Decision impact, not estimated improvement in accuracy. A 1 percentage
    # point gross-margin shock vs. a repeat of the last net adjustment.
    if report["decision"] == "blocked" or not report["shares_m"]:
        return []
    current = report["v3"]
    last = packet.quarters[-1]
    impact = {
        "gross_pct": current["revenue_m"] / 100 / report["shares_m"],
        "below_delta_m": abs(last.net_m - last.operating_m) / report["shares_m"],
    }
    choices = []
    for item in core.driver_questions(report):
        key = item["field"]
        if key in tried or key not in LABELS:
            continue
        minimum_cost = (
            policy.per_query + policy.per_document
        ) * policy.eps_cost_per_unit
        choices.append(
            dict(
                item,
                swing=impact.get(key, 0.0),
                minimum_cost=minimum_cost,
                query=f"{packet.code} {packet.sales.brief.target} {LABELS[key]} 公告 公司指引",
            )
        )
    return sorted(choices, key=lambda x: -x["swing"])


def select(rows):
    """Combine already reviewed rows. Never let a duplicate count as a vote."""
    matches = [r for r in rows if r["status"] == "matched"]
    if len({r["value"] for r in matches}) > 1 or any(
        r["reason"]
        in {
            "conflicting_rows",
            "negative_or_correction",
            "changed_snapshot",
            "value_mismatch",
        }
        for r in rows
    ):
        for r in matches:
            r.update(status="review", reason="conflict")
        return None
    if not matches:
        return None
    best = min(matches, key=lambda r: (r["obtained"], r["source"], r["sha256"]))
    for r in matches:
        if r is not best:
            r.update(status="duplicate", reason="same_value")
    return best


def approved(request, chosen):
    known = {(e.field, e.source) for e in request.evidence}
    data = {**request.model_dump(), "evidence": [], "catalog": []}
    for row in chosen:
        data[
            "evidence"
            if (row["field"], row["source"]) in known
            and row.get("origin") == "submitted"
            else "catalog"
        ].append(row["receipt"])
    return core.AnalystRequest.model_validate(data)


def accept(request, chosen, rows):
    best = select(rows)
    if not best:
        return
    try:
        candidate = approved(request, [*chosen, best])
        model.forecast(candidate.operating(include_catalog=True))
        core.operating_plan(candidate)
    except (ValueError, ArithmeticError):
        best.update(status="review", reason="inconsistent")
    else:
        chosen.append(best)


def lookup(review, field, query, finder, usage):
    p = review.policy
    room = p.max_documents - usage["documents"]
    funds = p.max_units - usage["units"] - p.per_query
    if p.per_document:
        room = min(room, funds // p.per_document)
    if room <= 0 or funds < 0:
        return [], "cost_limit" if funds < p.per_document else "document_limit"
    usage["queries"] += 1
    usage["units"] += p.per_query
    cutoff = review.request.packet.as_of
    docs = []
    try:
        if finder is not None:
            hits = list(dict.fromkeys(finder.search(query, room + 1)))
        else:
            # Search the local index without making post-cutoff content visible.
            terms = {"below_delta_m": "稅後", "price_ratio": "單價"}.get(
                field, LABELS[field]
            )
            hits = []
            seen = set()
            for d in review.archive:
                if eligible(d, cutoff) is not None or terms not in norm(d.text):
                    continue
                key = (d.source, d.digest, d.published, d.obtained, d.quote)
                if key not in seen:
                    hits.append(d)
                    seen.add(key)
        if len(hits) > room:
            return [], "incomplete"
        for hit in hits:
            usage["documents"] += 1
            usage["units"] += p.per_document
            if finder is not None:
                doc = finder.read(hit)
                if doc.source != hit or doc.obtained != datetime.now(TZ).date():
                    return [], "source_mismatch"
            else:
                doc = hit
            docs.append(doc)
    except (OSError, TimeoutError, RuntimeError, ValueError):
        return [], "unavailable"
    return docs, "found" if docs else "missing"


def investigate(review: Review, *, finder: Finder | None = None):
    request = review.request
    p = request.packet
    policy = review.policy
    ledger = []
    chosen = []
    tried = set()
    traces = []
    usage = {"queries": 0, "documents": 0, "units": 0}
    by_url = defaultdict(list)
    for doc in review.documents:
        by_url[doc.source].append(doc)
    for claim in [*request.evidence, *request.catalog]:
        field = claim.field
        rows = [audit(doc, p, field, claim) for doc in by_url[claim.source]]
        if rows:
            tried.add(field)
            for other in review.documents:
                if other.source == claim.source:
                    continue
                extra = audit(other, p, field)
                if extra["status"] == "matched" and extra["value"] != claim.value:
                    extra.update(status="review", reason="value_mismatch")
                    rows.append(extra)
                elif extra["reason"] == "conflicting_rows":
                    rows.append(extra)
        else:
            rows = [
                {
                    "field": field,
                    "source": claim.source,
                    "status": "review",
                    "reason": "missing_original",
                }
            ]
        for item in rows:
            item.update(origin="submitted", proposed=claim.value)
        accept(request, chosen, rows)
        ledger.extend(rows)
    clean = approved(request, chosen)
    _, report, steps, _ = core.operating_plan(clean)
    initial = report["v3"]["eps"]
    live = finder is not None
    while True:
        choices = gaps(report, p, tried, policy)
        if not choices:
            stop = "no_gap" if report["decision"] != "blocked" else "blocked"
        elif len(steps) >= request.budget:
            stop = "core_limit"
        elif usage["queries"] >= policy.max_queries:
            stop = "query_limit"
        elif choices[0]["swing"] < policy.min_eps_swing + choices[0]["minimum_cost"]:
            stop = "low_value"
        elif live and p.as_of != datetime.now(TZ).date():
            stop = "historical"
        else:
            question = choices[0]
            field = question["field"]
            tried.add(field)
            docs, state = lookup(review, field, question["query"], finder, usage)
            before = report["v3"]["eps"]
            rows = [audit(doc, p, field) for doc in docs]
            for item in rows:
                item.update(origin="search")
            accept(request, chosen, rows)
            ledger.extend(rows)
            clean = approved(request, chosen)
            _, report, steps, _ = core.operating_plan(clean)
            traces.append(
                dict(
                    **question,
                    status=state
                    if state != "found"
                    else (
                        "matched"
                        if any(r["status"] == "matched" for r in rows)
                        else "review"
                    ),
                    before_eps=before,
                    after_eps=report["v3"]["eps"],
                    usage=usage.copy(),
                )
            )
            if state in ("found", "missing"):
                continue
            stop = state
        break
    # Historical V12/V13 lookups happen once and see only the remaining budget.
    result = core.analyze(clean)
    used = {item.field for item in result.driverEvidence}
    for r in ledger:
        r.pop("receipt", None)
        r.update(code=p.code, period=p.sales.brief.target)
        r["used"] = r["status"] == "matched" and r["field"] in used
    usage.update(
        core_reads=len(result.research["rechecks"]),
        historical_reads=result.research["acquisition_v12"]["used"],
    )
    unresolved = [i for i in core.driver_questions(report) if i["field"] not in used]
    if stop == "no_gap" and unresolved:
        stop = "unresolved"
    return {
        "schema_id": "hypogen.evidence.v1.2",
        "published": False,
        "mode": "live" if live else "offline",
        "initial_eps": initial,
        "final_eps": result.singleQuarter["v3"]["eps"],
        "stop": stop,
        "usage": usage,
        "policy": policy,
        "ledger": ledger,
        "searches": traces,
        "remaining": unresolved,
        "request": clean,
        "result": result,
    }


def endpoint(payload: Review, response: Response):
    response.headers["Cache-Control"] = "no-store"
    try:
        return investigate(payload)
    except (ValueError, ArithmeticError) as exc:
        raise HTTPException(422, "請核對季報及證據口徑。") from exc
