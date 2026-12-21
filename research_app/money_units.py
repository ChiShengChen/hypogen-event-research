"""A cited amount restated in another scale: a narrow, fail-closed allowance.

A card written in Traditional Chinese restates "$14.6 billion" as 「146 億美元」.
The literal comparison of ``(value, unit)`` pairs in ``auto_questions`` rejects
that, although the figure is the cited one. This module recognises such a
restatement and replaces it by a marker before the literal comparison runs.
Nothing else about that comparison changes: an amount that is not recognised
here is judged exactly as before.

The allowance is small on purpose. Amounts in free text can be written in more
ways than a pattern can read safely, and a misread amount that is then equated
across notations becomes a false match. Three independent reviews broke wider
versions of this module. What is left accepts only what is on short allow-lists:

* The amount, in the excerpt and in the card, has one of two forms and always a
  scale: a currency symbol, a number and a scale (``US$100 million``,
  ``$1.055 billion``, ``£120 million``, ``US$100百萬``), or a number, a Chinese
  scale and a currency name (「146 億美元」, 「1.2億英鎊」).
* Only listed characters may stand directly before and after it.
* An excerpt that contains a word of direction or result anywhere (loss,
  decreased, 虧損, 減少) gives nothing, and neither does a card sentence that
  has one before the amount or in the phrase after it. Amounts of change and
  of profit or loss are therefore never restated.
* The comparison is exact, in base units, within one currency.

A bare ``$`` in the excerpt is a dollar of unstated nationality. A card that
calls it 美元 is accepted only as an *assumed* match, flagged so that the card
carries a notice, and only when nothing visible anywhere in the packet shows or
hints at another currency. The list of such hints cannot be complete; the
notice is what covers the rest. ``ASSUME_USD_FOR_BARE_DOLLAR = False`` turns the
assumption off, ``RESTATE_AMOUNTS = False`` the whole allowance.
"""
from __future__ import annotations

from fractions import Fraction
import re
from unicodedata import decomposition, normalize, numeric

RESTATE_AMOUNTS = True
ASSUME_USD_FOR_BARE_DOLLAR = True
MARK = "〔已核對金額〕"

_SYMBOL = {"us$": "USD", "nt$": "TWD", "hk$": "HKD", "ca$": "CAD", "au$": "AUD", "€": "EUR", "£": "GBP", "$": "$"}
_NAME = {
    "美元": "USD", "美金": "USD", "歐元": "EUR", "英鎊": "GBP", "新臺幣": "TWD", "新台幣": "TWD",
    "港元": "HKD", "港幣": "HKD", "加元": "CAD", "加幣": "CAD", "澳元": "AUD", "澳幣": "AUD",
    "日圓": "JPY", "瑞士法郎": "CHF", "瑞郎": "CHF", "人民幣": "CNY",
}
_SCALE = {
    "thousand": 10**3, "million": 10**6, "billion": 10**9, "trillion": 10**12,
    "mn": 10**6, "bn": 10**9, "tn": 10**12,
    "萬": 10**4, "百萬": 10**6, "億": 10**8, "兆": 10**12,
}
_NAMES = "|".join(sorted(_NAME, key=len, reverse=True))
_NUMBER = r"(?P<num>[0-9]{1,12}(?:\.[0-9]{1,6})?)"
_PREFIXED = re.compile(
    r"(?<![A-Za-z0-9$€£¥])(?P<sym>US\$|NT\$|HK\$|CA\$|AU\$|\$|€|£) ?" + _NUMBER +
    r"(?:[ -]?(?P<word>trillion|billion|million|thousand)s?(?![A-Za-z])| ?(?P<abbr>bn|mn|tn)(?![A-Za-z])"
    r"| ?(?P<cjk>百萬|億|萬|兆))"
    r"(?: ?(?P<name>美元|美金|US dollars?|USD)(?![A-Za-z]))?",
    re.I,
)
_SUFFIXED = re.compile(_NUMBER + r" ?(?P<cjk>百萬|億|萬|兆) ?(?P<name>" + _NAMES + r")")

