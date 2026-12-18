"""Recheck named leads against the dated disclosures of one saved report.

Supply runs from supplier to customer. Other relations retain the order of
the mention. Never walk generated routes or copy prose from a prior report.
"""

import re
from collections import Counter
from datetime import datetime

from pydantic import ValidationError

from .competing import ExcerptLink
from .industry import _CUES, _UNCERTAIN, _key, screened_links
from .industry_rules import PROBES
from .supply_signals import key as _normalize


def name_key(value: str) -> str:
    """Exact after Unicode, case and whitespace normalization. No alias guessing."""
    return _normalize(value) if isinstance(value, str) else ""


def _time(value):
    try:
        stamp = datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None
    return stamp if stamp.utcoffset() is not None else None


def _rows(block, key):
    rows = block.get(key) if isinstance(block, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _disclosures(report, as_of):
    rows = _rows(report, "evidence")
    # An ID reused even by an ineligible paragraph no longer identifies its witness.
    counts = Counter(row["id"] for row in rows if isinstance(row.get("id"), str))
    sources = {}
    for row in rows:
        ref, quote = row.get("id"), row.get("quote")
        if not isinstance(ref, str) or not re.fullmatch(r"[\w.:-]{1,160}", ref) or counts[ref] != 1:
            continue
        if "document_id" in row and "paragraph" in row and ref != f"{row['document_id']}:{row['paragraph']}":
            continue
        published, obtained = _time(row.get("published_at")), _time(row.get("obtained_at"))
        if (
            row.get("kind") == "disclosure"
            and row.get("synthetic") is False
            and row.get("text_format") in ("excerpt", "summary", None)
            and isinstance(quote, str)
            and quote.strip()
            and published
            and obtained
            and published <= obtained <= as_of
        ):
            sources[ref] = {
                "quote": quote,
                "text_format": row.get("text_format"),
                "published_at": published,
                "obtained_at": obtained,
            }
    return sources


def _active(row, as_of, cutoff):
    if row.get("synthetic") or row.get("kind") == "scenario" or row.get("basis") == "role":
        return False
    # The half-open interval must contain both the original report and the new query.
    if row.get("valid_from") is not None:
        start = _time(row["valid_from"])
        if not start or start > as_of:
            return False
    if row.get("valid_until") is not None:
        end = _time(row["valid_until"])
        if not end or end <= cutoff:
            return False
    return True


def _candidates(report, sources, edges, as_of, cutoff):
    for edge in edges:
        yield (
            edge.get("supplier"),
            edge.get("customer"),
            edge.get("product"),
            "supply",
            [edge.get("evidence_id")],
            "disclosed_edge",
            None,
        )

    quotes = {ref: row["quote"] for ref, row in sources.items()}
    for raw in _rows(report.get("competition"), "industry_links"):
        try:
            item = ExcerptLink.model_validate(raw)
        except ValidationError:
            continue
        if screened_links([item], quotes)[0]:
            yield (
                item.source,
                item.destination,
                item.product,
                item.relation,
                [item.evidence_id],
                "mention",
                item.excerpt,
            )

    for row in _rows(report.get("assessment"), "supply_chain"):
        if not _active(row, as_of, cutoff):
            continue
        a, b = report.get("target"), row.get("company")
        role, status = row.get("role"), row.get("status")
        if role == "alternative" and status in ("comparable_only", "disclosed_relationship"):
            relation = "peer"
        elif role in ("upstream", "downstream") and status == "disclosed_relationship":
            relation = "supply"
            if role == "upstream":
                a, b = b, a
        else:
            continue
        yield a, b, row.get("product_scope"), relation, row.get("evidence_ids"), "mention", None


_ROLE = re.compile(
    r"某.*|.*(?:待查|未具名|未揭露|匿名|不詳|未知|待核|虛構).*|由事件與可見證據識別|事件標的|"
    r"上游|下游|通路|同業|研究標的|供應端|需求端|upstream|downstream|n/?a|"
    r"(?:上游|下游|主要|其他|大型|關鍵|替代|原|新)?"
    r"(?:公司|廠商|業者|供應商|客戶|買方|賣方|同業|競爭者|雲端商|晶圓廠|代工廠|設備商|模組商|通路商) ?[甲乙丙丁a-z0-9]?|"
    r"(?:unnamed|anonymous|unknown|undisclosed|generic).*|"
    r"(?:(?:upstream|downstream|major|key) )?(?:supplier|customer|company|buyer|vendor|peer|target)(?: [a-z0-9])?"
)
_DOUBT = re.compile(
    r"尚待|傳聞|傳言|據傳|不實|不存在|未曾|沒有|不會|停止|終止|取消|假設|情境|虛構|擬|預計|預期|考慮|若|是否|[?？]|"
    r"\b(?:never|if|would|could|will|expected|proposed|rumou?red|hypothetical|denied|false|stopped|without)\b",
    re.IGNORECASE,
)

# Match a small set of directional constructions, not mere mentions of
# procurement or proximity to a third company's sale. S, D and P are inserted
# after case folding, and stand for the two exact names and the product.
_SUPPLY = re.compile(
    r"(?:^|[,.:。;]|公告|表示|指出|確認)(?:"
    r"S(?:\([a-z0-9.-]+\))?(?:曾|已|持續)?(?:"
    r"(?:向|對|為)D(?:供應|供貨|提供|交付|出售)P|供應D的?P|"
    r"(?:供應|交付|提供|出售)P(?:給|予|至)D|(?:是|為)D的?P的?(?:獨家|主要)?供應商|"
    r"(?:supplies|supplied|sells|sold|delivers|delivered)PtoD|(?:supplies|supplied)DwithP)|"
    r"D(?:曾|已)?向S(?:採購|購買|訂購)P|D(?:purchases|purchased|buys|bought|sources|sourced)PfromS|"
    r"D(?:(?:(?:fy)?[0-9]{4})?年報|公告)(?:指出S是P的(?:獨家|主要)?供應商|"
    r"列出(?:[^,;。]{1,48}[、及和與])?S(?:\([a-z0-9.-]+\))?(?:[、及和與][^,;。]{1,48})?為P(?:採購)?來源))"
    r"(?=$|[,.。;])"
)


def _witness(text, a, b, product, relation):
    marked = name_key(text)
    for field, token in ((a, "S"), (b, "D"), (product, "P")):
        word = name_key(field)
        left = r"(?<![a-z0-9])" if word[0].isascii() else ""
        right = r"(?![a-z0-9])" if word[-1].isascii() else ""
        marked = re.sub(left + re.escape(word) + right, token, marked)
    if relation == "supply":
        return bool(_SUPPLY.search(marked.replace(" ", "")))
    for clause in re.split(r"[。;，,\n]|\.\s", marked):
        if relation == "peer" and re.search(r"競爭力|competitiveness", clause):
            continue
        if relation == "technology" and not re.search(r"替代|取代|轉用|replac|substitut", clause):
            continue
        if relation == "niche" and not re.search(r"爭|排擠|共用|同一|compet|share|same", clause):
            continue
        if all(clause.count(tag) == 1 for tag in "SDP") and re.search(_CUES[relation], clause, re.IGNORECASE):
            return True
    return False


def _scopes(product, summary):
    # A declared scope may include context missing from the disclosure.
    # Only return a shorter noun phrase if the quote independently supports it.
    product = product.strip().removesuffix("。")
    yield product
    if summary:
        noun = product.rsplit("的", 1)[-1].strip().removeprefix("整體").removesuffix("採購")
        if noun != product and len(noun) >= 3:
            yield noun


def _matching_product(row, a, b, scope, relation, excerpt):
    quote = row["quote"]
    if _UNCERTAIN.search(quote) or _DOUBT.search(quote):
        return None
    for product in _scopes(scope, row["text_format"] == "summary"):
        if not re.fullmatch(r"[\w .:&'’()+/-]{1,96}", product) or not _key(product):
            continue
        if _ROLE.fullmatch(name_key(product)):
            continue
        if not _witness(quote, a, b, product, relation):
            continue
        if not excerpt or _witness(excerpt, a, b, product, relation):
            return product
    return None


def extract(report: dict, cutoff: datetime) -> list[dict]:
    """Return cited leads only. Every returned row has one self-contained witness."""
    if report.get("synthetic") or report.get("kind") == "scenario":
        return []
    as_of = _time(report.get("as_of"))
    if not as_of or cutoff.utcoffset() is None or as_of > cutoff:
        return []
    sources = _disclosures(report, as_of)
    edges = _rows(report, "supply_edges")
    # Projections can omit validity dates and paraphrase product scope. Apply any
    # exclusion to the same parties and paragraph before ranking all projections.
    excluded = {
        (name_key(edge.get("supplier")), name_key(edge.get("customer")), edge["evidence_id"])
        for edge in edges
        if isinstance(edge.get("evidence_id"), str)
        and (edge.get("status") != "evidenced" or not _active(edge, as_of, cutoff))
    }
    found = {}
    for a, b, scope, relation, ids, basis, excerpt in _candidates(report, sources, edges, as_of, cutoff):
        if not isinstance(ids, list) or not ids or not all(isinstance(i, str) and i in sources for i in ids):
            continue
        if not all(
            isinstance(x, str)
            and re.fullmatch(r"[\w .,&'’()+/-]{2,96}", x)
            and not _ROLE.fullmatch(name_key(x))
            and _key(x)
            for x in (a, b)
        ):
            continue
        if _key(a) == _key(b) or not isinstance(scope, str):
            continue
        for ref in ids:
            if relation == "supply" and (name_key(a), name_key(b), ref) in excluded:
                continue
            row = sources[ref]
            product = _matching_product(row, a, b, scope, relation, excerpt)
            if not product:
                continue
            kind = basis if row["text_format"] == "excerpt" and product == scope else "mention"
            key = relation, name_key(a), name_key(b), name_key(product)
            # Keep one complete witness, preferring direct evidence then recency.
            # Combining IDs could pair one disclosure with another's dates.
            rank = (kind == "disclosed_edge", row["obtained_at"], ref, a, b, product)
            if key not in found or rank > found[key][0]:
                found[key] = (
                    rank,
                    {
                        "source": a,
                        "destination": b,
                        "product": product,
                        "relation": relation,
                        "label": PROBES[relation].label,
                        "basis": kind,
                        "evidence_ids": [ref],
                        "published_at": row["published_at"].isoformat(),
                        "obtained_at": row["obtained_at"].isoformat(),
                    },
                )
    return [found[key][1] for key in sorted(found)]
