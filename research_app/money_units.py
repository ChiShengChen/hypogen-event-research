"""Exact scale-equivalent matching of monetary amounts.

A card written in Traditional Chinese restates "$14.6 billion" as 「146 億美元」.
Both name the same amount in different scale units, so a literal comparison of
``(value, unit)`` pairs rejects a correctly cited figure. This module compares
amounts in base currency units with exact rational arithmetic.

It never rounds, never converts between currencies and never judges whether a
figure is relevant. A bare ``$`` is a dollar of unstated nationality:

* If the cited excerpt itself says US dollars (``US$``, ``USD``, "U.S. dollars",
  美元), or its evidence row declares ``currency: "USD"``, the amount is USD.
* Otherwise a card that writes 美元 for a bare ``$`` amount is accepted only as
  an *assumed* match, reported separately so the caller can show a notice, and
  only when nothing visible names another dollar currency. Set
  ``ASSUME_USD_FOR_BARE_DOLLAR = False`` to require explicit USD context.
"""
from __future__ import annotations

from fractions import Fraction
import re

ASSUME_USD_FOR_BARE_DOLLAR = True

_SCALE = {
    "": 1,
    "千": 10**3, "萬": 10**4, "百萬": 10**6, "億": 10**8, "兆": 10**12,
    "million": 10**6, "billion": 10**9,
}
# Tokens as they appear, lower-cased, in the units returned by
# ``auto_questions.quantities``. "$", "¥" and "元" stay ambiguous on purpose.
_CODE = {
    "us$": "USD", "usd": "USD", "美元": "USD",
    "eur": "EUR", "€": "EUR", "歐元": "EUR",
    "gbp": "GBP", "£": "GBP", "英鎊": "GBP",
    "twd": "TWD", "nt$": "TWD", "新臺幣": "TWD", "新台幣": "TWD",
    "jpy": "JPY", "日圓": "JPY", "日元": "JPY",
    "hk$": "HKD", "hkd": "HKD", "港元": "HKD", "港幣": "HKD",
    "c$": "CAD", "ca$": "CAD", "cad": "CAD", "加元": "CAD", "加幣": "CAD",
    "a$": "AUD", "au$": "AUD", "aud": "AUD", "澳元": "AUD", "澳幣": "AUD",
    "chf": "CHF", "瑞士法郎": "CHF", "瑞郎": "CHF",
    "人民幣": "CNY",
    "$": "$", "¥": "¥", "元": "元",
}
_DOLLARS = ("USD", "CAD", "AUD", "HKD", "TWD")
_TOKENS = "|".join(sorted(map(re.escape, _CODE), key=len, reverse=True))
_PREFIXED = re.compile(rf"^(?P<cur>{_TOKENS})\s*(?P<scale>million|billion|億|萬)?$")
_SUFFIXED = re.compile(rf"^(?P<scale>百萬|億|萬|千|兆|billion|million)?\s*(?P<cur>{_TOKENS})$")

_USD_MARK = re.compile(
    r"US\$|\bUSD\b|\bU\.\s?S\.\s*dollars?|\bUS\s+dollars?|\bUnited\s+States\s+dollars?|美元|美金", re.I
)
_OTHER_DOLLAR = re.compile(
    r"(?<![A-Za-z])(?:CDN|CA|AU|HK|NT|SG|NZ|MX|C|A|S|R)\$"
    r"|\b(?:CAD|AUD|HKD|TWD|SGD|NZD|BRL|MXN)\b"
    r"|\b(?:Canadian|Australian|Hong\s+Kong|Singapore|New\s+Zealand|New\s+Taiwan|Taiwan)\s+dollars?"
    r"|加幣|加元|加拿大元|澳幣|澳元|港幣|港元|新臺幣|新台幣|臺幣|台幣|星幣|新加坡元|紐幣|紐元",
    re.I,
)


def money_key(value, unit):
    """Return ``(amount in base units, currency token)`` or None if not money."""
    text = re.sub(r"\s+", "", str(unit).lower())
    match = _PREFIXED.match(text) or _SUFFIXED.match(text)
    if not match:
        return None
    try:
        amount = Fraction(value) * _SCALE[match["scale"] or ""]
    except (TypeError, ValueError):
        return None
    return amount, _CODE[match["cur"]]


def row_context(row):
    """Currency that a bare ``$`` in this evidence row is known to mean, if any."""
    declared = str(row.get("currency") or "").strip().upper()
    if declared:
        return declared
    quote = str(row.get("quote") or "")
    if _OTHER_DOLLAR.search(quote):
        return "other"
    return "USD" if _USD_MARK.search(quote) else None


def names_other_dollar(text):
    """True when visible text names a dollar currency other than the US dollar."""
    return bool(_OTHER_DOLLAR.search(str(text or "")))


def reconcile(unsupported, basis_rows, *, other_dollar_visible=False):
    """Resolve candidate amounts that lack a literal match.

    ``unsupported`` holds candidate ``(value, unit)`` pairs. ``basis_rows`` is an
    iterable of ``(quantities, context)`` for each cited excerpt, where context is
    the result of :func:`row_context`. Returns ``(still_unsupported, assumed)``;
    ``assumed`` lists candidate pairs accepted only by assuming a bare ``$`` is USD.
    """
    exact = set()
    for numbers, context in basis_rows:
        for value, unit in numbers:
            key = money_key(value, unit)
            if key is None:
                continue
            amount, code = key
            if code == "$" and context and context != "other":
                code = context
            exact.add((amount, code))
    remaining, assumed = set(), []
    for value, unit in unsupported:
        key = money_key(value, unit)
        if key is None:
            remaining.add((value, unit))
            continue
        amount, code = key
        if (amount, code) in exact:
            continue
        if code == "$" and any((amount, dollar) in exact for dollar in _DOLLARS):
            # A bare "$" in the card restating an identified dollar amount.
            continue
        if (
            code == "USD"
            and (amount, "$") in exact
            and ASSUME_USD_FOR_BARE_DOLLAR
            and not other_dollar_visible
        ):
            assumed.append((value, unit))
            continue
        remaining.add((value, unit))
    return remaining, assumed
