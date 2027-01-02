"""Optional event-only quantity checks for P4 proposals.

Check each occurrence, not just membership in a set of values. Never modify
the submitted words, accept proof from a model, or evaluate generated code.
"""

import re
from unicodedata import normalize

from .enrichment import numbers

_DIGITS = "零一二三四五六七八九"
_NUMERIC = r"0-9０-９〇零一二三四五六七八九十百千萬億兆兩點"
_BAD_LEFT = re.compile(
    rf"[{_NUMERIC}a-zA-Z_.$€¥£+−負%-]$|(?:百分之|編號|代號|型號|料號|民國|約莫|約|近|非|不是|台幣|美元|美金|歐元|日圓|英鎊|人民幣|港幣|新臺幣)$"
)
_BAD_RIGHT = re.compile(
    rf"[{_NUMERIC}a-zA-Z_.%‰]|[多餘半]|左右|上下|以上約|以下約|分(?!給|配|帳|攤)|[秒時天日年月倍元成折]|[,，]\s*\d"
)
_UNCERTAIN = re.compile(
    r"[?？若否]|假如|假設|可能|預估|預計|並非|不是|未定|未確認|未披露|並未|不實|不適用"
)
# Search only the proposal fields that can carry an explicit measurement.
# Signed operands are considered only inside the dedicated formula rules.
_TERM = re.compile(
    r"(?P<sign>[-−－]?)(?P<value>[1-9][0-9]{0,2}(?:,[0-9]{3})+|(?:0|[1-9][0-9]*)(?:\.[0-9]+)?)"
    r"(?P<unit>[ ]*(?:分鐘|小時|天|[%％]))?"
)
_DELAY = re.compile(
    r"(?:可用|使用期為|期限為|借期為)([1-9][0-9]{0,2})天[，,]逾期再過([1-9][0-9]{0,2})天"
)
_RATE = re.compile(r"(?:^|[（(＋+，,])([\u4e00-\u9fff]{1,6})([度件班次箱台套])數×$")
_MONEY = re.compile(r"元(?:[／/][\u4e00-\u9fff]{1,10})?")
_AMOUNT = re.compile(
    r"(?:^|[=計(,+−-])((?:(?!計)[\u4e00-\u9fff]){1,6}(?:額|收入|款|費))×$"
)


def _chinese(n):
    """Canonical positive integers up to 999, with no ambiguous shorthand."""
    if not 1 <= n <= 999:
        return ""
    h, t, u = n // 100, n // 10 % 10, n % 10
    text = _DIGITS[h] + "百" if h else ""
    if t:
        text += ("" if t == 1 and not h else _DIGITS[t]) + "十"
    elif h and u:
        text += "零"
    return text + (_DIGITS[u] if u else "")


def _spellings(value):
    yield value
    if value.isdigit():
        words = _chinese(int(value))
        if words:
            yield words
        if value == "2":
            yield "兩"


def _clean(left, right):
    return not (
        _BAD_LEFT.search(left)
        or re.search(r"\d,\s*$", left)
        or _BAD_RIGHT.match(right)
        or re.match(r"[-−–—‐‑~～〜至到或、]\s*[0-9零〇一二兩三四五六七八九十百千]", right)
        or re.search(r"[0-9零〇一二兩三四五六七八九十百千](?:小時|分鐘|天)?\s*[-−–—‐‑~～〜至到或、]$", left)
    )


def _anchors(event, alternatives):
    """An exact, unambiguous match in the event, never in metadata or other drafts."""
    matches = []
    for literal in dict.fromkeys(alternatives):
        for m in re.finditer(re.escape(literal), event):
            before = normalize(
                "NFKC", event[max(0, m.start() - 24) : m.start()]
            ).rstrip()
            after = normalize("NFKC", event[m.end() : m.end() + 24]).lstrip()
            if not _clean(before, after):
                continue
            # A conditional or negated source is too weak for automatic recovery.
            prefix = re.split(
                r"[。！!；;\n]", event[max(0, m.start() - 320) : m.start()]
            )[-1]
            suffix = re.split(
                r"[。！!；;\n]", event[m.end() : m.end() + 320], maxsplit=1
            )[0]
            if _UNCERTAIN.search(prefix + literal + suffix):
                continue
            matches.append(m)
            if len(matches) > 1:
                return None
    return matches[0] if matches else None


