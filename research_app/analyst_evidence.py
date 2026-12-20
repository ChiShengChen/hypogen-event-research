"""Evidence 1.1. Bind a number to its issuer, period and unit in an original passage."""

import hashlib
import re
from datetime import date
from decimal import Decimal
from typing import Literal
from unicodedata import normalize
from urllib.parse import urlsplit

from pydantic import ConfigDict, Field, field_validator

from . import analyst_v3 as model
from . import tw_earnings as tw
from .schema import Schema

# Extract only bounded, single-valued statements. Preserve punctuation, including signs.
LABELS = {
    "gross_pct": "毛利率",
    "below_delta_m": "業外稅後增額",
    "volume_ratio": "出貨量",
    "price_ratio": "實現單價",
    "unit_cost_ratio": "單位成本",
}
UNITS = {"gross_pct": "%", "below_delta_m": "新台幣百萬元"}
TERMS = {
    "gross_pct": r"毛利率",
    "below_delta_m": r"(?:業外)?稅後(?:增額|增減額|淨增額)",
    "volume_ratio": r"(?:同口徑)?出貨量(?:相對上季|季比|為上季)",
    "price_ratio": r"(?:同口徑)?實現單價(?:相對上季|季比|為上季)",
    "unit_cost_ratio": r"(?:同口徑)?單位成本(?:相對上季|季比|為上季)",
}
NUMBER = r"([+\-]?[0-9]{1,11}(?:\.[0-9]{1,10})?)"
VALUE = {
    "gross_pct": NUMBER + "%",
    "below_delta_m": "(?:新台幣|新臺幣|TWD)" + NUMBER + "百萬元",
}
OUTLOOK = r"(?:公司)?(?:預計|預估|預期|指引|展望|估計|預測)"
REVIEW = re.compile(r"並非|不是|不含|非為|否認|撤回|更正|作廢|勘誤|修正|取代|失效|取消")
HEADER = ("公司", "季度", "指標", "數值", "單位")


class Source(Schema):
    """A locally supplied immutable text snapshot, not a URL to dereference."""

    model_config = ConfigDict(str_strip_whitespace=False)
    source: tw.Url
    locator: str = Field(min_length=1, max_length=120)
    published: date | None = None
    obtained: date | None = None
    kind: Literal["original", "summary", "estimate", "actual"] = "original"
    text: str = Field(min_length=1, max_length=60000)
    sha256: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    quote: str | None = Field(default=None, min_length=1, max_length=700)

    @field_validator("source")
    @classmethod
    def link(cls, v):
        tw.check_link(v)
        if urlsplit(v).port not in (443, None):
            raise ValueError("只允許 HTTPS 標準埠")
        return v

    @field_validator("published", "obtained", mode="before")
    @classmethod
    def day(cls, v):
        if (
            v is not None
            and type(v) is not date
            and not (isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v))
        ):
            raise ValueError("須為公告或取得日期")
        return v

    @property
    def digest(self):
        return hashlib.sha256(self.text.encode("utf-8")).hexdigest()


def norm(text):
    return re.sub(r"\s+", "", normalize("NFKC", text)).replace("−", "-")


def eligible(doc, cutoff):
    if doc.kind != "original":
        return "not_original"
    if doc.sha256 is not None and doc.sha256 != doc.digest:
        return "changed_snapshot"
    if not doc.published or not doc.obtained:
        return "unknown_date"
    if not doc.published <= doc.obtained <= cutoff:
        return "outside_cutoff"
    if not doc.locator.strip():
        return "no_locator"
    return None


def parse(text, packet, field):
    """Full-match one disclosure. No substring search for the candidate number."""
    event = packet.sales.brief.event
    target = packet.sales.brief.target
    name = norm(event.issuer)
    names = {name, packet.code, name + "(" + packet.code + ")"}
    if name.endswith("(示範)"):
        names.add(name.removesuffix("(示範)"))
    names.discard("")
    value = VALUE.get(field, NUMBER + "倍")
    parts = text.split("|")
    if len(parts) == 5:
        issuer, period, label, number, unit = parts
        if issuer not in names or period != target:
            return None
        if not re.fullmatch(TERMS[field], label) or unit != UNITS.get(field, "倍"):
            return None
        parsed = re.fullmatch(NUMBER, number)
    else:
        subject = "(?:" + "|".join(map(re.escape, sorted(names))) + ")"
        q = target[-1]
        quarter = "一二三四"[int(q) - 1]
        period = f"(?:{target}|{target[:4]}年第[{q}{quarter}]季)"
        context = f"(?:{subject}{OUTLOOK}?{period}|{period}{subject})"
        expr = (
            context + OUTLOOK + "?" + TERMS[field] + "(?:為|達|:|=)?" + value + "[。.]?"
        )
        parsed = re.fullmatch(expr, text)
    return Decimal(parsed[1]) if parsed else None


