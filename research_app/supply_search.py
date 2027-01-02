"""V20 public evidence collection. No scheduled polling or implicit permission.

When a caller opts public text in by naming source domains, every event gets the three
rounds of ``discovery.collect``: the issuer's release, a follow-up, and the supply chain.
Earlier versions searched only when a keyword rule found a gap, which happened in 0 of 72
real headlines (research/hypogen2/collection_value). ``RESEARCH_V20_COLLECTION=gap`` restores
that rule.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
import re

from . import supply_signals
from .adapters import AdapterError
from .discovery import collect



def mode():
    value = os.getenv("RESEARCH_V20_COLLECTION", "rounds").strip().lower()
    if value not in ("rounds", "gap"):
        raise AdapterError("RESEARCH_V20_COLLECTION must be rounds or gap")
    return value


def policy():
    """Part of the cache and report keys, so the two ways of collecting never share results."""
    return {"gap": 1, "rounds": 2}[mode()]


MESSAGES = {
    "off": "未啟用公開補查。僅分析本次輸入與截止前可見資料。",
    "history": "歷史回放只讀當時可見的輸入文件，不啟動網路搜尋。",
    "local": "現有資料可直接試算同期間的交付上限，先檢查限制工序。",
    "covered": "已有對應的公開查核線索，先核對該來源的產品、單位與時點。",
    "quiet": "未偵測到需要立即查證的供應或競爭事件，保留研究問題。",
    "unavailable": "目前引擎無公開搜尋功能，已保留查核缺口。",
    "past_cutoff": "取得新資料會超過固定截止時間，沒有加入事後資訊。",
    "hit": "使用同一事件與查核條件的有效快取，本次未重新搜尋。",
    "negative_hit": "相同條件近期沒有合格新來源，暫緩重查。",
    "in_flight": "相同補查仍在執行，本次未重複搜尋。稍後可再建稿。",
    "searched": "已針對一項關鍵缺口補查。來源是可回查的摘要，關係與因果仍需核對。",
    "collected": "已依序蒐集公司公告、後續資料與供應鏈來源。來源是可回查的摘要，關係與因果仍需核對。",
    "partial": "蒐集中途失敗，只採用已完成輪次的來源，其餘缺口仍待查。",
    "empty": "本次補查未取得合格新來源，資料不足不能視為反證。",
    "failed": "補查未完成。保留原始資料及研究問題，不將錯誤當成沒有證據。",
}
# Use complementary indicators, not the mere presence of a supplier name.
_PROOF = {
    "interruption": (r"復工|恢復供應|restart|resum", r"庫存|備援|inventory|alternative"),
    "constraint": (r"交期|驗收|lead time|acceptance", r"產能|良率|capacity|yield"),
    "switch": (r"認證|合格|qualifi|certifi", r"新訂單|轉單量|承接|閒置產能|awarded|spare capacity"),
    "channel": (r"庫存|inventor", r"終端銷量|零售量|sell.through|retail sales"),
    "expansion": (r"驗收|投產|commission|production start", r"客戶|訂單|customer|order"),
    "pricing": (r"合約|contract", r"轉嫁|調價|pass.through"),
    "launch": (r"舊款|原有|prior model", r"銷量|出貨量|units sold"),
}


def audit(status, focus="", **extra):
    return {
        "status": status,
        "calls": 0,
        "web_actions": 0,
        "accepted": 0,
        "focus": focus,
        "reason": MESSAGES[status],
        **extra,
    }


def plan(event):
    from .research import build_context

    if event.search_mode == "off":
        return audit("off")
    if event.search_mode != "live":
        return audit("history")
    report = build_context(event)
    local = supply_signals.packet(report)
    if local["capacity"]:
        return audit("local")
    quotes = supply_signals.visible(report)
    # Spend the budget on the highest-priority eligible question. Incidental
    # words in its evidence (e.g. inventory days) should not start another search.
    for sig in local["signals"]:
        code = sig["code"]
        focus = supply_signals.FOCUS[code]
        snippet = sig["signal"]
        if code == "network":
            if local["edges"]:
                return audit("covered", focus)
            if not re.search(r"獨家|單一|唯一|集中|依賴|sole|single.source|dependent", snippet, re.I):
                continue
        if code == "launch" and not re.search(
            r"舊款|同業|原有|既有|對手|舊品|搶|previous|existing|rival", snippet, re.I
        ):
            continue
        if code == "pricing" and not re.search(
            r"合約|原料|關稅|供應|成本|運費|contract|input|tariff|cost", snippet, re.I
        ):
            continue
        for text in quotes.values():
            if event.research_target and supply_signals.key(
                event.research_target
            ) not in supply_signals.key(text):
                continue
            if not event.research_target and snippet not in text:
                continue
            if re.search(
                r"未定|不詳|未揭露|尚無法|不明|unknown|undetermined|not disclosed|TBD", text, re.I
            ):
                continue
            patterns = _PROOF.get(code)
            if patterns and re.search(r"\d", text) and all(re.search(p, text, re.I) for p in patterns):
                return audit("covered", focus)
        return {"status": "gap", "focus": focus}
    return audit("quiet")


def enrich(store, event, adapter, *, live_now=False, undated=False):
    """Collect for an opted-in live event. Only a fresh public text request has a moving cutoff.

    ``undated`` lets the three rounds bring back official documents without a publication date.
    """
    from .supply_cache import fetch

    choice = plan(event)
    rounds = mode() == "rounds"
    if choice["status"] in ("off", "history") or (not rounds and choice["status"] != "gap"):
        return event, choice
    # Under "rounds" the rule only suggests what to check first; it no longer decides.
    focus = choice["focus"]
    if not callable(getattr(adapter, "search", None)):
        return event, audit("unavailable", focus)
    domains = sorted(set(x.lower() for x in event.search_domains))
    visible = [
        d
        for d in event.documents
        if d.kind == "disclosure"
        and not d.synthetic
        and max(d.published_at, d.obtained_at) <= event.as_of
    ]
    query = event.model_copy(update={"search_domains": domains, "documents": visible})
    context = {
        "policy": policy(),
        "adapter": adapter.identity,
        "event": event.event_text,
        "target": event.research_target,
        "horizon": event.research_horizon,
        "domains": domains,
        "focus": focus,
        "documents": [d.model_dump(mode="json") for d in visible],
        **({"undated": True} if undated else {}),
    }
    cache_key = sha256(json.dumps(context, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

    def lookup():
        if rounds:
            # The plain follow-up instruction is the one that was tested.
            docs, detail = collect(query, adapter, live_now=live_now, linkages=False, keep_partial=True, undated=undated)
            log = detail["rounds"]
            return docs, {
                "rounds": log,
                "web_actions": sum(r["web_actions"] for r in log),
                "partial": any(r.get("status") == "failed" for r in log),
            }
        docs, detail = collect(query, adapter, supply_focus=focus, live_now=live_now)
        return docs, detail["rounds"][0]

    docs, meta = fetch(store, cache_key, event.as_of, lookup, live_now=live_now)
    detail = meta.pop("detail")
    status = meta.pop("status")
    # A hidden or future document ID cannot be used to inject or shadow a new citation.
    used = {doc.id for doc in event.documents}
    docs = [doc for doc in docs if doc.id not in used]
    if live_now:
        event = event.model_copy(update={"as_of": datetime.now(timezone.utc)})
    if docs:
        event = event.model_copy(update={"documents": [*event.documents, *docs]})
    fresh = bool(meta["calls"])
    if rounds and fresh and detail.get("rounds"):
        meta["calls"] = len(detail["rounds"])
    extra = {}
    if rounds:
        extra = {"rounds": detail.get("rounds", []), "partial": bool(detail.get("partial"))}
        if docs and (fresh or extra["partial"]):
            extra["reason"] = MESSAGES["partial" if extra["partial"] else "collected"]
    return event, {**audit(
        status,
        focus,
        **meta,
        web_actions=detail.get("web_actions", 0) if fresh else 0,
        accepted=len(docs),
        source_ids=[f"{d.id}:{p}" for d in docs for p in d.paragraphs],
        domains=domains,
    ), **extra}