# ---- what may stand next to an amount ------------------------------------
_OPEN = "（(「『“\"'‘:：，,。；;、≥≤<>=＝≧≦"
_CLOSE = "）)」』”\"'’，,。.；;、：:？?！!"
# Chinese characters that would join the amount: numerals are tested separately.
_JOIN_BEFORE = "點点幣币元圓圆鎊镑郎金倍半乘除加減减負负第"
_JOIN_AFTER = "點点個个戶户件台臺元圓圆角分倍半成折乘除加減减又多餘余幾几以上下內内左右許出計计平立"
# 成, 折 and 半 make a part or a multiple of the amount, except inside these words.
_PLAIN_WORD = re.compile(
    r"成長|成本|完成|達成|形成|成立|組成|構成|成為|成交|成果|成功|成熟|成員|成效|成因|造成|促成|合成|成品|成分"
    r"|折舊|折現|折讓|折算|折合|半導體|[上下前後]半年|半年度"
)
_BOUND_BEFORE = re.compile(
    r"(?:不到|未達|未滿|不足|逾|超過|低於|高於|少於|多於|至少|最多|最少|上限|下限|倍於|half\s+of|twice|times|x|\bto|[$€£][0-9.]+,?\s*(?:and|or))\s*$", re.I
)
_BAD_AFTER_EN = re.compile(
    r"\s*(?:and\s+a\s+(?:half|quarter|third)|point\b|plus\b|(?:thousand|million|billion|trillion|hundred|dozen)s?\b"
    r"|(?:k|m|mm|b|t|bn|mn|tn|mio|mln|mil|bln|bil|bio|trn|tril|cr|thsd)\b\.?"
    r"|(?:to|or|and|versus|vs)\b[^.;]{0,12}?[$€£¥0-9]"
    r"|(?:dollars?|euros?|pounds?|sterling|yen|yuan|renminbi|pesos?|rupees?|francs?"
    r"|canadian|cdn|australian|aussie|aus|hong\s?kong|singapore\w*|new\s?zealand|taiwan\w*|american|u\.s\.?)\b)",
    re.I,
)
_CODE_AFTER = re.compile(r"\s*\(?\s*[A-Z]{2,5}(?![A-Za-z])")

# ---- direction and result --------------------------------------------------
# Strong words only. Function words such as "more", "less", "used" or "off" would
# disqualify almost every excerpt; what they let through is the turning of a
# change into a level ("down US$500 million" restated as 「5 億美元」), which the
# literal comparison has never caught for English excerpts either.
_DIRECTION_EN = re.compile(
    r"(?<![A-Za-z])(?:loss(?:es)?|los(?:t|ing)|deficits?|negative|minus|decreas\w*|declin\w*|fell|fall(?:s|ing|en)?"
    r"|drop\w*|reduc\w*|lower(?:ed|ing)|outflows?|impairments?|write-?(?:downs?|offs?)|wrote|shortfall|shr[au]nk"
    r"|shrink\w*|slid|slide\w*|slip\w*|plung\w*|plummet\w*|tumbl\w*|dip(?:s|ped)|sank|sink\w*|slash\w*"
    r"|contract(?:ed|ion)|burn(?:ed|t)|increas\w*|rose|ris(?:es|ing|en)|grew|grow(?:s|n|ing|th)|gain(?:s|ed)?"
    r"|profits?|income|earnings|inflows?|widen\w*|narrow\w*|jump\w*|climb\w*|surg\w*|soar\w*|expand\w*"
    r"|expansion)(?![A-Za-z])",
    re.I,
)
_DIRECTION_ZH = re.compile(
    r"減|降|跌|衰退|虧|損|負|赤字|流出|增|升|漲|成長|獲利|盈|淨利|純益|純利|利潤|收益|賺|流入|滑|縮|擴|缺口|短少|賠|蝕"
    r"|蒸發|下修|上修|提高|减|亏|损|负|涨|获利|净利|纯益|利润|赚|缩|扩|赔|蚀|蒸发"
)
_SENTENCE_END = re.compile(r"[。；;！？!?\n]")
_PHRASE_END = re.compile(r"[，,。；;！？!?\n×＋+÷/=<>≤≥≦≧]|[-−]|時|則|才|就|即")

