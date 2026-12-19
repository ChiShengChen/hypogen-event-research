"""Optional adaptive event discovery. Structural signals are not outcome probabilities."""

import re
from math import sqrt
from statistics import fmean, stdev

from pydantic import Field

from . import adaptive_numbers, contrast, unified_pool
from . import mechanism_discovery as discovery
from .adapters import AdapterError
from .enrichment import digest
from .quantity_proofs import unmatched
from .schema import Schema
from .world_memory import UNKNOWN

PLACEHOLDERS = {
    contrast._key(x)
    for x in UNKNOWN | {"", "依事件與可見證據識別", "原題指定期間", "觀察期間"}
}

FOLLOW = (
    discovery.COMMON
    + """
這是一份獨立的補提。先找題面限制哪一群、哪段時間、哪項收費或成本。
若有 prior，找出其具體遺漏，提出一個修掉缺口的可驗證指標，已合理的條件要保留。
gaps 僅是待核線索，不可把提示當成事實或在答案堆砌關鍵詞。若沒有 prior 則從原文重新推導。
明列起算及結算時點、適用母體與完整分母或加總範圍、同口徑基準、來源及影響收入或成本的原因。
時間沿用原文，單位換算用文字。不能藉另一項觀測決勝。無法查證請棄答。"""
)


class Generate(Schema):
    max_calls: int = Field(default=2, strict=True, ge=1, le=2)
    call_cost: float = Field(default=0.04, strict=True, ge=0, le=1)
    replace_cost: float = Field(default=0.05, strict=True, ge=0, le=1)
    beta: float = Field(default=1.0, strict=True, ge=0, le=5)


# A lexical check can flag a missing measurement constraint. It cannot certify fit.
WINDOWS = (
    (
        r"月末|月底|按月|每月|逐月|跨月|月結",
        r"月末|月底|按月|每月|逐月|各月|當月|跨月|月結|月初|月份",
    ),
    (
        r"臨時|暫時|期間限定|試辦|試行|試營運|試點",
        r"臨時|暫時|試辦|試行|試營運|試點|啟用|實施|生效|期間內|改用期間",
    ),
    (
        r"午間|晚間|夜間|尖峰|離峰|早班|晚班|夜班|白班",
        r"午間|晚間|夜間|尖峰|離峰|早班|晚班|夜班|白班|時段",
    ),
    (r"週末|周末|假日|平日|工作日", r"週末|周末|假日|平日|工作日"),
)
FINANCE = r"收入|營收|收益|銷售|售價|利潤|毛利|獲利|利差|支出|損失|成本|費|單價|款|薪|收款|認列|請款|扣款|折讓|賠|報酬|租金|價差|工資|支薪|收費"
SCOPE = r"僅限|只限|限定|專供|限於|只有|僅有|針對|只對|僅對|只在|僅在|唯有"


