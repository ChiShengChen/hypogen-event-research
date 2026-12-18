"""Local, auditable spelling changes before the usual event-only discovery checks."""

import re
from copy import deepcopy
from unicodedata import normalize

from . import mechanism_discovery as discovery

# Require a complete number. Never consume the leading digits of a percentage,
# a price, a decimal, a scale or a comma-grouped amount.
_END = r"(?![,，]\d{3})(?=\s*(?:$|[，,。；;、）)＋+−-]))"
_QUARTER = re.compile(
    r"(民國[1-9][0-9]{1,2}|[12][0-9]{3})\s*"
    r"(?:(?:年第?|第)([一二三四1-4])季|年?[- ]?[Qq]([1-4])"
    rf"(?:{_END}|(?=\s*[對與較及至減起的和或為])))"
)
_HOURS = ["", "一", "二", "三", "四", "五", "六", "七", "八", "九", "十", "十一"]
_SOURCE_CLOCK = re.compile(
    r"(凌晨|早上|上午|下午|晚上|晚間)(十一?|[一二三四五六七八九])(?:時起?)?"
    r"(?:至|到)(十一?|[一二三四五六七八九])時(?![半刻分零一二三四五六七八九十\d])"
)
_CLOCK = re.compile(
    r"([0-9]{1,2})\s*(時起?)?\s*(?:至|到|[-–~～])\s*([0-9]{1,2})\s*時"
    r"(?![半刻分零一二三四五六七八九十\d])"
)
_MINUTES = re.compile(
    r"分鐘數?\s*再?\s*(?:除以|[÷/／])\s*60(?:\s*換算[為成]?小時)?" + _END
)
_HALF = re.compile(r"(?<![\dA-Za-z])([A-Z])\s*[÷/／]\s*2" + _END)
_BAD_PREFIX = re.compile(
    r"(?:[\dA-Za-z.$€¥£+−負-]|民國|百分之|上午|下午|早上|凌晨|晚上|晚間)$"
)


def _quarter(match):
    year, digit, q = match.groups()
    return year, (digit or q).translate(str.maketrans("一二三四", "1234"))


def _windows(event):
    windows = {}
    for part, start, end in _SOURCE_CLOCK.findall(event):
        offset = 12 if part in {"下午", "晚上", "晚間"} else 0
        a, b = (_HOURS.index(x) + offset for x in (start, end))
        if a < b:
            windows[a, b] = (part + start, end)
    return windows


def _split_symbols(event, metric):
    # Match a complete declaration and an affirmative split at sentence start.
    # A shared suffix such as 額度 is not enough to identify the quantity.
    declaration = re.match(
        r"(?:每([年月季週日])以合約)?([\u4e00-\u9fff]{2,12})\s*([A-Z])(?=[及與，,；;])",
        metric,
    )
    if not declaration:
        return set()
    period, noun, symbol = declaration.groups()
    if period and noun == period + "額":
        noun += "度"  # e.g. 每月以合約月額 denotes the contractual 月額度
    if len(noun) < 3:
        return set()
    split = re.compile(
        r"^(?:[本當上][年月季週](?:續約|簽約|改約)時，)?原?"
        + re.escape(noun)
        + r"(?:拆成|拆為|分成|分為)(?:兩[班組段份期]|(?:上、?下|前、?後)半[年月季週日])各半(?=，|$)"
    )
    for sentence in re.split(r"[。！\n]", event):
        if split.match(sentence.strip()) and not re.search(
            r"[?？若倘擬將]|假設|假如|如果|可能|是否|預計|並非|並未|不實|未定|未必",
            sentence,
        ):
            return {symbol}
    return set()


def normalize_answer(report, answer) -> tuple[dict, list[dict]]:
    """Return a fresh answer and one edit per occurrence. Still call discovery.build."""
    discovery.Answer.model_validate(answer)
    result = (
        answer.model_dump()
        if isinstance(answer, discovery.Answer)
        else deepcopy(answer)
    )
    proposal = result["proposal"]
    edits = []
    if proposal is None:
        return result, edits

    data = discovery.context(report)
    period = data["period"].strip()
    quarter = _QUARTER.fullmatch(period)
    windows = _windows(data["event"])
    symbols = _split_symbols(data["event"], proposal["metric"])
    unit = proposal["unit"].strip()
    prefix = unit.removesuffix("小時")
    hours = unit == "小時" or (
        unit.endswith("小時")
        and prefix.isalpha()
        and "每" not in prefix
        and prefix in data["event"]
    )

    def replace(field, kind, pattern, convert):
        def edit(match):
            left = normalize("NFKC", match.string[: match.start()]).rstrip()
            if kind in ("period", "clock") and _BAD_PREFIX.search(left):
                return match[0]
            if kind == "unit" and left.endswith(("每", "/", "÷", "除以")):
                return match[0]
            # Rewriting the divisor in a / X / 2 would invert the factor.
            if kind == "half" and not left.endswith(
                ("(", ",", "=", "+", "-", "−", "上限", "下限")
            ):
                return match[0]
            after = convert(match)
            if after and after != match[0]:
                edits.append(
                    {"field": field, "kind": kind, "before": match[0], "after": after}
                )
                return after
            return match[0]

        proposal[field] = pattern.sub(edit, proposal[field])

    def clock(match):
        pair = windows.get((int(match[1]), int(match[3])))
        if pair:
            return pair[0] + (match[2] or "") + "至" + pair[1] + "時"

    for field in ("metric", "baseline"):
        if quarter:
            replace(
                field,
                "period",
                _QUARTER,
                lambda m: period if _quarter(m) == _quarter(quarter) else None,
            )
        if windows:
            replace(field, "clock", _CLOCK, clock)
        if hours:
            replace(field, "unit", _MINUTES, lambda _: "分鐘換算為小時")
    if symbols:
        replace(
            "metric",
            "half",
            _HALF,
            lambda m: f"({m[1]}的一半)" if m[1] in symbols else None,
        )
    return result, edits