# ---- other currencies --------------------------------------------------------
# Any sign that a bare "$" might not be a US dollar, or that another currency is
# in play. Broad on purpose: a false hit only withholds an assumption.
_OTHER = re.compile(
    r"(?<![a-z])(?:cdn|cad|aud|aus|hkd|twd|tw|sgd|nzd|mxn|cop|hk|nt|sg|nz|mx|mex|bz|ca|au|can\.?)\s?\$"
    r"|(?<![a-z])[acsr]\$|\$[acsr](?![a-z])"
    r"|\$\s?(?:cdn|can|cad|aud|hkd|sgd|nzd|mxn|nz|hk|au|ca)(?![a-z])"
    r"|[港加澳坡星紐台臺墨]\$"
    r"|(?<![a-z])(?:canad\w*|cdn|australi\w*|aussie|aust|hong[\s-]*kong|h\.k|singapore\w*|new[\s-]+zealand|n\.z"
    r"|taiwan\w*|new[\s-]+taiwan|mexic\w*|colombia\w*|argentin\w*|chile\w*|philippine\w*|brazil\w*|jamaica\w*"
    r"|bermud\w*|brunei|namibia\w*|bahama\w*|bahamian|barbad\w*|fiji\w*|liberia\w*|belize\w*|cayman\w*|guyan\w*"
    r"|trinidad\w*|surinam\w*|zimbabwe\w*|urugua\w*|caribbean|toronto|sydney|vancouver)(?![a-z])"
    r"|(?<![a-z])(?:hk|nt|nz|sg|au|aus|ca|sing|local)[\s-]*dollars?(?![a-z])"
    r"|(?<![a-z])(?:pesos?|pesetas?|euros?|pounds?|sterling|yen|yuan|renminbi|rmb|korean\s+won|rupees?|francs?"
    r"|reais|krona|kronor|kroner?|ringgit|baht|rupiah|shekels?|dirhams?|riyals?|lira|zloty|forint|rubles?|roubles?"
    r"|loonies?|rand)(?![a-z])"
    r"|(?<![a-z])local\s+currenc(?:y|ies)(?![a-z])|(?<![a-z])not\s+(?:in\s+)?u\.?\s?s\.?\s+dollars?"
    r"|(?<![a-z])non-u\.?s\.?\s+dollars?|(?<![a-z])(?:exchange|average|fx)\s+rates?(?![a-z])"
    r"|(?<![a-z])translated\s+(?:in)?to(?![a-z])|currency(?![a-z])"
    r"|[€£¥₩₹₱₽₫₪₺円]"
    r"|加幣|加元|加拿大|加國|加国|澳幣|澳元|澳洲|澳大利亞|澳門|港幣|港元|港紙|香港|新臺幣|新台幣|臺幣|台幣|星幣|新幣|新元|坡幣"
    r"|新加坡|紐幣|紐元|紐西蘭|墨西哥|披索|比索|人民幣|歐元|英鎊|日圓|日元|日圆|韓元|韓圜|瑞士法郎|瑞郎|盧比|盧布|泰銖|令吉"
    r"|匯率|換算|非美元|當地貨幣|本地貨幣|加币|澳币|港币|新台币|台币|星币|纽币|人民币|欧元|英镑|韩元",
    re.I,
)
# ISO codes and exchange tickers, in capitals only ("cop" and "php" are also
# words) and wherever they stand: CAD500 million, 以CAD計, TSX上市.
_OTHER_CAPS = re.compile(
    r"(?<![A-Za-z])(?:CAD|CDN|AUD|HKD|TWD|NTD|SGD|NZD|MXN|COP|ARS|CLP|PHP|BRL|EUR|GBP|JPY|CNY|CNH|RMB|KRW|INR|CHF"
    r"|SEK|NOK|DKK|ZAR|JMD|TTD|UYU|XCD|VND|THB|MYR|IDR|RM|Rs"
    r"|TSX|TSXV|ASX|HKEX|HKSE|SEHK|SGX|NZX|TWSE|TPEx|BMV|LSE)(?![a-z])"
    # "C $500 million": a capital letter set off by a space. Not "A $…", which opens a sentence.
    r"|(?<![A-Za-z])[CSR] \$"
)
_INVISIBLE = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")