def passages(doc, packet, field):
    """Bind the complete sentence or explicitly headed row, with raw text offsets."""
    offset = 0
    header = None
    for i, line in enumerate(doc.text.splitlines(keepends=True), 1):
        raw = line.rstrip("\r\n\f")
        start = offset
        offset += len(line)
        if not raw.strip():
            header = None
            continue
        table = norm(raw.replace("\t", "|")).removeprefix("|").removesuffix("|")
        if tuple(table.split("|")) == HEADER:
            header = i if "\f" not in line else None
            continue
        if "|" in table:
            if header is not None and re.fullmatch(
                r":?-{3,}:?(?:\|:?-{3,}:?){4}", table
            ):
                continue
            if header is None or table.count("|") != 4:
                header = None
                continue
            candidates = [(start, raw, table)]
        else:
            header = None
            # Never separate two subjects at a comma, or split decimal numbers.
            candidates = [
                (start + m.start(), m[0], norm(m[0]))
                for m in re.finditer(r"[^。！？]+[。！？]?", raw)
            ]
        for pos, excerpt, text in candidates:
            if len(excerpt) > 700:
                continue
            # Removing typographic spacing must not turn two numbers into one.
            if header:
                cells = (
                    normalize("NFKC", excerpt)
                    .strip()
                    .strip("|")
                    .replace("\t", "|")
                    .split("|")
                )
                if len(cells) != len(HEADER):
                    continue
                number_part = cells[3]
            else:
                number_part = re.split(r"率|增額|增減額|季比|上季", excerpt)[-1]
            if re.search(r"\d\s+\d", number_part):
                continue
            value = parse(text, packet, field)
            if value is not None:
                yield (
                    value,
                    {
                        "line": i,
                        "start": pos,
                        "end": pos + len(excerpt),
                        "quote": excerpt,
                        "header_line": header,
                    },
                )
        if "\f" in line:
            header = None


def diagnosis(text, field, target):
    """Explanations only. Decisions require a full match in passages()."""
    compact = norm(text)
    periods = set(re.findall(r"20[0-9]{2}Q[1-4]", compact))
    if periods and target not in periods:
        return "wrong_period"
    if field == "gross_pct":
        if "毛利率" not in compact and re.search("營益率|營業利益率", compact):
            return "wrong_metric"
        if "百分點" in compact:
            return "wrong_unit"
        if len(re.findall(NUMBER + "%", compact)) > 1:
            return "ambiguous_values"
    return "unbound"


def audit(doc, packet, field, claim=None):
    row = {
        "field": field,
        "source": doc.source,
        "locator": doc.locator,
        "sha256": doc.digest,
        "published": doc.published,
        "obtained": doc.obtained,
        "kind": doc.kind,
        "status": "review",
        "reason": None,
    }

    def hold(reason):
        row["reason"] = reason
        return row

    if problem := eligible(doc, packet.as_of):
        return hold(problem)
    if claim and (claim.published, claim.obtained) != (doc.published, doc.obtained):
        return hold("date_mismatch")
    if field == "gross_pct" and packet.guide:
        return hold("existing_guidance")
    if REVIEW.search(norm(doc.text)):
        return hold("negative_or_correction")
    matches = list(passages(doc, packet, field))
    if not matches:
        return hold(diagnosis(doc.text, field, packet.sales.brief.target))
    if len({v for v, _ in matches}) != 1:
        return hold("conflicting_rows")
    if doc.quote is not None:
        matches = [
            pair for pair in matches if norm(pair[1]["quote"]) == norm(doc.quote)
        ]
        if not matches:
            return hold("quote_mismatch")
    value, span = matches[0]
    row.update(
        span,
        value=float(value),
        unit=UNITS.get(field, "倍"),
        disclosure="guidance" if re.search(OUTLOOK, norm(span["quote"])) else "stated",
    )
    if claim and Decimal(str(claim.value)) != value:
        return hold("value_mismatch")
    if Decimal(str(float(value))) != value:
        return hold("precision")
    try:
        receipt = model.Evidence(
            code=packet.code,
            period=packet.sales.brief.target,
            field=field,
            value=float(value),
            source=doc.source,
            locator=f"{doc.locator} L{span['line']} #{doc.digest[:16]}",
            published=doc.published,
            obtained=doc.obtained,
        )
    except ValueError:
        return hold("range")
    row.update(status="matched", receipt=receipt)
    return row
