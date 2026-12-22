"""Check a finished card's figures and citations against its packet.

Native-first use: a model writes the whole card freely, then this module lists
what the packet does not support. It is advisory. It never rejects or edits a
card, so it can afford to read more notations than the numeric screen in
``auto_questions`` does, and it says what it could not trace instead of guessing.

Each finding is one of

* ``figure``: the value is not in the packet, not a restatement in another
  scale, and not a sum, difference, ratio or percentage change of two packet
  figures.
* ``derived``: the value equals such a calculation, or the midpoint of a range.
  The finding names one matching pair and the direction of a change; with many figures a match can be a coincidence.
* ``citation``: an evidence id that the packet does not have.
* ``quotation``: quoted English text that no excerpt contains.

It does not check that a figure is attached to the right metric, period or
direction. That needs a reader.
"""
from __future__ import annotations

from itertools import permutations
import re
from unicodedata import normalize

FIELDS = ("question", "mechanism", "rival", "expected", "alternative", "check")
_SCALES = {"trillion": 1e12, "billion": 1e9, "million": 1e6, "thousand": 1e3, "bn": 1e9, "mn": 1e6, "tn": 1e12,
           "b": 1e9, "m": 1e6, "k": 1e3, "兆": 1e12, "億": 1e8, "千萬": 1e7, "十億": 1e9, "百萬": 1e6, "萬": 1e4, "千": 1e3}
_CURRENCY = r"(?:US\$|NT\$|HK\$|CA\$|C\$|A\$|[$€£¥]|USD|EUR|GBP)"
_NAME = r"(?:美元|美金|歐元|英鎊|加元|日圓|港元|人民幣|新臺幣|新台幣|元|dollars?|USD|EUR|GBP)"
_SCALE = r"(?:trillion|billion|million|thousand|bn|mn|tn|[BMK](?![A-Za-z])|兆|十億|億|千萬|百萬|萬|千(?!分))"
_CLOSED = r"(?:\)(?=\s?" + _SCALE + "))?"  # "($27) million", a loss as accountants write it
_FIGURE = re.compile(
    r"(?<![A-Za-z0-9.,/\-])(?P<cur>" + _CURRENCY + r")?\s?(?P<sign>[-+])?(?P<num>\d+(?:\.\d+)?)" + _CLOSED + r"\s?-?"
    r"(?P<scale>" + _SCALE + r")?\s?"
    r"(?P<unit>個百分點|百分點|個基點|基點|percentage\s+points?|basis\s+points?|bps|%|percent|倍|times|x(?![A-Za-z])|"
    + _NAME + r")?", re.I)
# Links and filing forms (10-K, 8-K, 20-F) are not figures.
_NOISE = re.compile(r"https?://[^\s）)，。；」]+|(?<![0-9A-Za-z])(?:10|8|6|20|40)-?[KQF](?:/A)?(?![A-Za-z0-9])")
_CALENDAR = re.compile(r"\s*(?:年|月|日|季|週|周|天|個月|小時|Q[1-4]|H[12]|分鐘|days?|weeks?|months?|years?|quarters?|hours?)", re.I)
# A table prints its scale once, in the heading: "(in millions)", 「（千美元）」, 「（截至 6 月 30 日，千美元）」, 「單位：百萬元」.
_TABLE = re.compile(r"in (thousand|million|billion)s|(?:\((?:[^()]{0,40}[,、;])?|單位[為是:]?)\s*(十億|百萬|億|萬|千)[^\d\s(),、;]{0,5}(?=[\s),、;]|$)", re.I)
_BARE = re.compile(r"(?<![A-Za-z0-9.,/\-])\d+(?:\.\d+)?(?![\d%])")
_EVIDENCE_ID = re.compile(r"(?<![A-Za-z0-9])E(\d{1,2})(?![A-Za-z0-9])")
_QUOTED = re.compile(r"[「『“\"]([A-Za-z][^「」『』“”\"]{14,}?)[」』”\"]")


def _text(value):
    value = normalize("NFKC", str(value or "")).replace("−", "-").replace("–", "-").replace("—", "-")
    return re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", value)


def figures(text):
    """Return figures with a unit, currency or scale as ``(shown, value, kind)``; dates and counts are skipped."""
    clean, out = _NOISE.sub(" ", _text(text)), []
    for m in _FIGURE.finditer(clean):
        unit, scale = (m["unit"] or "").lower(), (m["scale"] or "").lower()
        if not (m["cur"] or unit or scale) or (not m["cur"] and not unit and _CALENDAR.match(clean, m.end())):
            continue
        value = float(m["num"]) * _SCALES.get(scale, 1)
        if "基點" in unit or "basis" in unit or unit == "bps":
            kind, value = "%", value / 100
        elif "點" in unit or "point" in unit or unit in ("%", "percent"):
            kind = "%"
        elif unit in ("倍", "times", "x"):
            kind = "x"
        else:
            kind = "amount"
        if value:
            places = len(m["num"].partition(".")[2])
            step = 10 ** -places * _SCALES.get(scale, 1) * (0.01 if "基點" in unit or "basis" in unit or unit == "bps" else 1)
            out.append((m.group(0).strip(), value, kind, step))
    return out