def _clean(text):
    """Normalise for reading. A superscript or subscript becomes ``^``, never part of a number."""
    text = "".join("^" if decomposition(ch).startswith(("<super>", "<sub>")) else ch for ch in str(text or ""))
    text = _INVISIBLE.sub("", normalize("NFKC", text)).replace("−", "-").replace("\u00a0", " ")
    return re.sub(r"(?<=[0-9]),(?=[0-9]{3}(?![0-9]))", "", text)


def names_other_currency(text):
    """True when the text shows any currency other than the US dollar, or hints at one."""
    clean = _clean(text)
    return bool(_OTHER.search(clean) or _OTHER_CAPS.search(clean))


def _numeral(ch):
    return bool(ch) and numeric(ch, None) is not None


def _before_ok(text, start):
    """Only start of text, an ordinary word or opening punctuation may precede an amount."""
    head = text[max(0, start - 16):start]
    near = head[-1:]
    loose = head.rstrip(" ")[-1:]
    for ch, spaced in ((near, False), (loose, True)):
        if not ch or ch == " ":
            continue
        if _numeral(ch) or ch in _JOIN_BEFORE:
            return False
        if "\u4e00" <= ch <= "\u9fff" or ch in _OPEN:
            continue
        if spaced and ch.isascii() and ch.isalpha():
            continue  # an English word, then a space
        return False
    return not _BOUND_BEFORE.search(head)


def _word(ch):
    """A Chinese character or an ASCII letter that is not part of a figure."""
    return bool(ch) and not _numeral(ch) and ("\u4e00" <= ch <= "\u9fff" or (ch.isascii() and ch.isalpha()))


def _after_ok(text, end):
    """Only end of text, an ordinary word or closing punctuation may follow an amount."""
    tail = text[end:end + 40]
    rest = tail.lstrip(" ")
    first = rest[:1]
    if not first:
        return True
    if _numeral(first) or first in _JOIN_AFTER:
        return False
    if first in _CLOSE or first in "（(":
        # 「US$3 億,五千萬」 goes on with the number; 「US$3 億(人民幣)」 names another currency.
        inside = rest[1:].lstrip(" ")
        if _numeral(inside[:1]) and first in "，,。.、：:":
            return False
        return not (first in "（(" and re.match(r"(?:" + _NAMES + r")(?!\s*[0-9])", inside)
                    and not re.match(r"美元|美金|USD", inside))
    if first in "×*":
        # 「10.55 億美元×稅後資金成本」 multiplies by a named quantity; 「5 億美元 × 3」 states another figure.
        return _word(rest[1:].lstrip(" ")[:1])
    if "\u4e00" <= first <= "\u9fff":
        # 「5 億美元的兩倍」: nothing that makes a multiple or a part of the amount.
        window = _PLAIN_WORD.sub("", rest[:8])[:6]
        return not (any(_numeral(ch) for ch in window) or re.search("[倍半成折]|分之", window)
                    or re.match(r"(?:" + _NAMES + r"|台幣|臺幣|韓元|韓圜|新幣|星幣|紐幣|新元|港紙)", rest))
    if first.isascii() and first.isalpha() and tail[:1] == " ":
        return not (_BAD_AFTER_EN.match(tail) or _CODE_AFTER.match(tail))
    return False