def checks(event, p):
    spec = p["metric"] + " " + p["baseline"]
    basis = spec + " " + p["assumption"]
    reasons = " ".join(p[k] for k in ("upper_reason", "lower_reason"))
    rows = []

    def mark(name, ok, detail):
        rows.append({"name": name, "status": "pass" if ok else "gap", "detail": detail})

    # Match explicit restrictions on the event, not the alternative or the quoted clue.
    spans = re.findall("(?:" + SCOPE + r")([\u4e00-\u9fffA-Za-z]{2,8})", event)
    missing = [
        s for s in spans if not any(s[i : i + 2] in basis for i in range(len(s) - 1))
    ]
    words = re.findall(r"[\u4e00-\u9fff]{2,}|[A-Za-z]{3,}", event)
    overlap = any(w[i : i + 2] in spec for w in words for i in range(len(w) - 1))
    mark(
        "適用母體",
        overlap and not missing,
        "原文限制待核對：" + "、".join(missing[:3])
        if missing
        else (
            "指標或基準有原文用詞，請核對是否涵蓋零發生者。"
            if overlap
            else "指標與基準未對應原文對象。"
        ),
    )
    windows = [
        m[0]
        for trigger, needed in WINDOWS
        if (m := re.search(trigger, event)) and not re.search(needed, spec)
    ]
    mark(
        "影響期間",
        not windows,
        "請核對" + "、".join(windows) + "的起訖與結算點。"
        if windows
        else "未偵測到遺漏的指定時段，另核對起訖日。",
    )
    mech = all(
        len(contrast._key(p[k])) >= 4 for k in ("upper_reason", "lower_reason")
    ) and all(
        contrast._key(p[side + "_reason"]) != contrast._key(p[side + "_mechanism"])
        for side in ("upper", "lower")
    )
    mark(
        "經濟機制",
        mech,
        "兩側皆有獨立推導文字。" if mech else "請補足方向不同的經濟原因與推導。",
    )
    rate = re.search(
        r"比率|比例|占比|佔比|率|均值|平均|單位|人均|每|%|％|百分點",
        p["metric"] + p["unit"],
    )
    denominator = (
        bool(
            re.search(
                r"除|分母|[÷／/]|每[\u4e00-\u9fffA-Za-z]|占全部|佔全部|占總|佔總",
                spec,
            )
        )
        if rate
        else bool(
            re.search(
                r"加總|彙總|合計|總|逐|各|全|累計|每|單筆|單次|按|同一|同批|同店|同類",
                spec,
            )
        )
    )
    mark(
        "分母與加總範圍",
        denominator,
        "疑似比率，核對除數與整體母體。" if rate else "核對加總範圍與重複計數。",
    )
    baseline = bool(
        re.search(
            r"同期|上季|上期|上年|去年|前季|前期|原|前|相同|同一|同批|同類|同店|可比|對照|未受|基期|相近|比較|減|差|對比|相對",
            p["baseline"],
        )
    )
    mark(
        "反事實基準",
        baseline,
        "有比較用語，仍須檢查可比性。"
        if baseline
        else "缺乏可辨識的對照期或未受影響群體。",
    )
    effect = re.search(FINANCE, p["metric"] + " " + reasons)
    mark(
        "財務傳導",
        effect,
        "請核對「" + effect[0] + "」與損益的關係。"
        if effect
        else "未辨識出主指標或推導如何影響收入或成本。",
    )
    return rows


def compare(old, new, cfg):
    deltas = [
        int(b["status"] == "pass") - int(a["status"] == "pass")
        for a, b in zip(old, new, strict=True)
    ]
    gain = fmean(deltas)
    uncertainty = stdev(deltas) / sqrt(len(deltas))
    bound = gain - cfg.beta * uncertainty
    return {
        "gain": gain,
        "uncertainty": uncertainty,
        "lower_bound": bound,
        "threshold": cfg.replace_cost,
        "regressed": any(x < 0 for x in deltas),
        "improved": min(deltas) >= 0 and bound > cfg.replace_cost + 1e-12,
    }


def followup(report, primary, audit, attempt, config):
    """Value of perfect gap repair is an upper bound in proxy units, not predicted alpha."""
    context = discovery.context(report)
    if not primary:
        if attempt["status"] == "abstain":
            return {
                "action": "search",
                "reason": "首稿明確棄答，需要新資料。",
                "net": 0.0,
            }, None
        net = 1 - config.call_cost
        route = "rethink"
        prior = None
        gaps = ["請重新提出完整、可核對的觀測。不得補造原文未給的數字。"]
    else:
        rows = audit["checks"]
        gaps = [r["name"] + " · " + r["detail"] for r in rows if r["status"] == "gap"]
        best = compare(rows, [{"status": "pass"} for _ in rows], config)
        net = best["lower_bound"] - config.replace_cost - config.call_cost
        route = "challenge"
        plan = primary["plan"]
        prior = {
            k: plan[k]
            for k in (
                "metric",
                "unit",
                "baseline",
                "upper_mechanism",
                "lower_mechanism",
            )
        }
    if config.max_calls < 2 or net <= 1e-12:
        reason = (
            "已達模型呼叫上限。"
            if config.max_calls < 2
            else "即使補滿所有缺口，保守增益也不足以抵銷成本。"
        )
        return {
            "action": "keep" if primary else "stop",
            "reason": reason,
            "net": net,
        }, None
    return {"action": route, "reason": " ".join(gaps), "net": net}, dict(
        context, prior=prior, gaps=gaps
    )


