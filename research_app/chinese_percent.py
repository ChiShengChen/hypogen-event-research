"""Narrow, conservative Chinese percentage parsing for evidence matching.

Unsupported/ambiguous numeral spellings are returned as invalid rather than
silently matching a partial numeral. Values are percentages, not fractions.
"""
from decimal import Decimal
import re

_DIGIT = dict(zip("零〇一二兩三四五六七八九", (0, 0, 1, 2, 2, 3, 4, 5, 6, 7, 8, 9)))
_UNIT = {"十": 10, "百": 100, "千": 1000}
_CHARS = r"零〇一二兩三四五六七八九十百千萬亿億兆點点0-9\."
_NUM = rf"[{_CHARS}]+"
_SIGN = r"[負负+\-]?"
_PERCENT = re.compile(rf"(?P<sign>{_SIGN})百分之\s*(?P<inside>{_SIGN})(?P<a>{_NUM})")
_RANGE_END = re.compile(rf"\s*(?:至|到|~|–|—|-)\s*(?:百分之\s*)?(?P<sign>{_SIGN})(?P<b>{_NUM})")
_FALL = re.compile(r"(?:季減少?|年減少?|下滑|下降|降低|下跌|年降|季降|減少|跌幅)(?:了|約)?$")
_ZERO_BOUNDARY = re.compile(r"(?:[<>=≤≥]|季變化率為|持平為|高於|低於|大於|小於|等於)$")


def _parse_numeral(text):
    """Parse unambiguous numbers, deliberately reject Chinese shorthand.

    Canonical ordinary Chinese integers through 9999 and ordinary decimal
    notation are accepted; isolated 百 and 十 are 100 and 10. Shorthand like
    一百二, multiple dots, mixed Arabic/Chinese or larger units are rejected.
    """
    text = text.replace("点", "點")
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return Decimal(text) if len(text) <= 28 else None
    if "." in text or re.search(r"[0-9萬亿億兆]", text) or text.count("點") > 1:
        return None
    parts = text.split("點")
    whole = parts[0]
    if not whole:
        return None
    fraction = parts[1] if len(parts) == 2 else ""
    if len(parts) == 2 and (not fraction or len(fraction) > 20 or any(c not in _DIGIT for c in fraction)):
        return None
    if len(whole) == 1 and whole in _DIGIT:
        total = _DIGIT[whole]
    else:
        total, last_unit, pending, zero = 0, 10000, None, False
        for i, ch in enumerate(whole):
            if ch in _DIGIT:
                digit = _DIGIT[ch]
                if digit == 0:
                    if i == 0 or pending is not None or zero:
                        return None
                    zero = True
                else:
                    if pending is not None:
                        return None
                    pending = digit
            elif ch in _UNIT:
                unit = _UNIT[ch]
                if unit >= last_unit or zero and pending is None:
                    return None
                if pending is None:
                    if i != 0:
                        return None
                    pending = 1
                total += pending * unit
                last_unit, pending, zero = unit, None, False
            else:
                return None
        if zero and pending is None:
            return None
        if pending is not None:
            # 一百二 is ambiguous shorthand (102 or 120); 一百零二 is clear.
            if last_unit > 10 and not zero:
                return None
            total += pending
    suffix = "".join(str(_DIGIT[c]) for c in fraction)
    return Decimal(str(total) + ("." + suffix if suffix else ""))


def values(text, *, basis=False, include_midpoints=False, exempt_zero_boundaries=True):
    """Return percentage quantities and invalid markers; caller keeps text intact."""
    result = set()
    skip_until = -1
    for m in _PERCENT.finditer(text):
        if m.start() < skip_until:
            continue
        sign, inside = m["sign"], m["inside"]
        a = _parse_numeral(m["a"])
        end = _RANGE_END.match(text, m.end())
        # Do not interpret a bare trailing numeral as another percentage unless
        # the suffix is a sentence boundary or another percentage marker.
        b = _parse_numeral(end["b"]) if end else None
        if end and not text[m.end():end.end()].lstrip().startswith(("至百分之", "到百分之", "-百分之", "–百分之", "—百分之", "~百分之")):
            suffix = text[end.end():]
            if suffix and suffix[0] not in "。；;，,！？!?）) \n":
                end = None
        if sign and inside or a is None or end and b is None:
            result.add((Decimal(0), "invalid chinese percent"))
            if end:
                skip_until = end.end()
            continue
        neg = sign in "負负-" if sign else inside in "負负-" if inside else False
        if neg:
            a = -a
        falling = bool(_FALL.search(text[:m.start()].rstrip()))
        if falling and not sign and not inside and a > 0:
            a = -a
        if end:
            sign_b = end["sign"]
            if sign_b in ("負", "负", "-"):
                b = -b
            elif falling and not sign_b and b > 0:
                b = -b
            result.update(((a, "%"), (b, "%")))
            if basis and include_midpoints:
                result.add(((a + b) / 2, "%"))
            skip_until = end.end()
        elif not (not basis and exempt_zero_boundaries and a == 0 and _ZERO_BOUNDARY.search(text[:m.start()].rstrip())):
            result.add((a, "%"))
    return result

# 「一成」「三成五」「兩成半」「3.5成」 are tenths, i.e. percentages. 成 is also
# part of many ordinary words (成本、成長、成為、完成), so a tenth is recognised only
# when a lone numeral precedes it and a boundary or a quantity word follows.
_TENTH = re.compile(
    r"(?<![0-9.零〇一二兩三四五六七八九十百千萬亿億兆第])"
    r"(?P<num>\d+(?:\.\d+)?|[一二兩三四五六七八九十])\s*成(?P<tail>半|[一二三四五六七八九])?"
    r"(?=$|[\s，,。；;、！？!?）)」』：:／/]|以上|以下|以內|左右|上下|出頭|多|餘|至|到|或|和|與|及|的)"
)


