"""Present saved hypotheses across report fields without new inference.

Citation checks here establish snapshot eligibility, not semantic support for a
mechanism. The fixed source order is a presentation rule, not a quality score.
"""

from datetime import date, datetime
from hashlib import sha256
import json

from .joint_cards import joint_selection
from .competing import prioritize


SHORTLIST_VERSION = 1
SELECTION_METHOD = "cross_field_source_order"
MAX_SELECTED = 3
_DIRECTIONS = {"up": "增加", "down": "減少", "flat": "持平", "unknown": "待查"}


def _text(value):
    return "" if value is None else str(value)


def _join(values, separator="；"):
    return separator.join(_text(value) for value in values if value is not None and value != "")


def _aware_datetime(value):
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
        return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None
    except (TypeError, ValueError):
        return None


def _visible_evidence(report):
    cutoff = _aware_datetime(report.get("as_of"))
    if cutoff is None:
        return set()
    visible = set()
    for row in report.get("evidence", []):
        published = _aware_datetime(row.get("published_at"))
        obtained = _aware_datetime(row.get("obtained_at"))
        if (row.get("kind") == "disclosure" and not row.get("synthetic", False)
                and published is not None and obtained is not None
                and published <= obtained <= cutoff):
            visible.add(row["id"])
    return visible


def _normalize(value):
    """Normalize whitespace only; punctuation and case can change a claim."""
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, dict):
        return {key: _normalize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize(item) for item in value]
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _public_check(row, metric, deadline):
    return _join((row.get("public_source"), row.get("observation_period"), row.get(metric),
                  f"覆核日 {_text(row[deadline])}" if row.get(deadline) else ""))


def _cards(report):
    """Yield source entries and their literal display mappings in fixed order."""
    common = {"target": _text(report.get("target")), "horizon": _text(report.get("horizon"))}
    for index, row in enumerate(report.get("business_linkages", [])):
        endpoint = _join((row.get("affected_company"), row.get("affected_business")), " / ")
        yield "business_linkages", f"/business_linkages/{index}", row, {
            **common,
            "stance": _text(row.get("linked_stance")),
            "target": _text(row.get("affected_company")) or common["target"],
            "title": _join((row.get("origin_business"), endpoint), " → "),
            "mechanism": _text(row.get("mechanism")),
            "condition": _text(row.get("condition")),
            "prediction": _text(row.get("prediction")),
            "invalidation": _text(row.get("invalidation")),
            "financial_effect": _text(row.get("financial_effect")),
            "baseline": _text(row.get("baseline")),
            "public_check": _public_check(row, "metric", "deadline"),
        }, [*row.get("origin_evidence_ids", []), *row.get("affected_evidence_ids", [])]
    for index, row in enumerate(report.get("hypotheses", [])):
        yield "hypotheses", f"/hypotheses/{index}", row, {
            **common,
            "stance": _text(row.get("stance")),
            "target": _text(row.get("target")) or common["target"],
            "horizon": _text(row.get("horizon")) or common["horizon"],
            "title": "",
            "mechanism": _text(row.get("mechanism")),
            "condition": _text(row.get("catalyst")),
            "prediction": _text(row.get("prediction")),
            "invalidation": _text(row.get("invalidation")),
            "financial_effect": "",
            "baseline": "",
            "public_check": "",
        }, row.get("claim_ids", [])
    for group_index, group in enumerate(report.get("stance_cases", [])):
        for index, row in enumerate(group.get("cases", [])):
            yield "stance_cases", f"/stance_cases/{group_index}/cases/{index}", row, {
                **common,
                "stance": _text(group.get("stance")),
                "title": _text(row.get("title")),
                "mechanism": _text(row.get("mechanism")),
                "condition": _join(row.get("conditions", [])),
                "prediction": _text(row.get("prediction")),
                "invalidation": _text(row.get("falsifier")),
                "financial_effect": _join((
                    _text(row.get("financial_metric")) + _DIRECTIONS.get(row.get("direction"), ""),
                    row.get("scale_basis_or_gap"),
                )),
                "baseline": _text(row.get("baseline")),
                "public_check": _public_check(row, "public_metric", "review_by"),
            }, row.get("evidence_ids", [])


def _resolve(cited, field, visible, claims):
    evidence, assumptions, unresolved = set(), set(), set()
    for ident in cited:
        if field == "hypotheses":
            claim = claims.get(ident)
            if claim is None:
                unresolved.add(ident)
                continue
            source = claim.get("evidence_id")
            if claim.get("kind") == "assumption" and source is None:
                assumptions.add(ident)
                continue
        else:
            source = ident
        if source in visible:
            evidence.add(source)
        else:
            unresolved.add(ident)
    return sorted(evidence), sorted(assumptions), sorted(unresolved)


def build_shortlist(report):
    """Return all eligible cards, with the frozen selection rule for this report.

    No source report values are changed. A card is excluded in full if any
    citation cannot be resolved to an eligible disclosure. Source-less
    assumptions remain labeled and cannot make a card eligible on their own.
    """
    visible = _visible_evidence(report)
    claims = {row["id"]: row for row in report.get("claims", [])}
    candidates, excluded, identities = [], [], {}
    for field, path, source, card, cited in _cards(report):
        evidence, assumptions, unresolved = _resolve(cited, field, visible, claims)
        if unresolved or not evidence:
            rejected = {"source_path": path,
                        "reason": "unresolved_citations" if unresolved else "no_disclosure_citations"}
            if unresolved:
                rejected["unresolved_citations"] = unresolved
            excluded.append(rejected)
            continue
        card.update(evidence_ids=evidence, assumption_ids=assumptions)
        # Also compare the entire source entry: differing alternatives or other
        # details absent from the compact display must not be silently merged.
        identity = json.dumps(_normalize({"card": card, "source": source}),
                              ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if identity in identities:
            identities[identity]["source_paths"].append(path)
            continue
        candidate = {"id": "hypothesis-" + sha256(identity.encode()).hexdigest()[:24],
                     "source_field": field, "source_paths": [path], **card}
        identities[identity] = candidate
        candidates.append(candidate)

    gaps = []
    for field, value in (("business_linkages", report.get("business_linkage_gap")),
                         ("assessment", report.get("assessment", {}).get("key_gap")),
                         *(("stance_cases", group.get("evidence_gap")) for group in report.get("stance_cases", []))):
        if value:
            gaps.append({"source_field": field, "text": _text(value)})
    result = {"version": SHORTLIST_VERSION, "selection_method": SELECTION_METHOD,
              "candidates": candidates, "selected_ids": [card["id"] for card in candidates[:MAX_SELECTED]],
              "gaps": gaps, "excluded": excluded}
    if "competition" in report:
        return prioritize(result, report)
    if report.get("adapter", {}).get("prompt_version") == 16:
        result.update(version=2, selection_method="joint_prior", source_order_ids=result["selected_ids"],
                      selected_ids=joint_selection(candidates))
    return result


def shortlist_fields(report):
    """Pass through a stored shortlist without recomputing old report versions."""
    return {"hypothesis_shortlist": report["hypothesis_shortlist"]} if "hypothesis_shortlist" in report else {}
