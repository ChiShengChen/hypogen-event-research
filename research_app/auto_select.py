"""V18.1. Conservative comparison of checks and deterministic, tied research priorities.

A score is a transparent screening heuristic. It does not estimate probability,
expected return or the value of information. Free-text contrasts remain provisional.
"""
from __future__ import annotations

from decimal import Decimal
import re
from unicodedata import normalize

from .competing import COMPARATORS


_OP = {"gt": ">", "ge": ">=", "eq": "=", "ne": "!=", "lt": "<", "le": "<="}
_SIGNS = {normalize("NFKC", word): _OP[op] for op, words in COMPARATORS.items() for word in words}
_SIGNS.update({"未高於": "<=", "未超過": "<=", "未達": "<", "未低於": ">=", "不大於": "<=",
               "不小於": ">=", "多於": ">", "至多": "<=", "高過": ">", "==": "="})
_SIGN = re.compile("|".join(map(re.escape, sorted(_SIGNS, key=len, reverse=True))))
_BOUND = re.compile(r"(>=|<=|!=|=|>|<)([+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)|零)([%a-z\u4e00-\u9fff$¥€£]*)$")
# Only infer disjointness from *simple* one-dimensional comparisons. Do not assume
# that a change in one currency or measuring unit is comparable to another.
_DIRECTIONS = {
    "上升": ">", "增加": ">", "提高": ">", "上漲": ">", "成長": ">",
    "下降": "<", "減少": "<", "降低": "<", "下跌": "<", "下滑": "<",
    "持平": "=", "不變": "=", "持平或下滑": "<=", "持平或下降": "<=",
    "持平或增加": ">=", "持平或上升": ">=", "未上升": "<=", "未下降": ">=",
    "不增加": "<=", "不減少": ">=", "不上升": "<=", "不下降": ">=",
}
_MOVE = re.compile(r"(.*?)(" + "|".join(sorted(_DIRECTIONS, key=len, reverse=True)) + r")$")
_MISSING = re.compile(r"^(?:未(?:披露|揭露|公布|公告|公開)|無(?:資料|法查證)|查無資料|沒有資料|未知|不詳|待查)$")
_ALIASES = (("營業利益", "營益"), ("營業利潤", "營益"), ("營業收入", "營收"),
            ("毛利百分比", "毛利率"), ("每股盈餘", "eps"), ("每股收益", "eps"))


def _key(text):
    """Ignore prose punctuation, retaining directional operators, units and decimal points."""
    s = normalize("NFKC", text).casefold().replace("−", "-")
    s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = _SIGN.sub(lambda m: _SIGNS[m[0]], s)
    s = re.sub(r"\.(?!\d)|!(?!=)", "", s)
    return re.sub(r"[^\w.$¥€£%<>!=+\-/]", "", s)


def _metric(text):
    s = _key(text)
    for old, new in _ALIASES:
        s = s.replace(old, new)
    return s


_UNITS = {"個百分點": "pp", "百分點": "pp", "基點": "bp", "bps": "bp",
          "美元": "usd", "新台幣": "twd", "人民幣": "cny", "歐元": "eur"}


def _bound(s):
    match = _BOUND.search(s)
    if not match or re.search(r"[=<>!]|及|且|或|和|以及|並|不$|未$", s[:match.start()]):
        return None
    sign, threshold, unit = match.groups()
    # Only interpret plain values or familiar unit symbols. A result followed by
    # explanatory prose should remain a lower-confidence text comparison.
    if unit and not re.fullmatch(
        r"%|百分點|個百分點|基點|pp|bps?|[十百千萬億兆]*(?:[元台臺件戶人張筆噸股家套倍]|美元|歐元|日圓|新台幣|人民幣|港元)|[¥€£$]|usd|twd|eur|cny",
        unit,
    ):
        return None
    return sign, Decimal("0" if threshold == "零" else threshold), _UNITS.get(unit, unit)


