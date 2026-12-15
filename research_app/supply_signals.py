"""V20. Read only the visible packet. Flags are research leads, not incident confirmations."""

from datetime import datetime
import re
from unicodedata import normalize

from . import capacity

# Earlier rules win scarce retrieval budget. The model can still find other mechanisms.
_RULES = (
    (
        "interruption",
        "交付中斷",
        r"停產|減產|停工|關廠|停線|斷供|中斷供應|禁運|罷工|缺料|缺貨|短缺|斷料|停供|斷鏈|限產|出口管制|斷電|召回|工廠火災|outage|shortage|production halt|shut ?down|supply disruption|stockout|export (?:ban|control)|recall\b",
    ),
    (
        "constraint",
        "交付或認證瓶頸",
        r"瓶頸|交期|交貨延遲|延期交付|遞延交付|延後出貨|積壓|驗收|良率|滿載|供不應求|塞港|bottleneck|lead times?|backlog|capacity constraint|delivery delay|yield loss",
    ),
    (
        "switch",
        "替代與轉單",
        r"轉單|轉廠|競品|換供應商|第二供應商|第二來源|搶單|替代|取代|競爭對手|技術路線|市占|市佔|second source|substitut|replac(?:e|ing)|market share|switch(?:ed|ing)? supplier",
    ),
    (
        "channel",
        "庫存與需求",
        r"庫存|去化|砍單|取消訂單|追加訂單|訂單下滑|補庫|拉貨|出貨量|囤貨|inventory|inventories|destock|restock|order cancel|shipment volume",
    ),
    (
        "expansion",
        "擴產與投產",
        r"擴產|新增產能|增產|量產|建廠|製造廠|新廠|產線|產能|投產|capacity|new plant|factory|ramp.up",
    ),
    (
        "pricing",
        "議價與成本轉嫁",
        r"關稅|原料漲|運價|運費|議價|加價|調漲|調價|漲價|降價|漲幅|成本轉嫁|tariff|price (?:hike|increase|cut)|pass.through",
    ),
    ("launch", "新品與舊品替代", r"推出|新品|上市銷售|發表|launch(?:es|ed|ing)?\b|new product"),
    ("network", "供應關係", r"供應商|上游|下游|供貨|供應鏈|採購|supplier|supply chain|sourcing"),
)
RULES = [(code, label, re.compile(pattern, re.I)) for code, label, pattern in _RULES]
NEGATIVE = re.compile(
    r"(?:未曾|沒有|並無|並未|未見|未發生|否認|無|並非|尚未|排除|未|no |not |without |denies )\s*(?:出現|發生|任何|面臨|a |any )?\s*$",
    re.I,
)
RESOLVED = re.compile(
    r"^(?:問題)?(?:已經|已|暫時)?(?:解除|結束|消除|緩解|恢復|不再| resolved| ended)", re.I
)
FOCUS = {
    "interruption": "涉案產品能靠現有庫存或已認證備援撐到復工嗎？核對停工範圍、庫存天數與復工日。",
    "constraint": "哪道工序限制可交貨量？找同期間交期、良率、驗收與替代產能。",
    "switch": "同一客戶的替代產品是否已通過認證，且有可交付餘量或轉單紀錄？",
    "channel": "通路去庫存或終端需求變弱？比較同期出貨、終端銷量與庫存。",
    "expansion": "新增產能何時能通過驗收？核對客戶承諾量與投產時程。",
    "pricing": "誰承擔投入成本變化？核對合約調價條款與轉嫁時差。",
    "launch": "新品吸引新客或取代舊品？核對同一通路的分款銷售及既有系列變化。",
    "network": "哪一項產品確實連接買方與供應商？查同期間採購範圍與替代來源。",
}


def key(text):
    return " ".join(normalize("NFKC", text).casefold().split())


def visible(report):
    cutoff = datetime.fromisoformat(report["as_of"])
    return {
        e["id"]: e["quote"]
        for e in report["evidence"]
        if e["kind"] == "disclosure"
        and not e["synthetic"]
        and max(datetime.fromisoformat(e[t]) for t in ("published_at", "obtained_at")) <= cutoff
    }


def signals(text, ref=None):
    """Keep compact source spans, never accept a negated occurrence as a disruption."""
    found = {}
    for sentence in re.split(r"[。！？\r\n]|(?<=[a-z])\.\s+", text):
        sentence = sentence.strip()
        if not sentence:
            continue
        for code, label, pattern in RULES:
            if code in found:
                continue
            for m in pattern.finditer(sentence):
                if NEGATIVE.search(sentence[max(0, m.start() - 18) : m.start()]) or RESOLVED.match(
                    sentence[m.end() :]
                ):
                    continue
                left = max(0, m.start() - 45)
                found[code] = dict(
                    code=code, label=label, signal=sentence[left : left + 165], evidence_id=ref
                )
                break
    return list(found.values())


def packet(report):
    quotes = visible(report)
    edges = []
    for edge in report.get("supply_edges", []):
        ref = edge.get("evidence_id")
        if edge.get("status") != "evidenced" or ref not in quotes:
            continue
        quote = key(quotes[ref])
        if not all(key(edge[k]) in quote for k in ("supplier", "customer", "product")):
            continue
        if key(edge["supplier"]) == key(edge["customer"]):
            continue
        if edge not in edges:
            edges.append(edge)
        if len(edges) == 24:
            break
    rows = signals(report["event_text"])
    for ref, quote in quotes.items():
        rows.extend(signals(quote, ref))
    priority = {k: i for i, (k, *_) in enumerate(RULES)}
    rows.sort(key=lambda r: (priority[r["code"]], r["evidence_id"] is None))
    return dict(signals=rows[:12], edges=edges, capacity=capacity.analyze(report))


def chains(edges, target):
    """Trace simple paths up to two edges. Co-occurrence alone cannot establish pass-through."""
    result = []
    seen = set()
    focus = key(target)

    def add(steps):
        actors = [steps[0]["supplier"]] + [e["customer"] for e in steps]
        names = set(map(key, actors))
        if len(names) != len(actors) or (focus and focus not in names):
            return
        route = actors[0] + "".join(" → " + e["product"] + " → " + e["customer"] for e in steps)
        if key(route) in seen:
            return
        seen.add(key(route))
        first, last = steps[0], steps[-1]
        if len(steps) == 2:
            question = f'{first["customer"]}交給{last["customer"]}的{last["product"]}是否使用{first["product"]}？現有庫存與替代料能否阻斷延誤傳導？'
        else:
            question = (
                f'{first["customer"]}的{first["product"]}採購能否在存貨耗盡前改由其他合格來源供應？'
            )
        result.append(
            dict(
                route=route,
                question=question,
                evidence_ids=list(dict.fromkeys(e["evidence_id"] for e in steps)),
            )
        )

    for src in edges:
        for dest in edges:
            if key(src["customer"]) == key(dest["supplier"]):
                add([src, dest])
    for edge in edges:
        add([edge])
    return result[:6]