def _prepare(report, answer):
    # Never rewrite an already valid primary. Equivalent spellings must still pass every P4 guard.
    try:
        raw = discovery.Answer.model_validate(answer).model_dump()
        if (
            raw["proposal"] is None
            or unified_pool.collect(report, [("direct", raw)])[0]
        ):
            return raw, []
        return adaptive_numbers.normalize_answer(report, raw)
    except (TypeError, ValueError):
        return None, []


def generate(report, adapter, request, *, verify_quantities=False):
    context = discovery.context(report)
    cards = []
    attempts = []
    audits = []
    extra = {
        "action": "stop",
        "reason": "",
        "next_question": "",
        "audits": audits,
        "decision": None,
        "routing": None,
        "config": request.model_dump(mode="json"),
    }

    def finish(action, reason, selected=None, question=""):
        extra.update(action=action, reason=reason, next_question=question)
        return {
            "mode": "adaptive",
            "event_sha256": digest(contrast.event_card(report)),
            "calls": len(attempts),
            "max_calls": request.max_calls,
            "attempts": attempts,
            "candidates": cards,
            "ready": bool(cards),
            "suggestion": {"id": selected, "reason": reason},
            "adaptive": extra,
        }

    def propose(route, prompt, data):
        try:
            raw = adapter._generate(discovery.Answer, prompt, data)
        except (AdapterError, ValueError, TypeError, OSError):
            raw = None
        answer, edits = _prepare(report, raw)
        kept, log = unified_pool.collect(
            report, [(route, answer)], verify_quantities=verify_quantities
        )
        attempts.extend(log)
        if not kept:
            if verify_quantities and answer and answer["proposal"]:
                extra["unmatched"] = unmatched(context, answer["proposal"], typed=True)
            return
        card = kept[0]
        if cards and unified_pool.unique_metric(
            card["plan"]["metric"]
        ) == unified_pool.unique_metric(cards[0]["plan"]["metric"]):
            attempts[-1].update(
                status="duplicate", reason="指標文字相同，保留原始提案。"
            )
            return
        card["id"] = f"C{len(cards) + 1}"
        attempts[-1]["reason"] = card["id"]
        cards.append(card)
        audits.append(
            {
                "id": card["id"],
                "checks": checks(context["event"], card["plan"]),
                "edits": edits,
            }
        )

    if not context["event"].strip():
        return finish(
            "ask_user", "沒有事件原文。", question="請補充原始事件與可見時間。"
        )
    if any(contrast._key(context[k]) in PLACEHOLDERS for k in ("issuer", "period")):
        return finish(
            "ask_user",
            "缺少可核對的研究身份。",
            question="請指定公司和觀察期間，或建立補齊資料的新版本。",
        )
    if not callable(getattr(adapter, "_generate", None)):
        return finish("stop", "沒有可用的生成模型，未發出請求。")
    propose("direct", unified_pool.ROUTES["direct"], dict(context))
    first = cards[0] if cards else None
    route, packet = followup(
        report, first, audits[0] if first else None, attempts[0], request
    )
    extra["routing"] = route
    if packet:
        propose(route["action"], FOLLOW, packet)
    if not cards:
        if attempts[-1]["status"] == "abstain":
            return finish(
                "search",
                "事件資料不足，建議先查證來源。",
                question=f"{context['issuer']} {context['period']} 的原始公告能否補足以下缺口？{attempts[-1]['reason']}",
            )
        return finish("stop", "未取得通過檢查的可用提案，保留檢查紀錄。")
    if not first:
        return finish("recover", "首稿無效，補提通過資料檢查。", cards[0]["id"])
    reason = "保留唯一有效的原始提案。" if packet else route["reason"]
    if len(cards) == 2:
        d = compare(audits[0]["checks"], audits[1]["checks"], request)
        extra["decision"] = d
        if d["improved"]:
            return finish(
                "replace",
                "新題沒有失去已通過項目，保守結構增益超過替換成本。",
                cards[1]["id"],
            )
        reason = (
            "新題失去原本通過的檢查。"
            if d["regressed"]
            else "新題沒有超過保守替換門檻。"
        )
    return finish("keep", reason, first["id"])
