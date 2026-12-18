"""Conservative spelling changes for calendar quarters in a P4 proposal."""

import re
from copy import deepcopy
from unicodedata import normalize

_QUARTER = re.compile(r"([12][0-9]{3})(?:Q([1-4一二三四])|年第?([1-4一二三四])季)")
_DIGITS = str.maketrans("一二三四", "1234")

# A date may directly modify Chinese prose. Keep identifiers, quantities and
# other calendars out, including when a space separates a number from its unit.
_LEFT = re.compile(r"(?:^|[(:;。、「『,自從於以按依在為至到與和及或較比對同取用距])$")
_INTEGER_COMMA = re.compile(r"(?<![Q.\d])\d+,$")
_LABEL = re.compile(
    r"(?:型號|機型|代號|代碼|編號|料號|序號|貨號|款式|民國|財年|會計年度|百分之|金額|價格|FY|SKU|ID)"
    r"[\s為是用取在(:「『]*$",
    re.IGNORECASE,
)
_RIGHT = re.compile(r"(?:$|[,;。)、」』:]|[\u3400-\u9fff])")
_UNSAFE = re.compile(
    r"[零〇一二三四五六七八九十百千萬億兆點元圓塊角倍折厘個件台噸箱股張月號型款版]"
    r"|[年季](?![增減])|成(?!本)|分(?!店)|基點|(?:[美港日歐英澳韓加臺]|新[台臺]|人民)[元金幣圓鎊]"
    r"|公斤|公噸|代號|代碼|編號|系列|機型"
)

# 今年增加 and 本季減少 do not specify the comparison period.
_YEAR = re.compile(
    r"(?:去年|上年|前一年)同[期季]|(?<![相共不])同比(?!例)|(?<![今去本上前全半每逐當\d])年[增減]"
    r"|(?<![a-z0-9_])yoy(?![a-z0-9_])",
    re.IGNORECASE,
)
_PREVIOUS = re.compile(
    r"(?<!上)上(?:一)?季|前一季|(?<![今本每逐當單上一二三四\d])季[增減]"
    r"|(?<![a-z0-9_])qoq(?![a-z0-9_])",
    re.IGNORECASE,
)
_UNCERTAIN = re.compile(
    r"[?？若否非無]|假設|可能|未提供|未披露|未比較|未列|[不未][含比與較]"
)


def _index(match):
    year, q, digit = match.groups()
    return int(year) * 4 + int((q or digit).translate(_DIGITS))


def _standalone(match):
    left = normalize("NFKC", match.string[: match.start()]).rstrip()
    right = normalize("NFKC", match.string[match.end() :]).lstrip()
    if right.startswith(","):
        following = right[1:].lstrip()
        if following[:1].isdigit() and not _QUARTER.match(following):
            return False
    return (
        _LEFT.search(left)
        and not _INTEGER_COMMA.search(left)
        and not _LABEL.search(left)
        and _RIGHT.match(right)
        and not _UNSAFE.match(right)
    )


def rewrite(context, proposal) -> tuple[dict, list[dict]]:
    """Copy the proposal and log each supported replacement in reading order."""
    result, edits = deepcopy(proposal), []
    period = context.get("period")
    quarter = isinstance(period, str) and _QUARTER.fullmatch(period)
    if not quarter:
        return result, edits

    current = _index(quarter)
    names = {current: period}
    event = context.get("event")
    if isinstance(event, str):
        for clause in re.split(r"[。；;，,\n]", event):
            if _UNCERTAIN.search(clause):
                continue
            if _YEAR.search(clause):
                names[current - 4] = "去年同季"
            if _PREVIOUS.search(clause):
                names[current - 1] = "上季"

    def replace(match):
        before = match[0]
        after = names.get(_index(match))
        if not after or after == before or not _standalone(match):
            return before
        edits.append(
            {"field": field, "kind": "period", "before": before, "after": after}
        )
        return after

    for field in ("metric", "baseline"):
        if isinstance(result.get(field), str):
            result[field] = _QUARTER.sub(replace, result[field])
    return result, edits