def table_scale(text):
    """The scale a table heading gives to the bare numbers below it, or ``None``."""
    heading = _TABLE.search(_text(text))
    return _SCALES[(heading[1] or heading[2]).lower()] if heading else None


def _same(a, b, step):
    """Equal at the precision the card shows."""
    return abs(a - b) <= max(step * 0.500001, abs(b) * 1e-9)


def _fmt(shown):
    return re.sub(r"\s+", " ", shown)


def _derivation(value, kind, step, known):
    """Name one calculation that gives ``value``. Pairs inside one excerpt (this period
    against the prior one) come before pairs across excerpts."""
    pairs = sorted(permutations(known, 2), key=lambda p: p[0][3] != p[1][3])
    for (sa, a, ka, ra), (sb, b, kb, rb) in pairs:
        if ka != kb or min(a, b) <= 0:
            continue
        left, right = f"{_fmt(sa)}（{ra}）", f"{_fmt(sb)}（{rb}）"
        if ka == kind and ra == rb and _same(value, (a + b) / 2, step):
            return f"{left} 與 {right} 的中點"
        if ka == "%" and kind == "%" and a > b and _same(value, a - b, step):
            return f"{left} - {right}"
        if ka != "amount":
            continue
        if kind == "amount" and min(a, b) > step:
            if a > b and _same(value, a - b, step):
                return f"{left} - {right}"
            if _same(value, a + b, step):
                return f"{left} + {right}"
        elif kind == "%" and max(a, b) / min(a, b) < 1e4:
            if _same(value, abs(a / b - 1) * 100, step):
                return f"由 {right} 變為 {left}，即{'增加' if a > b else '減少'}"
            if a < b and _same(value, a / b * 100, step):
                return f"{left} ÷ {right}"
        elif kind == "x" and _same(value, a / b, step):
            return f"{left} ÷ {right}"
    return None


def check(card, packet, fields=FIELDS):
    """List findings for a card, in field order; the same figure is reported once per field."""
    rows = packet.get("evidence") or []
    named = [("標題", packet.get("event_text")), *((str(r.get("id")), r.get("quote")) for r in rows)]
    texts = [t for _, t in named]
    known = [(s, v, k, name) for name, t in named for s, v, k, _ in figures(t)]
    known += [(n, float(n) * scale, "amount", name) for name, t in named if (scale := table_scale(t)) for n in _BARE.findall(_text(t)) if float(n)]
    for c in packet.get("finance", {}).get("calculations", ()):
        known += [(s, v, k, "試算") for s, v, k, _ in figures(" ".join(str(x) for x in c.values()))]
    ids = {str(r.get("id")) for r in rows}
    haystack = re.sub(r"\W+", " ", " ".join(_text(t) for t in texts)).lower()
    out = []
    for field in fields:
        text, seen = card.get(field) or "", set()
        for shown, value, kind, step in figures(text):
            if (value, kind) in seen or any(k == kind and _same(value, v, step) for _, v, k, _ in known):
                continue
            seen.add((value, kind))
            how = _derivation(value, kind, step, known)
            out.append({"field": field, "kind": "derived" if how else "figure", "text": _fmt(shown),
                        **({"matches": how} if how else {})})
        for n in dict.fromkeys(_EVIDENCE_ID.findall(text)):
            if "E" + n not in ids:
                out.append({"field": field, "kind": "citation", "text": "E" + n})
        for q in _QUOTED.findall(_text(text)):
            if re.search(r"[\u4e00-\u9fff]", q):
                continue  # a Chinese phrase that opens with a name, not a quotation from an English source
            if re.sub(r"\W+", " ", q).strip().lower() not in haystack:
                out.append({"field": field, "kind": "quotation", "text": q[:120]})
    return out


_SAY = {
    "figure": "「{text}」在提供資料中找不到，也不是兩個已揭露數字的簡單計算。若是自訂門檻，請標明為自訂；若是事實，請改正或刪除。",
    "derived": "「{text}」不是揭露數字，可能的算法：{matches}。請確認指標、期間與增減方向正確，並標明為計算值。",
    "citation": "資料中沒有 {text}。請改正引用。",
    "quotation": "引號內的「{text}」與原文不符。請改用原文或去掉引號。",
}


def report(findings):
    """Findings as instructions for the revising model."""
    return [f"[{f['field']}] " + _SAY[f["kind"]].format(**f) for f in findings]
