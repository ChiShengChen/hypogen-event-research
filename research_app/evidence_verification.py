"""Opt-in numeric provenance checks for the competing-hypothesis pipeline."""
from fractions import Fraction
import operator
import os
import re

PROFILE = "v21"
EXTRAS = ("rival", "discriminator", "check_now", "flip")


def configure(identity):
    value = os.getenv("RESEARCH_EVIDENCE_VERIFICATION", "off").strip().lower()
    if value == PROFILE:
        identity["evidence_verification"] = PROFILE
    elif value != "off":
        raise ValueError("RESEARCH_EVIDENCE_VERIFICATION must be off or v21")


TRANSLATE = str.maketrans("０１２３４５６７８９＋－−×＊÷／＝＜＞％．（）", "0123456789+--**//=<>%.()")
FORM = re.compile(r"(?<![A-Za-z0-9])10[-‐‑–]Q(?![A-Za-z0-9])", re.I)
QUARTER = re.compile(r"(?<![A-Za-z0-9])Q[1-4](?![A-Za-z0-9])", re.I)
NUMBER = re.compile(r"(?<![\d.])(?:[+-]\s*)?(?:\d+(?:\.\d+)?|\.\d+)(?:\s*%)?")
CITATION = re.compile(r"(?<![A-Za-z0-9_.-])[A-Za-z][A-Za-z0-9_.-]*:[A-Za-z0-9_][A-Za-z0-9_.-]*")
# Only numeric relations with explicit operators. No names, functions or code.
RELATION = re.compile(r"[0-9.()+*/%\s=<>≤≥-]+")
COMPARE = {"=": operator.eq, ">": operator.gt, "<": operator.lt, ">=": operator.ge,
           "<=": operator.le, "≥": operator.ge, "≤": operator.le}


def normalize(text, year):
    text = text.translate(TRANSLATE)
    text = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", text)
    text = FORM.sub(" ", text)
    text = re.sub(rf"(?<![\d.])(?:{year-1}|{year}|{year+1})(?=\s*(?:年|Q[1-4](?![a-zA-Z0-9])|第[一二三四]季))",
                  " ", text, flags=re.I)
    return QUARTER.sub(" ", text)


def amounts(text, *, formula=False):
    if formula:
        # Binary subtraction following a numeric operand or explicit variable.
        # A minus following natural-language prose stays a sign unless the
        # full-width expression has a clear left operand in an equation.
        text = re.sub(r"(?<=[0-9)])\s*-(?=\s*\d)", " ", text)
        text = re.sub(r"(?<![A-Za-z])([A-Z])-(?=\d)", r"\1 ", text)
        text = re.sub(r"([=(「〔](?:本季|當季|本期)?(?:合併)?(?:營收|營業費用|客運收入))-(?=\d)", r"\1 ", text)
    return {re.sub(r"\s+", "", m[0]).lstrip("+") for m in NUMBER.finditer(text)}


def arithmetic(expr):
    """Small exact rational grammar with bounded input, no rounding tolerance."""
    if len(expr) > 160:
        raise ValueError("expression too long")
    tokens = re.findall(r"\d+(?:\.\d+)?|\.\d+|\S", expr)
    pos = 0
    operands = []

    def parse(level=0):
        nonlocal pos
        sign = ""
        if tokens[pos] in ("+", "-"):
            sign = tokens[pos]
            pos += 1
        if tokens[pos] == "(":
            pos += 1
            value = parse()
            if tokens[pos] != ")":
                raise ValueError("missing parenthesis")
            pos += 1
            if sign == "-":
                value = -value
        else:
            token = sign + tokens[pos]
            value = Fraction(token)
            pos += 1
            if pos < len(tokens) and tokens[pos] == "%":
                token += "%"
                pos += 1
                value /= 100
            operands.append(token.lstrip("+"))
        precedence = {"+": 1, "-": 1, "*": 2, "/": 2}
        while pos < len(tokens) and precedence.get(tokens[pos], 0) > level:
            op = tokens[pos]
            pos += 1
            other = parse(precedence[op])
            value = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}[op](value, other)
        return value

    result = parse()
    if pos != len(tokens):
        raise ValueError("unexpected token")
    return result, operands


# Verify only explicit amount labels. A nearby figure for another accounting
# measure in the same paragraph cannot support such a claim.
METRIC = re.compile(
    r"合併營收|總營收|營收|客運收入|營業利益率|營業利益|營業費用|燃油費用|燃油用量|"
    r"淨利潤|每股盈餘|毛利率|毛利|RPM|ASM|EPS", re.I)
