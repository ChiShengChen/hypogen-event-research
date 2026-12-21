"""Conservative checks for gaps in the observable needed by a question.

These checks identify possible missing steps, not the truth, economic value, or
public availability of an answer. They must never turn a candidate into a reject.
"""
from __future__ import annotations

import re

# Only an explicit uppercase symbolic comparator is considered. Numeric
# thresholds, named metrics and narrative comparisons require human review.
_BOUND_SYMBOL = re.compile(r"^\s*(?:<=|>=|<|>|≤|≥|=|!=)\s*([A-Z][A-Z0-9_]*)\b")


def missing_comparison_operand(row):
    """Flag a symbolic comparison where the lookup does not mention its operand.

    A source may describe the operand without its symbolic name. In that case
    this is a review prompt, not a finding that the information is absent.
    """
    symbols = set()
    for key in ("expected", "alternative"):
        match = _BOUND_SYMBOL.match(row.get(key, ""))
        if match:
            symbols.add(match.group(1))
    source = row.get("source", "")
    return sorted(s for s in symbols if not re.search(r"(?<![A-Za-z0-9_])" + re.escape(s) + r"(?![A-Za-z0-9_])", source))


def comparison_notes(row):
    symbols = missing_comparison_operand(row)
    if not symbols:
        return []
    name = "、".join(symbols)
    return [f"「{row['question']}」的判斷需要 {name}；查核步驟未明示如何取得此變數。請確認來源是否涵蓋該變數，缺資料時暫不判定。"]