def _accepts(op, n, t):
    return {">": n > t, ">=": n >= t, "<": n < t, "<=": n <= t, "=": n == t, "!=": n != t}[op]


def _overlap(a, b):
    x, t, _ = a
    y, u, _ = b
    if x == "=":
        return _accepts(y, t, u)
    if y == "=":
        return _accepts(x, u, t)
    if "!=" in (x, y) or x[0] == y[0]:
        return True
    if x[0] == "<":
        x, t, y, u = y, u, x, t
    return t < u or (t == u and x == ">=" and y == "<=")


def _contrast(a, b):
    """Return (credit, problem) for expected outcomes of the same observable."""
    if _MISSING.fullmatch(a) or _MISSING.fullmatch(b):
        return 0, "缺少揭露不能當作反證"
    left, right = _bound(a), _bound(b)
    if left and right:
        prefix_a, prefix_b = (_metric(s[:_BOUND.search(s).start()]) for s in (a, b))
        if prefix_a and prefix_b and prefix_a != prefix_b:
            # Different labels may indicate different scopes. Boundaries on different
            # variables do not establish exclusion even when the signs are opposed.
            return 4, None
        if left[2] != right[2]:
            return 0, "兩個數值條件沒有相同單位，須先核對口徑"
    else:
        ma, mb = _MOVE.fullmatch(a), _MOVE.fullmatch(b)
        if not ma or not mb or ma[1] != mb[1] or re.search(r"不|未|無|非|且|或|並", ma[1] or ""):
            return 4, None
        left, right = (_DIRECTIONS[ma[2]], 0, ""), (_DIRECTIONS[mb[2]], 0, "")
    if _overlap(left, right):
        return 0, "同一觀察可同時滿足兩個條件，無法據此區分解釋"
    return 10, None


def _grade(row):
    for a, b, name in (("question", "counter_question", "主問與反問"),
                       ("mechanism", "rival", "兩種解釋"),
                       ("expected", "alternative", "預期結果"),
                       ("update", "alternative_update", "判斷更新")):
        x, y = _key(row[a]), _key(row[b])
        if not x or not y or x == y:
            return 0, f"{name}缺漏或重複"
    left, right = (normalize("NFKC", row[k]).strip().rstrip("。") for k in ("expected", "alternative"))
    labels = [re.fullmatch(r"(.+?)\s*\(([^()]+)\)", t) for t in (left, right)]
    if all(labels) and _key(labels[0][2]) == _key(labels[1][2]):
        left, right = (m[1] for m in labels)
    contrast, reason = _contrast(_key(left), _key(right))
    if reason:
        return 0, reason
    impact = {"high": 30, "medium": 20, "low": 10}[row["impact"]]
    cost = {"low": 20, "medium": 12, "high": 5}[row["effort"]]
    direct = 8 if row["proxy"] else 20
    timing = 10 if row["action"] == "ask" else 5
    evidence = 10 if row["evidence_ids"] else 0
    detail = (f"損益影響 {impact}、查核便利 {cost}、直接性 {direct}、時效 {timing}、"
              f"引文 {evidence}、條件區分 {contrast}")
    if contrast == 4:
        detail += "（文字條件待核）"
    return impact + cost + direct + timing + evidence + contrast, detail


def _observable(row):
    return tuple(_metric(row[k]) for k in ("scope", "metric", "period"))


def _display(row):
    # Group by the actual check before looking at presentation. Neither stance nor an
    # opaque identifier affects priority. Lexical order within a tied rank is only layout.
    fields = (
        "driver", "baseline", "mechanism", "rival", "expected", "alternative",
        "question", "counter_question", "update", "alternative_update", "profit_flip",
        "source", "action", "effort", "impact", "stance"
    )
    audit = row.get("audit", {})
    secondary = audit.get("control")
    return (_observable(row), row["axis"], _observable(secondary) if secondary else (),
            tuple(_key(row[k]) for k in fields),
            tuple(sorted(row["evidence_ids"])), tuple(row[k] for k in (*fields, "scope", "metric", "period")))


