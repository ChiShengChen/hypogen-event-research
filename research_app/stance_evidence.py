"""Deterministic evidence selection for isolated proposal calls only."""

import re

from .token_efficiency import serialize, V3, V5, V6, V7

# Keep reported amounts and rates even when they contradict the requested stance.
AMOUNT = re.compile(
    r"[$€£¥]\s*\d|\d[\d.,]*\s*(?:[%％]|億|萬|百萬|美元|元|歐元|bps\b|million\b|billion\b|USD\b|EUR\b)"
    r"|(?:USD|EUR)\s*\d|\d[\d.,]*\s*(?:台|套|件|批|顆|片|units?\b)", re.I,
)
QUALIFIER = re.compile(
    r"未披露|未提供|未拆分|未點名|不得|禁止|但|然而|除非|無法|取決於|撤回|更正|下修|"
    r"\b(?:however|unless|except|withdrawn|revised|not disclosed|subject to)\b", re.I,
)
CUES = {
    "bull": ("訂單", "採購", "成長", "擴產", "提價", "回升", "需求", "order", "growth", "demand"),
    "bear": ("限制", "延後", "成本", "下滑", "流失", "風險", "競爭", "delay", "risk", "cost", "decline"),
    "base": ("上季", "去年", "同期", "基準", "指引", "原計畫", "比較", "prior", "guidance", "baseline"),
    "wait": ("確認", "驗收", "公告", "時程", "里程碑", "尚未", "許可", "pending", "approval", "timing"),
}
TOPICS = (
    ("供應鏈|瓶頸|supply chain", "供應商|供應能力|瓶頸|supplier|bottleneck"),
    ("許可|監管|regulat", "許可|核准|監管|license|approval"),
    ("競爭|替代|competit", "競爭|替代|competit|substitut"),
    ("時點|提前|延期|timing", "提前|延後|延期|時程|行事曆|timing|delay"),
)
SUBSET_NOTE = "本輪僅見部分公告段落，未見資訊不得當成反證。"

RIVAL = {"bull": "bear", "bear": "bull", "base": "wait", "wait": "base"}


def select(packet, stance):
    """Protect quantitative anchors, qualifications and a competing signal before ranking."""
    rows = packet["evidence"]
    texts = [row["quote"].casefold() for row in rows]
    reasons = {}
    for i, text in enumerate(texts):
        if AMOUNT.search(text):
            reasons.setdefault(i, []).append("amount_or_rate")
        if QUALIFIER.search(text):
            reasons.setdefault(i, []).append("qualification")

    for topic, signals in TOPICS:
        if re.search(topic, packet["event_text"], re.I):
            for i, text in enumerate(texts):
                if re.search(signals, text):
                    reasons.setdefault(i, []).append("event_topic")

    def scores(side):
        return [sum(term in text for term in CUES[side]) for text in texts]

    focus = scores(stance)
    rival = scores(RIVAL[stance])
    baseline = scores("base")
    for label, values in (("baseline", baseline), ("rival", rival), ("stance", focus)):
        if any(values):
            reasons.setdefault(values.index(max(values)), []).append(label)

    # Give each stance one additional lead beyond the common protected facts.
    remaining = [i for i, strength in enumerate(focus) if strength and i not in reasons]
    if remaining:
        reasons[max(remaining, key=focus.__getitem__)] = ["additional_lead"]

    fallback = None
    if len(rows) <= 4:
        fallback = "short_packet"
    elif not any(focus) or not any(rival):
        fallback = "missing_signal"
    elif not any(baseline) and not any(AMOUNT.search(text) for text in texts):
        fallback = "missing_baseline"
    keep = set(reasons)
    limit = max(3, (len(rows) + 1) // 2)
    for i in sorted(range(len(rows)), key=lambda i: (-focus[i], -rival[i], i)):
        if len(keep) >= limit:
            break
        keep.add(i)
    selected = [row for i, row in enumerate(rows) if i in keep]
    if not fallback:
        identity = {"token_efficiency": V3}
        candidate = {**packet, "evidence": selected}
        if len(serialize(candidate, identity)) + len(SUBSET_NOTE) >= len(serialize(packet, identity)):
            fallback = "no_reduction"
    if fallback:
        selected = rows
    visible = {row["id"] for row in selected}
    audit = {
        "included": [row["id"] for row in selected],
        "omitted": [row["id"] for row in rows if row["id"] not in visible],
        "protected": {rows[i]["id"]: labels for i, labels in reasons.items()},
        "fallback": fallback,
    }
    return selected, audit


def route(packet, sides, identity, *, engine=None):
    """Compare whole four-call plans. Reuse only identical evidence payloads."""
    rows = packet["evidence"]
    plans = {side: select(packet, side) for side in sides}
    union = {ref for _, audit in plans.values() for ref in audit["included"]}
    shared = [r for r in rows if r["id"] in union]
    candidates = {
        "full": dict.fromkeys(sides, rows),
        "union": dict.fromkeys(sides, shared),
        "stance": {side: pair[0] for side, pair in plans.items()},
    }
    discount = identity.get("token_cache_discount", 0.0)
    risk = identity.get("token_omission_chars", 32)

    def measure(panels):
        seen = set()
        size = reusable = omitted = 0
        for visible in panels.values():
            note = SUBSET_NOTE if len(visible) < len(rows) else ""
            prefix = note + serialize(dict(packet, evidence=visible), identity)
            size += len(prefix)
            omitted += len(rows) - len(visible)
            if prefix in seen:
                reusable += len(prefix)
            seen.add(prefix)
        return dict(chars=size, reusable_chars=reusable, omitted=omitted,
                    score=size - discount * reusable + risk * omitted)

    metrics = {name: measure(panels) for name, panels in candidates.items()}
    # Insertion order resolves exact ties in favour of the widest coverage.
    choice = min(metrics, key=lambda name: metrics[name]["score"])
    visible = candidates[choice]
    routing = dict(choice=choice, candidates=metrics, cache_discount=discount, omission_chars=risk)
    if identity.get("token_efficiency") == V5:
        from .marginal_value import expand
        visible, routing["marginal"] = expand(packet, visible, measure, identity.get("token_value_chars", 160))
    if identity.get("token_efficiency") in (V6, V7):
        from .allocation import allocate
        visible, routing["allocation"] = allocate(packet, visible, identity, engine=engine)
    audits = {}
    for side, panel in visible.items():
        included = [r["id"] for r in panel]
        ids = set(included)
        audits[side] = dict(plans[side][1], included=included,
                            omitted=[r["id"] for r in rows if r["id"] not in ids])
    return visible, audits, routing