def tenth_values(text):
    """Return percentages written as tenths (成). 減少一成 is −10%."""
    result = set()
    for m in _TENTH.finditer(text):
        base = _parse_numeral(m["num"])
        if base is None:
            continue
        value = base * 10
        if m["tail"] == "半":
            value += 5
        elif m["tail"]:
            value += _DIGIT[m["tail"]]
        if _FALL.search(text[:m.start()].rstrip()):
            value = -value
        result.add((value, "%"))
    return result


# The legacy Arabic parser must not see half of a range such as 五%-10%:
# otherwise it interprets the separator before 10 as a negative sign. Scan
# both ends here, then blank the full mixed range before the legacy scan.
_SUFFIX_NUMBER = rf"(?P<sign>{_SIGN})(?P<number>[{_CHARS}]+)\s*%"
_SUFFIX_PERCENT = re.compile(_SUFFIX_NUMBER)
_CHINESE_DIGIT = re.compile(r"[零〇一二兩三四五六七八九十百千萬亿億兆點点]")
_SUFFIX_CURRENCY = re.compile(rf"(?P<sign>{_SIGN})(?P<number>[{_CHARS}]+)\s*(?P<unit>美元|歐元|英鎊|港元|港幣|日圓|日元|人民幣|新臺幣|新台幣|加元|加幣|澳元|澳幣|瑞士法郎|瑞郎|元|USD|EUR|TWD|JPY)", re.I)
_SEPARATOR = re.compile(r"\s*(?:至|到|~|–|—|-)\s*")


def suffix_values(text, *, basis=False, exempt_zero_boundaries=True, include_midpoints=False):
    """Extract Chinese-number percent/currency suffixes without partial scans.

    Any percent range with at least one Chinese endpoint is consumed as one
    expression. Arabic-only text is left to the existing numeric parser. The
    returned scrubbed string has exactly the same length as the input so that
    unrelated legacy quantity and direction checks keep their positions.
    """
    result, spans = set(), []
    matches = list(_SUFFIX_PERCENT.finditer(text))

    def add_single(m, *, sign_is_separator=False, falling=False):
        raw, sign = m['number'], m['sign']
        n = _parse_numeral(raw)
        if n is None:
            result.add((Decimal(0), 'invalid chinese percent'))
            return None
        if sign in ('負', '负', '-') and not sign_is_separator:
            n = -n
        elif falling and not sign:
            n = -n
        elif falling and sign_is_separator:
            n = -n
        return n

    i = 0
    while i < len(matches):
        left = matches[i]
        right = matches[i + 1] if i + 1 < len(matches) else None
        separator = (text[left.end():right.start()] + right['sign']) if right else ''
        is_range = bool(right and _SEPARATOR.fullmatch(separator))
        has_chinese = bool(_CHINESE_DIGIT.search(left['number']))
        if is_range and (has_chinese or _CHINESE_DIGIT.search(right['number'])):
            falling = bool(_FALL.search(text[:left.start()].rstrip()))
            a = add_single(left, falling=falling)
            b = add_single(right, sign_is_separator=right['sign'] == '-', falling=falling)
            if a is not None and b is not None:
                result.update(((a, '%'), (b, '%')))
                if basis and include_midpoints:
                    result.add(((a + b) / 2, '%'))
            spans.append((left.start(), right.end()))
            i += 2
            continue
        if has_chinese:
            n = add_single(left, falling=bool(_FALL.search(text[:left.start()].rstrip())))
            if n is not None and not (not basis and exempt_zero_boundaries and n == 0 and _ZERO_BOUNDARY.search(text[:left.start()].rstrip())):
                result.add((n, '%'))
            spans.append((left.start(), left.end()))
        i += 1

    for m in _SUFFIX_CURRENCY.finditer(text):
        if not _CHINESE_DIGIT.search(m['number']):
            continue
        # Arabic amount with a Chinese multiplier is already handled by the
        # legacy scanner; do not consume the multiplier as a numeral.
        if re.fullmatch(r'\d+(?:\.\d+)?(?:百萬|千|萬|億|兆)', m['number']):
            continue
        # 百萬歐元 and 億歐元 can be units after an Arabic amount or
        # a unit label; they are not themselves a Chinese numeral.
        if re.fullmatch(r'[十百千萬亿億兆]+', m['number']) and re.search(r'[萬亿億兆]', m['number']):
            prefix = text[:m.start()].rstrip()
            # A scale after a numeric or symbolic operand is a unit label,
            # for example 325×g 億歐元, rather than an unsupported Chinese number.
            if re.search(r'(?:[0-9A-Za-z_\u0370-\u03ff()（）]|單位為|單位|以|每)$', prefix):
                continue
            result.add((Decimal(0), 'invalid chinese amount'))
            spans.append((m.start(), m.end()))
            continue
        n = _parse_numeral(m['number'])
        if n is None:
            result.add((Decimal(0), 'invalid chinese amount'))
        else:
            if m['sign'] in ('負', '负', '-'):
                n = -n
            elif not m['sign'] and _FALL.search(text[:m.start()].rstrip()):
                n = -n
            if not (not basis and exempt_zero_boundaries and n == 0 and _ZERO_BOUNDARY.search(text[:m.start()].rstrip())):
                result.add((n, m['unit'].lower()))
        spans.append((m.start(), m.end()))

    chars = list(text)
    for start, stop in spans:
        chars[start:stop] = ' ' * (stop - start)
    return result, ''.join(chars)