def _unreferenced_lookup_risk(row):
    """A display cue, not a finding about source availability or value.

    The lexical screen may miss risks and citations may establish only an event.
    Do not penalize cited candidates: this selector cannot inspect whether the
    citation contains the requested metric. The review notice remains necessary.
    """
    if row.get("evidence_ids"):
        return 0
    from .question_audit import public_lookup_review

    return len(public_lookup_review(row)["risks"])


def select(rows, limit=6):
    """Choose up to limit checks. Higher-scoring rounds consume mechanism coverage.

    Keep every member of a priority tier tied. If a tier exceeds the budget, show
    different drivers first and flag the cutoff instead of claiming a unique winner.
    """
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 6:
        raise ValueError("問題上限須為 1 至 6")
    from .question_audit import missing_lookup_components, thin_observable

    selected, rejected, pool = [], [], []
    seen, axes, drivers = set(), set(), set()
    top_tied = cutoff_tied = False

    def reject(row, reason):
        rejected.append({"question": row["question"], "reason": reason})

    for row in sorted(rows, key=_display):
        score, reason = _grade(row)
        if score:
            pool.append((row, score, reason))
        else:
            reject(row, reason)

    while pool:
        by_score = {}
        for row, score, detail in pool:
            penalty = 20 * (row["axis"] in axes) + 15 * (_key(row["driver"]) in drivers)
            by_score.setdefault(score - penalty, []).append((row, score, detail))
        best = max(by_score)
        pool = [p for v, group in by_score.items() if v < best for p in group]
        tier = []
        for row, score, detail in by_score[best]:
            # Swapping labels or baselines does not create another observation.
            audit = row.get("audit", {})
            check = _observable(row)
            if audit.get("route") == "control":
                check = _observable(audit["control"])
            elif audit.get("route") == "paired":
                check = tuple(sorted((check, _observable(audit["control"]))))
            tags = {("check", check), ("question", _key(row["question"])),
                    ("mechanism", _key(row["mechanism"]), _key(row["driver"]))}
            if seen.intersection(tags):
                reject(row, "查核指標與期間、主問或經濟機制重複")
            elif best <= 0:
                reject(row, "扣除重複機制後沒有新增查核價值")
            else:
                seen.update(tags)
                if best < score:
                    detail += f"，重複驅動扣 {score - best}"
                tier.append(dict(row, score=best, rationale=detail))

        rank = len(selected) + 1
        if not selected and len(tier) > 1:
            top_tied = True
        if 0 < limit - len(selected) < len(tier):
            cutoff_tied = True
        while tier:
            # A limited display cannot show every tied item. Preserve diversity,
            # then show unreferenced items with fewer lexical lookup-risk cues
            # first. This cannot verify access or establish factual correctness.
            i = min(range(len(tier)), key=lambda j: (tier[j]["axis"] in axes,
                                                     _key(tier[j]["driver"]) in drivers,
                                                     _unreferenced_lookup_risk(tier[j]),
                                                     bool(missing_lookup_components(tier[j])),
                                                     thin_observable(tier[j])))
            item = tier.pop(i)
            if missing_lookup_components(item):
                item["rationale"] += "；主問所需資料的查核描述待補（字面檢查）"
            if thin_observable(item):
                item["rationale"] += "；查核只確認事件發生、時點或數量（字面檢查）"
            if _unreferenced_lookup_risk(item):
                item["rationale"] += "；查核可能需細項或反事實資料，是否公開仍須核實"
            if len(selected) == limit:
                reject(item, "同分超出顯示上限" if rank <= limit else "超出顯示上限")
                continue
            selected.append(dict(item, rank=rank))
            axes.add(item["axis"])
            drivers.add(_key(item["driver"]))
    return dict(selected=selected, rejected=rejected, top_tied=top_tied, cutoff_tied=cutoff_tied)