def _basis(event, field, unit, m):
    left = normalize("NFKC", m.string[: m.start()]).rstrip()
    right = normalize("NFKC", m.string[m.end() :]).lstrip()
    if not _clean(left, right):
        return None
    value = m["value"].replace(",", "")
    suffix = normalize("NFKC", (m["unit"] or "").strip())
    if len(value) > 9 or value == "0":
        return None
    if not m["sign"] and suffix in ("分鐘", "小時", "天") and value.isdigit():
        anchor = _anchors(event, [v + suffix for v in _spellings(value)])
        if anchor:
            return "duration", anchor, value + suffix
        if suffix == "天" and left.endswith("屆滿第") and field == "metric":
            delays = list(_DELAY.finditer(event))
            if len(delays) == 1:
                a, b = delays[0].groups()
                if int(a) + int(b) == int(value):
                    anchor = _anchors(event, [delays[0][0]])
                    return "elapsed", anchor, f"{a}天＋{b}天＝{value}天"
        return None
    if not m["sign"] and suffix == "%" and value.isdigit() and int(value) <= 100:
        anchor = _anchors(event, ["百分之" + _chinese(int(value))])
        if anchor:
            return "percent", anchor, value + "%"
        # Bind a share to its named base. A commission is not a sales discount.
        base = _AMOUNT.search(left)
        if field == "metric" and base and int(value) % 10 == 0 and int(value) < 100:
            name = base[1]
            share = int(value) // 10
            anchor = _anchors(
                event, [name + "的" + v + "成" for v in _spellings(str(share))]
            )
            if anchor:
                return "share", anchor, f"{share}／10＝{value}%"
            if name.endswith("額") and _MONEY.fullmatch(unit):
                commission = _spellings(str(10 - share))
                anchor = _anchors(
                    event,
                    [
                        "按" + n + "抽" + v + "成"
                        for v in commission
                        for n in (name, name[:-1] + "金額")
                    ],
                )
                if anchor and re.match(r"^(?:$|[-−+,。)])", right):
                    return "net", anchor, f"100%－{100 - int(value)}%＝{value}%"
        return None
    if field != "metric" or suffix:
        return None
    # A subtraction sign attached to a coefficient is not a negative fact.
    if m["sign"] and left.endswith(("量", "數", "重", ")")) and right.startswith("×("):
        anchor = _anchors(event, [value + "倍"])
        return "factor", anchor, "減去原文倍數所乘的量"
    if not _MONEY.fullmatch(unit):
        return None
    if (
        not m["sign"]
        and (rate := _RATE.search(left))
        and re.match(r"^(?:$|[)+,。])", right)
    ):
        tag, basis = rate.groups()
        anchor = _anchors(event, [f"{tag}每{basis}{v}元" for v in _spellings(value)])
        return "tariff", anchor, f"{tag}每{basis}{value}元"
    # Only an additive term in a money-valued formula, not a generic scalar.
    subtract = m["sign"] and left.endswith(")") and not right
    grouped = (
        not m["sign"]
        and left.endswith(("−(", "-("))
        and re.match(r"^[-−][A-Z]\)", right)
    )
    if subtract or grouped:
        amounts = [v + "元" for v in _spellings(value)]
        if value.isdigit() and value.endswith("0000"):
            amounts += [v + "萬元" for v in _spellings(value[:-4])]
        anchor = _anchors(event, amounts)
        return "money", anchor, ("減去" if subtract else "") + value + "元"
    return None


def unmatched(context, fields, *, typed=False):
    """Show the literal quantities needing review, never a rejected answer or inferred conversion."""
    if typed:
        known, fields = _isolate(
            {
                "event": context["event"],
                "scope": context["issuer"],
                "period": context["period"],
            },
            fields,
        )
    else:
        known = numbers(" ".join([*context.values(), "0"]))
    extract = _typed if typed else numbers
    return [
        {"field": name, "values": sorted(extra)}
        for name, value in fields.items()
        if (extra := extract(value) - known)
    ]


