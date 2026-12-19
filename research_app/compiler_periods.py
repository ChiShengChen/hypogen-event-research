"""Verify complete calendar windows in compiler fields against explicit event text.

Only the versioned plan receives a canonical label. Neither dates, individual
digits nor user-supplied quantities are added to the set of supported facts.
"""

import calendar
import re
from dataclasses import dataclass

from .earnings import EarningsError

_NUM = str.maketrans("〇零一二三四五六七八九", "00123456789")
_Y = r"[12一二][〇零一二三四五六七八九0-9]{3}"
_Q = r"[一二三四1-4]"
_PER = rf"(?P<year>{_Y})(?:年第?(?P<quarter>{_Q})季|[Qq](?P<q>[1-4]))"
_ANCHOR = re.compile(rf"(?<![A-Za-z0-9〇零一二三四五六七八九]){_PER}")
_OTHER = re.compile(
    rf"(?:與|和|及|對照|相較|較|比|對比)"
    rf"(?P<label>(?:去年|上年)同[期季]|上(?:一)?季|前一季|(?:(?P<year>{_Y})年)?第?(?P<quarter>{_Q})季)"
)
_FISCAL = re.compile(
    r"會計年|會計季|財年|財季|財務年度|非曆|非日曆|民國|FY\s*\d|[45][ -]?[45][ -]?[45]週",
    re.IGNORECASE,
)
_UNCERTAIN = re.compile(
    r"不含|不比|不與|不採|尚未|取消|未定|改為|假設|預估|可能|並非|不是|非與|若|否|[?？]"
)
_BAD = re.compile(
    r"編號|型號|料號|代碼|帳號|日期未定|代號|品號|價格|金額|統編|訂單號|[A-Za-z0-9%％.$+－−-]"
)
_NUMERIC_DATE = re.compile(r"[0-9０-９]+(?:年|月|日|[Qq][1-4])")


@dataclass(frozen=True)
class Quarter:
    year: int
    q: int

    def span(self, year=True):
        first = self.q * 3 - 2
        last = first + 2
        days = calendar.monthrange(self.year, last)[1]
        return (f"{self.year}年" if year else "") + f"{first}月1日至{last}月{days}日"

    def short(self):
        return f"{self.year}Q{self.q}"

    def names(self):
        return [
            self.span(),
            self.short(),
            f"{self.year}年第{self.q}季",
            f"{self.year}年第{'一二三四'[self.q - 1]}季",
        ]


def _quarter(match):
    return Quarter(
        int(match["year"].translate(_NUM)),
        int((match["quarter"] or match["q"]).translate(_NUM)),
    )


def _anchor(context):
    period = re.fullmatch(_PER, context["period"].strip())
    event = context["event"]
    if not period or _FISCAL.search(event):
        return None
    current = _quarter(period)
    found = []
    for sentence in re.split(r"[。；;\n！!]", event):
        for anchor in _ANCHOR.finditer(sentence):
            if _quarter(anchor) != current:
                continue
            prefix = sentence[: anchor.start()].rsplit("，", 1)[-1]
            if _UNCERTAIN.search(sentence) or _BAD.search(prefix[-6:]):
                return None
            rest = sentence[anchor.end() :]
            other = _OTHER.search(rest)
            if (
                not other
                or other.start() > 36
                or re.search(
                    r"[，,、]|第?[一二三四1-4]季|同[期季]|上季|不|未|非",
                    rest[: other.start()],
                )
            ):
                continue
            if _OTHER.search(rest[other.end() :]) or re.match(
                r"[0-9%％倍元件年季]|度?編號", rest[other.end() :]
            ):
                return None
            if other["quarter"]:
                prior = Quarter(
                    int(other["year"].translate(_NUM))
                    if other["year"]
                    else current.year,
                    int(other["quarter"].translate(_NUM)),
                )
            elif other["label"].endswith(("同期", "同季")):
                prior = Quarter(current.year - 1, current.q)
            else:
                prior = (
                    Quarter(current.year - 1, 4)
                    if current.q == 1
                    else Quarter(current.year, current.q - 1)
                )
            if (prior.year, prior.q) >= (current.year, current.q):
                return None
            quote = sentence[anchor.start() : anchor.end() + other.end()]
            found.append((current, prior, quote))
    if len(found) != 1 or event.count(found[0][2]) != 1:
        return None
    return found[0]


def _replace(text, options, field, quote):
    for name, label in sorted(options.items(), key=lambda x: -len(x[0])):
        if name not in text:
            continue
        left, _, right = text.partition(name)
        if field == "window":
            if left not in ("", "自", "從", "於", "按", "依"):
                continue
        elif left and not (
            left.startswith("以") and len(left) <= 15 and not _BAD.search(left)
        ):
            continue
        if right and (
            not re.match(r"[，,。；;、\u3400-\u9fff]", right)
            or re.match(
                r"[元角圓倍件台股噸年季月號型版點]|編號|代碼|美元|人民幣|日圓|日幣|新台幣|新臺幣|公斤|百分",
                right,
            )
        ):
            continue
        if _NUMERIC_DATE.search(left + right):
            continue
        return left + label + right, {
            "field": field,
            "before": name,
            "after": label,
            "quote": quote,
        }
    return text, None


def normalize(context, window, baseline):
    """Accept only whole supported spans in their intended field, never fragments."""
    if not _NUMERIC_DATE.search(window + baseline):
        return window, baseline, []
    anchor = _anchor(context)
    if not anchor:
        return window, baseline, []
    current, prior, quote = anchor
    comparative = (
        "去年同季"
        if prior.q == current.q and prior.year == current.year - 1
        else (
            "上季"
            if (current.year - prior.year) * 4 + current.q - prior.q == 1
            else None
        )
    )
    if not comparative:
        return window, baseline, []
    options = {name: "本季" for name in current.names()}
    for join in ("及", "與", "和"):
        full = current.span() + join + prior.span()
        options[full] = "本季及" + comparative
        if prior.year == current.year:
            options[current.span() + join + prior.span(False)] = "本季及" + comparative
        elif prior.q == current.q:
            options[f"{current.year}年{join}{prior.year}年各" + current.span(False)] = (
                "本季及" + comparative
            )
    text, win = _replace(window, options, "window", quote)
    base, ref = _replace(
        baseline, dict.fromkeys(prior.names(), comparative), "baseline", quote
    )
    if not any((win, ref)):
        return window, baseline, []
    if _NUMERIC_DATE.search(text + base):
        raise EarningsError("日期範圍與本期或比較期不一致，請核對原文與完整季界。")
    return text, base, [x for x in (win, ref) if x]