DIRECT = re.compile(r"\s*(?:為|達|是|由|:|：)?\s*(" + NUMBER.pattern + r")")


def metric_values(text):
    labels = list(METRIC.finditer(text))
    for i, match in enumerate(labels):
        end = labels[i+1].start() if i+1 < len(labels) else len(text)
        fragment = re.split(r"[。；;!?]", text[match.end():end], maxsplit=1)[0]
        yield match[0].upper(), amounts(fragment)


def metric_errors(text, values, quotes):
    errors = []
    for match in METRIC.finditer(text):
        amount = DIRECT.match(text, match.end())
        # A leading operand is not itself the value of the named metric.
        if not amount or re.match(r"\s*[-+*/]", text[amount.end():]):
            continue
        value = re.sub(r"\s+", "", amount[1]).lstrip("+")
        supporting = [ref for ref, nums in values.items() if value in nums]
        labels = {label for ref in supporting for label, nums in metric_values(quotes[ref]) if value in nums}
        claimed = match[0].upper()
        if labels and claimed not in labels and not (claimed == "營收" and labels & {"總營收", "合併營收"}):
            errors.append(f"metric mismatch {claimed} {value}")
    return errors


def check_field(text, year, sources, base_ids, *, review=False):
    refs = set(CITATION.findall(text))
    ids = set(base_ids)
    if review:
        ids.update(refs.intersection(sources))
    errors = ["unknown citation " + ref for ref in sorted(refs - ids)]
    if refs and review:
        # Explicit citations take precedence over the card's fallback references.
        ids.intersection_update(refs)
    text = CITATION.sub(" ", text)
    quotes = {ref: normalize(sources[ref], year) for ref in sorted(ids) if ref in sources}
    values = {ref: amounts(quote) for ref, quote in quotes.items()}
    clean = normalize(text, year)
    errors.extend(metric_errors(clean, values, quotes))
    formulas = []
    required = set()

    def relation(match):
        expr = match[0].strip()
        if not re.search(r"[=<>≤≥]", expr):
            return match[0]
        parts = re.split(r"(>=|<=|[=<>≤≥])", expr)
        if len(parts) != 3:
            if len(re.findall(r"\d+", expr)) >= 2:
                errors.append("ambiguous relation " + expr)
            return match[0]
        # Parentheses may enclose the entire comparison in narrative text.
        if expr.startswith("(") and expr.endswith(")") and parts[0].count("(") > parts[0].count(")"):
            expr = expr[1:-1]
        left, op, right = re.split(r"(>=|<=|[=<>≤≥])", expr)
        if not all(re.search(r"\d", term) for term in (left, right)):
            return match[0]
        try:
            x, a = arithmetic(left)
            y, b = arithmetic(right)
        except (IndexError, ValueError, ZeroDivisionError):
            errors.append("invalid relation " + expr)
            return match[0]
        if not COMPARE[op](x, y):
            errors.append("false relation " + expr)
        required.update(a)
        # Only a computed equality may introduce a previously unseen result.
        if not (op == "=" and len(a) > 1 and len(b) == 1 and NUMBER.fullmatch(right.strip())):
            required.update(b)
        formulas.append(expr)
        return " "

    clean = RELATION.sub(relation, clean)
    required.update(amounts(clean, formula=True))
    links = {v: [ref for ref, nums in values.items() if v in nums] for v in sorted(required)}
    errors.extend(v for v, evidence in links.items() if not evidence)
    return dict(citations=sorted(refs), links=links, formulas=formulas, errors=errors)


def verify(case, sources, context, decision=None):
    year = int(context["as_of"][:4])
    fields = {}
    for name, item in case.model_dump().items():
        if name in ("review_by", "evidence_ids"):
            continue
        for i, text in enumerate(item if isinstance(item, list) else [item]):
            key = f"{name}[{i}]" if isinstance(item, list) else name
            fields[key] = check_field(text, year, sources, case.evidence_ids)
    if decision:
        for name in EXTRAS:
            fields["review." + name] = check_field(getattr(decision, name), year, sources,
                                                    case.evidence_ids, review=True)
    return {k: v for k, v in fields.items() if any(v.values())}


def errors(fields):
    return sorted({e for obj in fields.values() for e in obj["errors"]})