# A full calendar label or issuer can be copied as a label. Its individual
# digits must not become independent evidence for a price, count or duration.
_CALENDAR = re.compile(
    r"(?<![0-9A-Za-z])(?:FY\s*)?[12][0-9]{3}"
    r"(?:年?[- ]?[Qq][1-4]|年第?[一二三四1-4]季|年[01]?[0-9]月(?:[0-3]?[0-9]日)?|[-/][01]?[0-9][-/][0-3]?[0-9])"
    r"(?![0-9A-Za-z])"
)
_IDENTIFIER = re.compile(
    r"(?<![0-9A-Za-z])[A-Za-z]+[-_]?[0-9]+[A-Za-z0-9_]*(?![.0-9A-Za-z])"
)


_DURATION = re.compile(r"(?<![0-9.,])([+-]?[0-9]+(?:\.[0-9]+)?)\s*(分鐘|小時)")


def _typed(text):
    """The shared extractor treats hours and minutes as bare scalars."""
    durations = set()

    def duration(m):
        durations.add(m[1] + m[2])
        return "；"

    return (
        numbers(_DURATION.sub(duration, normalize("NFKC", text).replace("−", "-")))
        | durations
    )


def _facts(event):
    # A bare nonzero operand needs its own formula rule. Identical digits from
    # unrelated counts, codes or timestamps are not evidence for a coefficient.
    # Range endpoints are not independently observed exact durations.
    number = r"[0-9零〇一二兩三四五六七八九十百千]+"
    duration_range = rf"{number}\s*(?:小時|分鐘|天)?\s*[-−–—‐‑~～〜至到或、]\s*{number}\s*(?:小時|分鐘|天)"
    exact_only = re.sub(duration_range, "；", normalize("NFKC", event))
    return {
        v for v in _typed(exact_only) if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", v)
    } | {"0"}


def _isolate(card, fields):
    event = card["event"]
    scope = card["scope"]
    labels = set()
    if re.search(r"\d", scope) and re.search(r"[a-zA-Z\u3400-\u9fff]", scope):
        labels.add(scope)
    for pattern in (_CALENDAR, _IDENTIFIER):
        labels.update(pattern.findall(event))
        labels.update(pattern.findall(card["period"]))
    if not labels:
        return _facts(event), dict(fields)

    def mask(text):
        # Same length so every position in a receipt still indexes the original.
        if scope in labels:
            text = text.replace(scope, "；" * len(scope))
        for pattern in (_CALENDAR, _IDENTIFIER):
            text = pattern.sub(
                lambda m: "；" * len(m[0]) if m[0] in labels else m[0], text
            )
        return text

    return _facts(mask(event)), {k: mask(v) for k, v in fields.items()}


def prove(card, fields):
    """None rejects a draft, [] means literal support, otherwise return all receipts."""
    event = card["event"]
    known, shadow = _isolate(card, fields)
    # The quote was already checked verbatim. It cannot donate numbers to a field.
    if "clue" in shadow and fields["clue"] in event:
        shadow["clue"] = "；"
    log = []
    for field in ("metric", "baseline", "alternative_metric"):
        original = shadow[field]
        if not _typed(original) - known:
            continue

        def inspect(m, field=field):
            if not _typed(m[0]) - known:
                return m[0]
            basis = _basis(event, field, fields["unit"], m)
            if not basis or not basis[1]:
                return m[0]
            rule, anchor, explanation = basis
            log.append(
                {
                    "field": field,
                    "start": m.start(),
                    "end": m.end(),
                    "term": m[0],
                    "rule": rule,
                    "source": anchor[0],
                    "source_start": anchor.start(),
                    "source_end": anchor.end(),
                    "equivalence": explanation,
                }
            )
            # Only the exact occurrence is accounted for. Delimit the residual
            # spans so another number cannot acquire a different unit or sign.
            return "；"

        shadow[field] = _TERM.sub(inspect, original)
    if any(_typed(v) - known for v in shadow.values()):
        return None

    # Re-apply the original P4 test outside the exact recorded spans, including
    # the unmasked labels, to catch new quantities adjacent to a label.
    residual = dict(fields)
    for item in reversed(log):
        field = item["field"]
        value = residual[field]
        residual[field] = value[: item["start"]] + "；" + value[item["end"] :]
    available = " ".join([event, card["scope"], card["period"], "0"])
    if numbers(" ".join(residual.values())) - numbers(available):
        return None
    return log
