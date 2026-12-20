"""Narrow second pass for adjacent outlook headings and joined table ranges."""

import re
from decimal import Decimal

from .financial_units import UnitSource, declaration_factors, read_units
from .full_revision import filing_citation

_SCOPE = re.compile(
    r"^(?:total |consolidated )?(?:net sales|revenues?)(?:, as reported| \[\d+\])?$",
    re.IGNORECASE,
)
_UNSAFE = re.compile(
    r"\b(?:not|no longer|withdraw\w*|previous|prior|annual|full.year|actuals?|non.gaap|pro forma|segment|historical|adjusted|product|excluding|constant currency|at least|at most|above|below|up to|more than|less than|exceed\w*)\b",
    re.IGNORECASE,
)
_FORWARD = re.compile(
    r"\b(?:guidance|outlook|preliminary|expects?|estimates?|forecasts?)\b|\b[1-4]Q['’]?\d{2}E\b",
    re.IGNORECASE,
)
_QUARTER = re.compile(
    r"\b(?:Q[1-4]|[1-4]Q|three months|(?:first|second|third|fourth)(?: fiscal)? quarter)",
    re.IGNORECASE,
)
_VALUE = re.compile(
    r"(?:US)?\$\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:million|billion|M|B))?(?:\s*(?:to|[-–—])\s*(?:US)?\$\s*\d[\d,]*(?:\.\d+)?(?:\s*(?:million|billion|M|B))?)?",
    re.IGNORECASE,
)


def _table(rows, i, selection, label):
    row = rows[i]
    head = rows[i - 1]
    if (
        head["id"] != selection["header_ref"]
        or row["table"] != head["table"]
        or not _SCOPE.fullmatch(row["cells"][0])
        or not head.get("cell_spans")
        or not row.get("cell_spans")
    ):
        return
    column = selection["column"] + 1
    a, b = row["cell_spans"][column]
    matches = [
        (title, left, right)
        for title, (left, right) in zip(head["cells"], head["cell_spans"])
        if left <= a and right >= b
    ]
    if len(matches) != 1:
        return
    title, left, right = matches[0]
    if not re.match(
        rf"^{re.escape(label)}(?!\w)", title, re.IGNORECASE
    ) or _UNSAFE.search(title):
        return
    group = [
        j for j, (l, r) in enumerate(row["cell_spans"]) if l >= left and r <= right
    ]
    if not group or group[0] != column:
        return
    value = " ".join(row["cells"][j] for j in group)
    context = [head]
    if not _FORWARD.search(title):
        if (
            i < 2
            or rows[i - 2]["kind"] != "text"
            or not _FORWARD.search(rows[i - 2]["text"])
            or _UNSAFE.search(rows[i - 2]["text"])
        ):
            return
        context.insert(0, rows[i - 2])
    units = [UnitSource(head["id"], head["cells"][0], "header")]
    if (
        i >= 2
        and (
            rows[i - 2]["kind"] == "text"
            or (rows[i - 2]["table"] == row["table"] and len(rows[i - 2]["cells"]) == 1)
        )
        and declaration_factors(rows[i - 2]["text"])
        and len(rows[i - 2]["text"]) < 80
        and not _UNSAFE.search(rows[i - 2]["text"])
    ):
        units.append(UnitSource(rows[i - 2]["id"], rows[i - 2]["text"], "caption"))
        if rows[i - 2] not in context:
            context.insert(0, rows[i - 2])
    return value, context, units


def _prose(rows, i, label):
    row = rows[i]
    heading = rows[i - 1]
    context = [heading]
    if heading["text"].strip().upper() == "GAAP" and i >= 2:
        context.insert(0, rows[i - 2])
    scope = context[0]["text"]
    if (
        not re.search(rf"(?<!\w){re.escape(label)}(?!\w)", scope, re.IGNORECASE)
        or not _FORWARD.search(scope)
        or _UNSAFE.search(scope)
        or len(scope) > 145
        or len(_QUARTER.findall(scope)) != 1
    ):
        return
    text = row["text"].lstrip("•- ")
    match = re.match(
        r"^(?:the company expects )?(?:total |consolidated )?(?:revenues?|net sales) (?:of |to be |is expected to be )?(?:approximately )?",
        text,
        re.IGNORECASE,
    )
    if match is None:
        return
    value = _VALUE.match(text[match.end() :])
    if not value:
        return
    tail = text[match.end() + value.end() :].strip()
    if tail.rstrip(".;") and not re.match(
        r"^,\s+(?:up |down |representing |comprised )", tail, re.IGNORECASE
    ):
        return
    if "$" in tail or re.search(
        r"\b(?:excluding|adjusted|non.gaap|withdraw\w*|revis\w*)\b", tail, re.IGNORECASE
    ):
        return
    return value[0], context, []


def verify_context(document, selection, key, label, incumbent):
    if (key.metric, key.duration, key.scope, key.basis, key.currency) != (
        "revenue",
        "quarter",
        "consolidated",
        "US_GAAP",
        "USD",
    ):
        return
    if not label or not _QUARTER.search(label):
        return
    rows = document["blocks"]
    i = next(i for i, b in enumerate(rows) if b["id"] == selection["amount_ref"])
    if not i:
        return
    row = rows[i]
    value = (
        _table(rows, i, selection, label)
        if row["kind"] == "row"
        else _prose(rows, i, label)
    )
    if not value or not _VALUE.fullmatch(value[0]):
        return
    raw, context, units = value
    reading = read_units(
        raw, amount_ref=row["id"], currency="USD", sources=units, tabular=True
    )
    if reading.reason:
        return
    old = Decimal(incumbent["amount"])
    if not old.is_finite() or old < 0:
        return
    delta = min(max(old, reading.low), reading.high) - old
    return {
        "status": "eligible" if delta else "noop",
        "new_low": str(reading.low),
        "new_high": str(reading.high),
        "remaining_delta": str(delta),
        "revised": str(old + delta),
        "location": {"raw": raw, "context": [b["id"] for b in context]},
        "citations": [filing_citation(document, b) for b in context + [row]],
        "reader": "adjacent_context",
        "multipliers": list(reading.multipliers),
    }
