"""Conservative conflict screen for a tiny set of explicit Chinese observations.

This detects direction conflicts on the same directly adjacent metric, numeric
amount and unit. It is not semantic entailment: entity identity, time periods,
negation, indirect phrasing and unknown metrics remain outside its coverage.
"""
import re
from decimal import Decimal
from unicodedata import normalize

_SENTENCE = re.compile(r"[。！!？?\n]|(?<!\d)\.|\.(?!\d)")
_CLAUSE = re.compile(r"([；;,，])")
_CONDITIONAL = re.compile(r"若|如果|假設|假定|假如|倘")
_FACT_PREFIX = re.compile(r"^\s*(?:(?:但|惟|而|然而)\s*)?(?:實際上|事實上|實際|公告指出|公司公告|結果顯示)\s*[:：]?\s*")
_UNCERTAIN = re.compile(r"若|如果|假設|假定|倘|可能|預期|預估|預測|預計|將|是否|能否|未必|並非|不是|沒有|未|不")
_TIME = re.compile(r"(?:19|20)\d{2}|今年|去年|上季|本季|前季|本年|上年|年初|年末|第[一二三四]季|\bQ[1-4]\b", re.I)
_REVENUE = re.compile(
    r"(?<![\w\u4e00-\u9fff])(?:公司|本公司)?(?P<metric>營收|營業收入)(?:年|季)?(?P<direction>衰退|下滑|下降|減少|年減|季減|成長|增長|上升|增加|年增|季增)"
    r"(?:了|約)?\s*(?P<number>\d+(?:\.\d+)?)\s*(?P<unit>%)"
)
_PROFIT = re.compile(
    r"(?<![\w\u4e00-\u9fff])(?:公司|本公司)?(?P<direction>虧損|獲利)(?:了|約|為)?\s*(?P<number>\d+(?:\.\d+)?)\s*"
    r"(?P<unit>(?:百萬|千|萬|億)?(?:新臺幣|新台幣|美元|歐元|港元|日圓|人民幣|元))"
)
_NEGATIVE = {'衰退', '下滑', '下降', '減少', '年減', '季減', '虧損'}
_SKIP_FIELDS = {'question', 'counter_question', 'expected', 'alternative', 'update',
                'alternative_update', 'profit_flip'}


def observations(text):
    """Return narrowly anchored, unambiguous same-clause direction records."""
    text = normalize('NFKC', text)
    text = re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', text)
    out = set()
    for sentence in _SENTENCE.split(text):
        # A conditional can extend over commas and semicolons; reset only at a
        # sentence boundary or an explicit factual transition after a semicolon.
        conditional = False
        preceding = ''
        for part in _CLAUSE.split(sentence):
            if _CLAUSE.fullmatch(part):
                preceding = part
                continue
            clause = part.strip()
            if _CONDITIONAL.search(clause):
                conditional = True
                continue
            prefix = _FACT_PREFIX.match(clause)
            if conditional:
                if preceding not in (';', '；') or prefix is None:
                    continue
                conditional = False
            if prefix is not None:
                clause = clause[prefix.end():]
            if _UNCERTAIN.search(clause) or _TIME.search(clause):
                continue
            for pattern, metric in ((_REVENUE, 'revenue'), (_PROFIT, 'profit')):
                for match in pattern.finditer(clause):
                    if match.start() and clause[match.start()-1] in '不未非無没沒':
                        continue
                    direction = -1 if match['direction'] in _NEGATIVE else 1
                    out.add((metric, Decimal(match['number']), match['unit'].casefold(), direction))
    return out


def has_direction_conflict(row, evidence):
    """Flag an explicit opposite claim; uncertain comparisons require human review."""
    source = set()
    for text in evidence:
        source.update(observations(text))
    for field, text in row.items():
        if field in _SKIP_FIELDS or not isinstance(text, str):
            continue
        for metric, amount, unit, direction in observations(text):
            same = (metric, amount, unit, direction)
            opposite = (metric, amount, unit, -direction)
            if opposite in source and same not in source:
                return True
    return False