def amounts(text, *, card):
    """Return ``(start, end, amount, code)`` for each plainly written amount in cleaned text.

    ``code`` is an ISO currency code, or ``"$"`` for a bare dollar sign. An
    amount that is not written plainly, does not stand alone, or (in a card)
    sits beside a word of direction or result is left out.
    """
    found, read = [], []
    for pattern in (_PREFIXED, _SUFFIXED):
        for m in pattern.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in read):
                continue  # inside an amount already read from its symbol
            read.append((m.start(), m.end()))
            if not _before_ok(text, m.start()) or not _after_ok(text, m.end()):
                continue
            if text[:m.start()].rstrip(" ")[-1:] in ("(", "（") and text[m.end():].lstrip(" ")[:1] in (")", "）"):
                continue  # (US$500 million): negative in accounts, an aside elsewhere
            groups = m.groupdict()
            scale = (groups.get("word") or groups.get("abbr") or groups["cjk"]).lower()
            if "sym" in groups:
                code = _SYMBOL[groups["sym"].lower()]
                if groups["name"]:
                    if code not in ("$", "USD"):
                        continue  # €5億美元 names two currencies
                    code = "USD"
            else:
                code = _NAME[groups["name"]]
            if card:
                # From the start of the sentence to the amount, and the phrase after it.
                starts = [b.end() for b in _SENTENCE_END.finditer(text, max(0, m.start() - 200), m.start())]
                before = text[(starts[-1] if starts else max(0, m.start() - 200)):m.start()]
                stop = _PHRASE_END.search(text, m.end(), m.end() + 60)
                after = text[m.end():(stop.start() if stop else m.end() + 60)]
                if any(d.search(part) for d in (_DIRECTION_ZH, _DIRECTION_EN) for part in (before, after)):
                    continue
            found.append((m.start(), m.end(), Fraction(groups["num"]) * _SCALE[scale], code))
    return sorted(found)


class Restatements:
    """Amounts in a card that restate, in another scale, an amount in its cited excerpts."""

    def __init__(self, cited_rows, data, card_row):
        self.assumed = False
        self.exact, self.bare = set(), set()
        if not RESTATE_AMOUNTS:
            return
        for row in cited_rows:
            quote = _clean(row.get("quote"))
            if _DIRECTION_EN.search(quote) or _DIRECTION_ZH.search(quote):
                continue  # an excerpt about a change or a result gives nothing
            for _, _, amount, code in amounts(quote, card=False):
                if code == "$":
                    self.bare.add(amount)
                else:
                    self.exact.add((amount, code))
        if not (self.exact or self.bare):
            return
        # Everything a reader of the packet can see decides whether "$" may be
        # taken as US dollars, cited or not.
        visible = [data.get("event_text"), *(r.get("quote") for r in data.get("evidence", ())),
                   *(str(c.get("label", "")) + " " + str(c.get("value", ""))
                     for c in data.get("finance", {}).get("calculations", ()))]
        declared = any(str(r.get("currency") or "").strip().upper() not in ("", "USD") for r in data.get("evidence", ()))
        card = " ".join(v for v in card_row.values() if isinstance(v, str))
        self.may_assume = (ASSUME_USD_FOR_BARE_DOLLAR and not declared
                           and not any(names_other_currency(t) for t in (*visible, card)))

    def remove(self, text):
        """Return the card field with every supported restatement replaced by a marker."""
        if not (self.exact or self.bare):
            return text
        clean = _clean(text)
        out, last = [], 0
        for start, end, amount, code in amounts(clean, card=True):
            if (amount, code) in self.exact:
                pass
            elif code == "USD" and amount in self.bare and self.may_assume:
                self.assumed = True
            else:
                continue  # also a bare "$" in the card: it must name its currency
            out.append(clean[last:start] + MARK)
            last = end
        return "".join(out) + clean[last:] if out else text
